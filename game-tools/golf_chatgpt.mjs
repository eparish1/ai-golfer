// CLI bridge to the official OpenAI local sign-in SDK. No token IO or
// OpenAI credentials cross into the Python broker or the Unreal process.
import { spawnSync } from "node:child_process";
import { accessSync, constants } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here=dirname(fileURLToPath(import.meta.url));
const runtime=join(here,"..","data","commentary-runtime");
const usageURL="https://chatgpt.com/settings/usage";
// Leave headroom for helper startup/keychain and Python loopback overhead.
export const commentaryDeadlineMs=6000;
const maxDraftLength=2400;
export const allowedModels=["gpt-6-luna","gpt-5.6-luna"];

export function pickModel(entries) {
    return allowedModels.find(name=>entries.some(entry=>entry.slug===name)) ?? null;
}

function helper(mode,input,allowUI) {
    const binary=join(runtime,"golf-chatgpt-keychain");
    const args=allowUI?[mode]:[mode,"--no-ui"];
    const result=spawnSync(binary,args,{input,timeout:allowUI?90000:1800,maxBuffer:550000});
    if(result.status!==0 || result.error || result.stdout.length===0)throw Error("keychain_unavailable");
    return result.stdout;
}

async function createClient(allowUI) {
    if(process.platform!=="darwin")throw Error("macos_required");
    const binary=join(runtime,"golf-chatgpt-keychain");
    accessSync(binary,constants.X_OK);
    const sdk=join(runtime,"sign-in-devkit","packages","local","dist","index.js");
    const {createChatGPT}=await import(pathToFileURL(sdk));
    return createChatGPT({
        appName:"AI Golfer",
        appId:"com.aigolfer.commentary",
        storageDir:join(homedir(),"Library","Application Support","AI Golfer","ChatGPT"),
        redirectPort:0,
        sendHostId:true,
        credentialEncryption:{
            id:"aigolfer-keychain-aes-gcm-v1",
            isAvailable:()=>true,
            encrypt:plain=>helper("seal",Buffer.from(plain,"utf8"),allowUI),
            decrypt:cipher=>helper("open",Buffer.from(cipher),allowUI).toString("utf8"),
        },
    });
}

export async function boundedComment(client,config,deadlineMs=commentaryDeadlineMs) {
    if(!config || (config.model!==null && !allowedModels.includes(config.model)) ||
       typeof config.input!=="string" || config.input.length>720 ||
       typeof config.instructions!=="string" || config.instructions.length>720)throw Error("invalid_comment");
    let model=config.model;
    const controller=new AbortController();
    let signal;
    let length=0;
    let draft="";
    let gotText=false;
    let phase="sdk_session";
    try {
        if(!(await client.getSession()).sharing)
            return {line:null,disabled:"not_authorized",detail:"sharing_off"};
        phase="model_discovery";
        signal=AbortSignal.any([AbortSignal.timeout(deadlineMs),controller.signal]);
        if(model===null)model=pickModel(await client.listModels({signal}));
        if(model===null)return {line:null,disabled:"no_model"};
        phase="model_response";
        const result=await client.streamResponse({
            model,
            instructions:config.instructions,
            input:[{role:"user",content:config.input}],
            signal,
            onDelta(delta) {
                gotText ||= Boolean(delta.trim());
                length+=delta.length;
                if(draft.length<maxDraftLength)
                    draft+=(delta.slice(0,maxDraftLength-draft.length));
                if(length>maxDraftLength)controller.abort();
            },
        });
        const line=typeof result?.text==="string"?result.text.trim():"";
        if(!line)return {line:null,model,reason:"empty_response"};
        return line.length<=maxDraftLength?{line,model}:{line:null,model,reason:"too_long"};
    }catch(error) {
        if(error?.code==="subscription_sharing_usage_limit_exceeded")
            return {line:null,model,disabled:"usage_limit"};
        if(error?.code==="sign_in_required")return {line:null,model,disabled:"not_authorized",detail:"sign_in_required"};
        if(error?.code==="sharing_not_enabled")return {line:null,model,disabled:"not_authorized",detail:"sharing_off"};
        if(error?.status===401 || error?.status===403)
            return {line:null,model,disabled:"not_authorized",detail:error.status===401?"http_401":"http_403"};
        if(error?.status===429)return {line:null,model,reason:"rate_limit"};
        if(signal?.aborted){
            // If a usable thought arrived before the cutoff, keep it. Never
            // accept partial text on permission, usage or rate-limit errors.
            const text=draft.trim();
            const cut=[...text.matchAll(/(?<!\b(?:No|Mr|Ms|St))[.?!](?=\s|$)/gi)].at(-1);
            const complete=cut?text.slice(0,cut.index+1):"";
            if(complete)return {line:complete,model};
            if(length<=maxDraftLength)return {line:null,model,reason:"deadline",phase,gotText};
        }
        return {line:null,model,reason:length>maxDraftLength?"too_long":"request_error",phase};
    }
}

async function readPayload() {
    let all="";
    process.stdin.setEncoding("utf8");
    for await(const part of process.stdin){
        all+=part;
        if(all.length>1800)throw Error("invalid_comment");
    }
    return JSON.parse(all);
}

function accountLabel(session) {
    // Prevent terminal escapes in externally supplied display metadata.
    return session.identity?.email?.replace(/[\x00-\x1f\x7f]/g,"").slice(0,160) ?? "your ChatGPT account";
}

async function main() {
    const verb=process.argv[2];
    if(!["login","status","disconnect","probe","comment"].includes(verb))throw Error("unknown_command");
    const client=await createClient(verb==="login" || verb==="disconnect");
    if(verb==="probe"){
        const session=await client.getSession();
        console.log(JSON.stringify({sharing:session.sharing===true}));
        return;
    }
    if(verb==="comment"){
        console.log(JSON.stringify(await boundedComment(client,await readPayload())));
        return;
    }
    if(verb==="disconnect"){
        await client.disconnect();
        console.log("AI Golfer’s ChatGPT connection has been disconnected.");
        return;
    }
    if(verb==="login")console.log("Opening Sign in with ChatGPT. Approve plan usage only if you want AI Golfer to use your allowance.");
    const previous=await client.getSession();
    const session=verb==="login"
        ? await client.signIn(previous.status==="connected" && !previous.sharing?{reconsent:true}:{})
        : previous;
    if(session.status==="connected"){
        console.log(`Connected as ${accountLabel(session)}. Plan usage ${session.sharing?"enabled":"not enabled"}.`);
    }else console.log("Not connected. Run the login command to connect.");
    console.log("Manage usage: "+usageURL);
}

if(process.argv[1] && fileURLToPath(import.meta.url)===process.argv[1]) {
    main().catch(error=>{
        const code=typeof error?.code==="string" && /^[a-z0-9_]{1,64}$/i.test(error.code)?error.code:"unavailable";
        console.error("AI Golfer ChatGPT connection unavailable ("+code+"). Use local commentary or recheck your setup.");
        process.exitCode=1;
    });
}
