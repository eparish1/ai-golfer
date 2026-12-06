"""Run the golf game with an opt-in, budgeted loopback commentary broker."""
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
import urllib.request

MODEL="gpt-6-luna"
MAX_OUTPUT=48
MAX_CALLS=12
DEFAULT_CALLS=6
MIN_INTERVAL=45.
API="https://api.openai.com/v1/responses"
INSTRUCTIONS=("Write one short golf play-by-play sentence (at most 15 words). "
              "Use only the given result. Aim for the calm, unhurried delivery of an original Sunday golf broadcast, without imitating any real person. "
              "Do not add names, yardage, scores, weather, intentions, crowd reactions, advice, "
              "or claims not supplied. No quotes, labels, numbers, or exclamation marks.")

FACTS={
    "water":"The ball finished in water.",
    "out":"The ball finished out of bounds.",
    "sand":"The ball finished in a bunker.",
    "tight":"A shot from off the green finished within a few feet of the cup.",
    "long_putt":"A putt from at least fifteen feet went in.",
    "ace":"The player made a hole in one.",
    "eagle":"The player finished two under par or better on this hole.",
    "birdie":"The player finished one under par on this hole.",
    "par":"The player made par.",
    "bogey":"The player finished one over par.",
    "double":"The player finished two over par or worse on this hole.",
}
# Ordinary scores and sand are always local; don't burn calls on routine play.
UPSTREAM=frozenset(("water","out","tight","long_putt","ace","eagle","birdie","double"))


def request_body(hole,event):
    return dict(model=MODEL,instructions=INSTRUCTIONS,
                input=f"Hole {hole}. {FACTS[event]}",max_output_tokens=MAX_OUTPUT,
                reasoning={"effort":"none"},store=False)


def model_line(data):
    if not isinstance(data,dict) or data.get("status")!="completed":
        return None
    output=data.get("output")
    if not isinstance(output,list):
        return None
    texts=[]
    for item in output:
        if not isinstance(item,dict) or item.get("type")!="message" or item.get("role")!="assistant":
            continue
        parts=item.get("content")
        if not isinstance(parts,list):
            continue
        for content in parts:
            if isinstance(content,dict) and content.get("type")=="output_text" and isinstance(content.get("text"),str):
                texts.append(content["text"])
    if len(texts)!=1:
        return None
    return clean_line(texts[0])


