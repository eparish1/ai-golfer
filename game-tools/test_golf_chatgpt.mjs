import test from "node:test";
import assert from "node:assert/strict";
import {boundedComment,pickModel,commentaryDeadlineMs} from "./golf_chatgpt.mjs";

assert.equal(commentaryDeadlineMs,6000);
const payload={model:null,input:"Hole 7. The ball finished in water.",instructions:"One short golf call."};

test("only discovers supported low-cost models from the signed-in user's catalog",()=>{
    assert.equal(pickModel([{slug:"gpt-6.2-astra"},{slug:"gpt-5.6-luna"},{slug:"gpt-6-luna"}]),"gpt-6-luna");
    assert.equal(pickModel([{slug:"gpt-5.6-luna"}]),"gpt-5.6-luna");
    assert.equal(pickModel([{slug:"gpt-6.2-astra"}]),null);
});

test("sharing permission is required and missing Luna does not trigger a paid alternative",async()=>{
    const noSharing={getSession:async()=>({sharing:false}),listModels:()=>assert.fail(),streamResponse:()=>assert.fail()};
    assert.equal((await boundedComment(noSharing,payload)).disabled,"not_authorized");
    const noLuna={...noSharing,getSession:async()=>({sharing:true}),listModels:async()=>[{slug:"gpt-6.2-astra"}]};
    assert.equal((await boundedComment(noLuna,payload)).disabled,"no_model");
});

test("streams one stateless prompt and reuses the selected model",async()=>{
    const client={
        getSession:async()=>({sharing:true}),
        listModels:async()=>[{slug:"gpt-6-luna"}],
        async streamResponse(o){
            assert.equal(o.model,"gpt-6-luna");
            assert.deepEqual(o.input,[{role:"user",content:payload.input}]);
            assert.equal(o.instructions,payload.instructions);
            assert.ok(!("max_output_tokens" in o));
            o.onDelta("Into the water.");
            return {text:"Into the water."};
        },
    };
    assert.deepEqual(await boundedComment(client,payload),{line:"Into the water.",model:"gpt-6-luna"});
    assert.deepEqual(await boundedComment({...client,listModels:()=>assert.fail()},
        {...payload,model:"gpt-6-luna"}),{line:"Into the water.",model:"gpt-6-luna"});
});

test("overlong stream is cancelled; plan usage limit clearly disables remote calls",async()=>{
    const client={getSession:async()=>({sharing:true}),listModels:async()=>[{slug:"gpt-6-luna"}],
        async streamResponse(o){o.onDelta("a".repeat(2401));assert.ok(o.signal.aborted);o.signal.throwIfAborted();}};
    assert.equal((await boundedComment(client,payload)).line,null);
    client.streamResponse=async()=>{throw {code:"subscription_sharing_usage_limit_exceeded"};};
    assert.equal((await boundedComment(client,payload)).disabled,"usage_limit");
});

test("a generic throttle does not disable later ChatGPT calls",async()=>{
    let requests=0;
    const client={getSession:async()=>({sharing:true}),listModels:async()=>[{slug:"gpt-6-luna"}],
        async streamResponse(){
            if(++requests===1)throw {status:429};
            return {text:"It finds the water."};
        }};
    const first=await boundedComment(client,payload);
    assert.equal(first.reason,"rate_limit");
    assert.equal(first.disabled,undefined);
    const later=await boundedComment(client,{...payload,model:first.model});
    assert.equal(later.line,"It finds the water.");
    assert.equal(requests,2);
});

test("an empty model reply and a denied session have distinct diagnostics",async()=>{
    const client={getSession:async()=>({sharing:true}),listModels:async()=>[{slug:"gpt-6-luna"}],
        streamResponse:async()=>({text:"  "})};
    assert.equal((await boundedComment(client,payload)).reason,"empty_response");
    client.streamResponse=async()=>{throw {status:403};};
    const denied=await boundedComment(client,payload);
    assert.equal(denied.disabled,"not_authorized");
    assert.equal(denied.detail,"http_403");
});

test("keeps only a completed thought when the stream deadline is reached",async()=>{
    const client={getSession:async()=>({sharing:true}),listModels:async()=>[{slug:"gpt-6-luna"}],
        async streamResponse(o){
            o.onDelta("Into the short grass. No. 7 opens up from here. That leaves");
            await new Promise(resolve=>setTimeout(resolve,20));
            o.signal.throwIfAborted();
        }};
    const result=await boundedComment(client,payload,5);
    assert.equal(result.line,"Into the short grass. No. 7 opens up from here.");
    client.streamResponse=async o=>{
        o.onDelta("Into the short");
        await new Promise(resolve=>setTimeout(resolve,20));
        o.signal.throwIfAborted();
    };
    const partial=await boundedComment(client,payload,5);
    assert.equal(partial.reason,"deadline");
    assert.equal(partial.gotText,true);
});

test("keeps finished commentary longer than the old stream limit",async()=>{
    const line="There is quite a bit in that lie. ".repeat(12).trim();
    const client={getSession:async()=>({sharing:true}),listModels:async()=>[{slug:"gpt-6-luna"}],
        async streamResponse(o){o.onDelta(line);assert.ok(!o.signal.aborted);return {text:line};}};
    assert.equal((await boundedComment(client,payload)).line,line);
});