def clean_line(line):
    if not isinstance(line,str):
        return None
    line=line.strip()
    if not 4<=len(line)<=125 or any(not (c.isascii() and (c.isalpha() or c in " ,.'-?")) for c in line):
        return None
    words=line.split()
    if len(words)>15 or any(len(word)>22 for word in words) or line.count(".")+line.count("?")!=1 or line[-1] not in ".?":
        return None
    return line


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def complete(key,hole,event):
    req=urllib.request.Request(API,data=json.dumps(request_body(hole,event)).encode(),
          headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"})
    with urllib.request.build_opener(NoRedirect).open(req,timeout=2.8) as response:
        return model_line(json.loads(response.read(32769)))


class Budget:
    def __init__(self,max_calls,now=time.monotonic):
        if type(max_calls) is not int or not 0<=max_calls<=MAX_CALLS:
            raise ValueError("Invalid commentary budget")
        self.left=max_calls
        self.now=now
        self.last=float("-inf")
        self.in_flight=False
        self.lock=threading.Lock()

    def reserve(self):
        with self.lock:
            now=self.now()
            if not self.left or self.in_flight or now-self.last<MIN_INTERVAL:
                return False
            self.left-=1  # failures and timeouts still count
            self.last=now
            self.in_flight=True
            return True

    def done(self):
        with self.lock:
            self.in_flight=False


def broker(key, token, budget, generate=complete, voice=None):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.request.settimeout(3.)

        def log_message(self,*args):
            pass

        def reply_bytes(self,code,data,content_type):
            self.send_response(code)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Connection","close")
            self.end_headers()
            try:
                self.wfile.write(data)
            except OSError:
                pass  # the game may have moved on to the next stroke

        def reply(self,code,line=None,voice_id=None):
            data={"line":line}
            if voice_id:
                data["voice_id"]=voice_id
            self.reply_bytes(code,json.dumps(data).encode(),"application/json")

        def authorized(self):
            return hmac.compare_digest(self.headers.get("Authorization","").encode(),
                                       ("Bearer "+token).encode())

        def do_GET(self):
            if not self.authorized():
                self.reply(403)
                return
            ident=self.path.removeprefix("/voice/")
            if (voice is None or not self.path.startswith("/voice/") or len(ident)!=32
                    or any(c not in "0123456789abcdef" for c in ident)):
                self.reply(404)
                return
            data=voice.take(ident)
            self.reply_bytes(200 if data else 204,data or b"","application/octet-stream")

        def do_POST(self):
            if self.path!="/comment" or not self.authorized():
                self.reply(403)
                return
            try:
                n=int(self.headers.get("Content-Length","0"))
                if not 1<=n<=160:
                    raise ValueError()
                d=json.loads(self.rfile.read(n))
                if not isinstance(d,dict) or set(d)!={"hole","event"}:
                    raise ValueError()
                hole,event=d["hole"],d["event"]
                if type(hole) is not int or not 1<=hole<=18 or not isinstance(event,str) or event not in UPSTREAM:
                    raise ValueError()
            except (ValueError,TypeError,OSError):
                self.reply(400)
                return
            if not budget.reserve():
                self.reply(200)
                return
            try:
                line=clean_line(generate(key,hole,event))
            except (OSError,ValueError,TypeError):
                line=None
            finally:
                budget.done()
            self.reply(200,line,voice.submit(line) if line and voice is not None else None)

    return ThreadingHTTPServer(("127.0.0.1",0),Handler)


PLAN_MODELS=frozenset(("gpt-6-luna","gpt-5.6-luna"))
USAGE_URL="https://chatgpt.com/settings/usage"


def plan_helper(verb, payload=None, timeout=75):
    # A timeout on the game's loopback request does not kill this SDK process:
    # it may be persisting a freshly rotated refresh credential.
    env={name:os.environ[name] for name in ("HOME","PATH","TMPDIR","LANG","LC_ALL") if name in os.environ}
    here=Path(__file__).resolve().parent
    local_node=here.parent / "data" / "commentary-runtime" / "node" / "bin" / "node"
    node=str(local_node) if local_node.is_file() and os.access(local_node,os.X_OK) else "node"
    try:
        result=subprocess.run([node,str(here / "golf_chatgpt.mjs"),verb],
            input=json.dumps(payload) if payload is not None else "",
            timeout=timeout,capture_output=True,text=True,env=env,check=False)
        if result.returncode==0 and len(result.stdout)<1024:
            data=json.loads(result.stdout)
            if isinstance(data,dict):
                return data
    except (OSError,subprocess.TimeoutExpired,ValueError):
        pass
    return {}


class PlanCommentary:
    def __init__(self,helper=plan_helper):
        self.model=None
        self.disabled=False
        self.helper=helper

    def __call__(self,unused_key,hole,event):
        if self.disabled:
            return None
        info=self.helper("comment",{
            "model":self.model,"instructions":INSTRUCTIONS,
            "input":f"Hole {hole}. {FACTS[event]}",
        })
        if isinstance(info.get("model"),str) and info["model"] in PLAN_MODELS:
            self.model=info["model"]
        state=info.get("disabled")
        if state in ("usage_limit","not_authorized","no_model"):
            self.disabled=True
            reason={"usage_limit":"usage limit reached","not_authorized":"plan permission unavailable",
                    "no_model":"no eligible Luna model available"}[state]
            print(f"ChatGPT commentary: {reason}. Local commentary for this session. Manage usage: {USAGE_URL}",
                  file=sys.stderr,flush=True)
        return clean_line(info.get("line"))


def launch(command,calls,source="api",voice_assets=None):
    env=os.environ.copy()
    key=env.pop("AIGOLFER_OPENAI_API_KEY","").strip()
    env.pop("AIGOLFER_COMMENTARY_PORT",None)
    env.pop("AIGOLFER_COMMENTARY_TOKEN",None)
    env.pop("AIGOLFER_COMMENTARY_SOURCE",None)
    env.pop("OPENAI_API_KEY",None)
    server=None
    if source=="chatgpt":
        # Do not cross over to an API key even if one is set in the shell.
        key=""
        generator=PlanCommentary()
        if calls and plan_helper("probe",timeout=3).get("sharing") is True:
            key="chatgpt-plan"  # marker, not a credential; SDK owns credentials
        elif calls:
            print("ChatGPT plan commentary unavailable. Using local calls. "
                  "Check: bash scripts/setup-chatgpt-commentary.sh status",flush=True)
        else:
            print("ChatGPT plan commentary budget is zero. Using local calls.",flush=True)
    else:
        generator=complete
    if key and calls:
        token=secrets.token_hex(24)
        voice=None
        if voice_assets is not None:
            from golf_live_voice import LiveVoice, load_voice
            voice=LiveVoice(lambda:load_voice(voice_assets))
            print("Fresh commentary will use the local neural announcer when ready.",flush=True)
        server=broker(key,token,Budget(calls),generator,voice)
        env.update(AIGOLFER_COMMENTARY_PORT=str(server.server_port),AIGOLFER_COMMENTARY_TOKEN=token,
                   AIGOLFER_COMMENTARY_SOURCE=source)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        if source=="chatgpt":
            print(f"Using your ChatGPT plan for up to {calls} commentary attempts this launch. Manage usage: {USAGE_URL}",
                  flush=True)
        else:
            print(f"AI commentary: at most {calls} API calls this session, with local fallback.",flush=True)
    elif source=="api":
        print("AI commentary: no dedicated API key or budget. Using local calls only.",flush=True)
    try:
        with subprocess.Popen(command,env=env) as child:
            try:
                return child.wait()
            except KeyboardInterrupt:
                child.terminate()
                try:
                    child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    child.kill()
                return 130
    finally:
        if server:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",choices=("api","chatgpt"),default="api")
    p.add_argument("--calls",type=int,choices=range(MAX_CALLS+1),default=DEFAULT_CALLS)
    p.add_argument("--voice-assets",type=Path)
    p.add_argument("command",nargs=argparse.REMAINDER)
    a=p.parse_args()
    command=a.command[1:] if a.command[:1]==["--"] else a.command
    if not command:
        p.error("missing game command")
    sys.exit(launch(command,a.calls,a.source,a.voice_assets))
