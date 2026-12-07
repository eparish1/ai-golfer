"""Run the golf game with an opt-in, budgeted loopback commentary broker."""
from collections import deque
import argparse
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time
import urllib.request
import unicodedata

from augusta_commentary import HAZARDS, HOLES, RESULTS, TEES, editorial_angle

MODEL="gpt-6-luna"
MAX_OUTPUT=384
MAX_SPOKEN_CHARS=1200
MAX_CALLS=12
DEFAULT_CALLS=6
MIN_INTERVAL=45.
MAX_FULL_CALLS=220
DEFAULT_FULL_CALLS=180
FULL_INTERVAL=0.1
API="https://api.openai.com/v1/responses"
INSTRUCTIONS=("You're an original golf broadcast team speaking in one natural voice. "
              "Lead with the live moment, then only add a detail that earns its airtime. "
              "A routine stroke can get one short sentence; a feature, decision or exceptional result can breathe for two or three. "
              "Use varied openings, real golf terms, contractions and understated reactions. Don't imitate a real host. "
              "Separate measured game facts from possible course strategy. Never add an unseen shot shape, pin, weather, club, intention, ruling, crowd, score or player name. "
              "Earlier shots are history, not the current lie. Output only prose for the announcer to speak.")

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

FACTS.update({
    "fairway":"The ball finished on the fairway.",
    "green":"The ball finished on the green.",
    "putt_close":"The putt stayed out and finished within four feet.",
    "putt_left":"The putt stayed out and left more than four feet.",
    "putt_off_green":"The putt finished off the green.",
    "rough":"The ball finished in the rough.",
    "woodland":"The ball finished among the trees.",
    "path":"The ball finished on the path.",
    "settled":"The ball came to rest. No particular lie was identified.",
    "read_tee":"A tee shot on a par four or par five is coming up.",
    "read_par_three":"A par three tee shot is coming up.",
    "read_approach":"An approach from the fairway is coming up.",
    "read_far_fairway":"The ball is on the fairway with a long way to the green.",
    "read_sand":"The next shot is from a bunker.",
    "read_recovery":"The ball is not on the fairway or green. The next shot is coming up.",
    "read_chip":"The next shot is a chip.",
    "read_pitch":"The next shot is a pitch.",
    "read_tap":"A putt of four feet or less is coming up.",
    "read_lag":"A long putt is coming up.",
    "read_uphill":"The cup is above the ball. An uphill putt is coming up.",
    "read_downhill":"The cup is below the ball. A downhill putt is coming up.",
    "read_putt":"A putt is coming up.",
    "welcome":"Welcome the audience to the tee at Augusta, before play starts.",
    "turn":"The front nine is complete. Welcome the audience to the tenth tee at Augusta.",
})
STRATEGY={
    1:"Angle after the tee shot. A clear look into the green means more than another few yards.",
    2:"The downhill tee shot can run; the green surrounds make the second shot a choice, not an obligation.",
    3:"On a short par four, leave a comfortable shot to the shallow part of the green.",
    4:"The carry matters here, but so does the place where a miss leaves a recovery.",
    5:"The uphill yardage and the inside bunkers pull the tee decision in different directions.",
    6:"A shot can hit the green and still leave the wrong tier. Carry distance matters more than total.",
    7:"The pine corridor narrows the look from the tee; a clean lie matters into the elevated green.",
    8:"The road to the cup doesn't end on the putting surface; the mounds affect the recovery.",
    9:"The downhill drive gives way to an uphill shot. The right tier can matter more than proximity.",
    10:"The old opener is now the back-nine opener. The downhill turn makes position important.",
    11:"Water on the left makes the approach asymmetric. Safe side and best angle are not always the same.",
    12:"Clear the creek but leave room to stop it on a shallow green; direction alone isn't enough.",
    13:"The reward for going in two has to justify carrying the creek. A layup is a decision too.",
    14:"There is no bunker; the contour does the defending. Landing on the wrong section can cost a stroke.",
    15:"The pond turns the second shot into a real decision. Pick the next shot, not just the biggest club.",
    16:"The green falls toward the pond. Where the ball lands and where it stops can be very different.",
    17:"An uphill approach can still release over a green that falls away at the back.",
    18:"The left bunkers and uphill finish reward a drive that leaves a clear approach, not just a long one.",
}

def checked_player_name(value):
    # A display name is local only. Restrict the optional voice address to
    # characters that are also safe for the game's existing speech path.
    name=" ".join(value.strip().split())
    if name.casefold()=="player" or not 1<=len(name)<=24 or not name[0].isascii() or not name[0].isalpha():
        return ""
    return name if all(c.isascii() and (c.isalpha() or c in " '-") for c in name) else ""


def address_player(line,name,hole,event):
    if not line or not name or not (event in ("welcome","turn") or
            event in ("ace","eagle") or (event=="birdie" and hole in (9,18))):
        return line
    addressed=f"{name}, {line[0].lower()+line[1:]}"
    return clean_line(addressed) if len(addressed)<=MAX_SPOKEN_CHARS else line


def distance_note(feet):
    return f"{feet} feet to the cup" if feet < 90 else f"about {(feet + 1) // 3} yards to the cup"


def opening(line):
    # Keep only the spoken lead-in, not full generated transcripts.
    return " ".join(re.findall(r"[a-zA-Z0-9']+",line)[:5]).lower()[:60]


def cue_input(hole,event,context=None):
    name,par,layout=HOLES[hole]
    shot,recent,prior_calls=context or ({},(),())
    fact=FACTS.get(event)
    if event=="color":
        fact="At the tee before play."
    elif event=="follow_color":
        fact="An extra analyst beat before the shot, without repeating the call already given."
    required=[f"Augusta National, hole {hole}, {name}, par {par}.",
              f"Current cue: {fact or 'Offer a detail about this hole.'}"]
    if "stroke" in shot and event not in ("welcome","turn","color"):
        required.append(f"Strokes so far on this hole: {shot['stroke']}.")
    # A ball in water, out of bounds, or already holed has no useful next
    # distance. On other results this is the leave, not the ball's carry.
    play_distance=event not in (HAZARDS | RESULTS | {"welcome","turn","settled"})
    if play_distance and "feet" in shot:
        label="Before the stroke" if event.startswith("read_") or event in ("color","follow_color") else "The leave"
        required.append(f"{label}: {distance_note(shot['feet'])}.")
    notes=[]
    # Keep same-hole sequence most relevant; a different hole may appear as
    # explicitly labeled round context, never as evidence of this ball's lie.
    snippets=[]
    for h,e,d in recent[-2:]:
        snippet=f"No. {h} {e.replace('_',' ')}"
        if "feet" in d and e not in HAZARDS | RESULTS | {"settled"}:
            snippet+=f" ({distance_note(d['feet'])})"
        snippets.append(snippet)
    memory="Recent shots, oldest first: "+"; ".join(snippets)+"." if snippets else ""
    leads=list(dict.fromkeys(filter(None,map(opening,prior_calls))))
    style="Avoid opening with: "+" / ".join(leads)+"." if leads else ""
    layout_note="Course layout, not the current lie: "+layout
    angle="Broadcast assignment: "+editorial_angle(event,hole,shot.get("_edition",0))
    # Put actual game facts first, then differently rank history/layout by
    # broadcast purpose. Constrain by whole sections to protect the helper.
    if event in TEES or event in ("welcome","turn"):
        notes=[layout_note,angle,"Strategy: "+STRATEGY[hole],style,memory]
    elif event in (HAZARDS | RESULTS) or event.startswith("putt_") or event in ("read_tap","read_putt","read_lag","read_uphill","read_downhill"):
        notes=[angle,memory,style,layout_note]
    elif event=="follow_color" or event.startswith("read_"):
        notes=[angle,layout_note,"Strategy: "+STRATEGY[hole],memory,style]
    else:
        notes=[angle,memory,style,layout_note]
    prompt=" ".join(required)
    for part in notes:
        if part and len(prompt)+len(part)+1<=720:
            prompt+=" "+part
    return prompt


def request_body(hole,event,context=None):
    return dict(model=MODEL,instructions=INSTRUCTIONS,
                input=cue_input(hole,event,context),max_output_tokens=MAX_OUTPUT,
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
    if not isinstance(line,str) or len(line)>8192:
        return None
    # Drop code, links and control syntax rather than trying to narrate them.
    if re.search(r"(?:[`$|<>\\]|://|www\.)",line,re.I):
        return None
    line=unicodedata.normalize("NFKD",line)
    line="".join(c for c in line if not unicodedata.combining(c))
    line=line.translate(str.maketrans({
        "’":"'","‘":"'","“":"","”":"","–":"-","—":" - ","…":".",
        "!":".",";":",",":":",",'"':"","(":", ",")":", ",
        "%":" percent","°":" degrees","&":" and ","+":" plus ","−":"-",
    }))
    # Unwrap decoration and read the words, not the formatting marks.
    line=re.sub(r"(?m)^\s*(?:[-*] |\d+[)] )","",line)
    line=re.sub(r"(?i)^\s*(?:commentary|announcer|analyst),\s*","",line)
    line=re.sub(r"(\*{1,2}|_{1,2})(\w(?:[^*_]*?\w)?)\1",r"\2",line)
    line=" ".join(line.split()).lstrip(" ,")
    line=re.sub(r"\s+,",",",line)
    line=re.sub(r"(?:,\s*){2,}",", ",line)
    line=re.sub(r",\s*([.?])",r"\1",line).rstrip(" ,")
    line=re.sub(r"\.{2,}",".",line)
    # Safe to pass as a single quoted argv item. Leading yardages are valid.
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ,.'?-]*",line):
        return None
    if not line.endswith((".", "?")):
        line+="."
    if len(line)<=MAX_SPOKEN_CHARS:
        return line
    # An unusually large response may still contain usable whole sentences.
    # Leave decimal distances and "No. 7" together when choosing the prefix.
    stop=re.compile(r"(?<!\bNo)(?<!\bMr)(?<!\bMs)(?<!\bSt)[.?](?=\s|$)",re.I)
    cutoff=max((m.end() for m in stop.finditer(line) if m.end()<=MAX_SPOKEN_CHARS),default=0)
    return line[:cutoff] or None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def complete(key,hole,event,context=None):
    req=urllib.request.Request(API,data=json.dumps(request_body(hole,event,context)).encode(),
          headers={"Authorization":f"Bearer {key}","Content-Type":"application/json"})
    with urllib.request.build_opener(NoRedirect).open(req,timeout=2.8) as response:
        return model_line(json.loads(response.read(32769)))


class Budget:
    def __init__(self,max_calls,now=time.monotonic,*,full=False):
        if type(max_calls) is not int or not 0<=max_calls<=(MAX_FULL_CALLS if full else MAX_CALLS):
            raise ValueError("Invalid commentary budget")
        self.left=max_calls
        self.now=now
        self.last=float("-inf")
        self.interval=FULL_INTERVAL if full else MIN_INTERVAL
        self.in_flight=False
        self.lock=threading.Lock()

    def reserve(self):
        with self.lock:
            now=self.now()
            if not self.left or self.in_flight or now-self.last<self.interval:
                return False
            self.left-=1  # failures and timeouts still count
            self.last=now
            self.in_flight=True
            return True

    def done(self):
        with self.lock:
            self.in_flight=False


class RoundContext:
    def __init__(self):
        self.shots=deque(maxlen=3)
        self.calls=deque(maxlen=2)
        self.edition=0
        self.lock=threading.Lock()

    def observe(self,hole,event,shot):
        with self.lock:
            if event=="welcome":
                self.shots.clear()
                self.calls.clear()
                self.edition=0
            self.edition+=1
            if event in FACTS and not event.startswith("read_") and event not in ("welcome","turn"):
                item=(hole,event,shot)
                while (self.shots and "stroke" in shot and self.shots[-1][0]==hole
                       and self.shots[-1][2].get("stroke",-1)>=shot["stroke"]):
                    # Repetition or a replay must not be described as an additional stroke.
                    self.shots.pop()
                recent=tuple(self.shots)[-2:]
                self.shots.append(item)
            else:
                recent=tuple(self.shots)
            return {**shot,"_edition":self.edition},recent,tuple(self.calls)

    def remember(self,line):
        if line:
            with self.lock:
                self.calls.append(line)


def broker(key, token, budget, generate=complete, voice=None, *, full=False, player_name=""):
    round_context=RoundContext()
    local_name=checked_player_name(player_name)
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
                if not isinstance(d,dict) or not {"hole","event"}<=set(d)<={"hole","event","stroke","feet"}:
                    raise ValueError()
                hole,event=d["hole"],d["event"]
                if type(hole) is not int or not 1<=hole<=18 or not isinstance(event,str):
                    raise ValueError()
                shot={k:d[k] for k in ("stroke","feet") if k in d}
                if any(type(v) is not int or not 0<=v<={"stroke":40,"feet":3000}[k] for k,v in shot.items()):
                    raise ValueError()
                if not (event in UPSTREAM or (full and (event in FACTS or event in ("color","follow_color")))):
                    raise ValueError()
            except (ValueError,TypeError,OSError):
                self.reply(400)
                return
            context=round_context.observe(hole,event,shot)
            if not getattr(generate,"ready",lambda:True)() or not budget.reserve():
                self.reply(200)
                return
            try:
                line=clean_line(generate(key,hole,event,context))
                round_context.remember(line)
                line=address_player(line,local_name,hole,event)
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
    except subprocess.TimeoutExpired:
        return {"reason":"deadline"}
    except (OSError,ValueError):
        pass
    return {"reason":"helper_error"}


class PlanCommentary:
    def __init__(self,helper=plan_helper,now=time.monotonic):
        self.model=None
        self.disabled=False
        self.helper=helper
        self.now=now
        self.backoff=0.
        self.retry_at=float("-inf")

    def ready(self):
        return not self.disabled and self.now()>=self.retry_at

    def __call__(self,unused_key,hole,event,context=None):
        if not self.ready():
            return None
        started=self.now()
        info=self.helper("comment",{
            "model":self.model,"instructions":INSTRUCTIONS,
            "input":cue_input(hole,event,context),
        })
        if isinstance(info.get("model"),str) and info["model"] in PLAN_MODELS:
            self.model=info["model"]
        state=info.get("disabled")
        if state in ("usage_limit","not_authorized","no_model"):
            self.disabled=True
            reason={"usage_limit":"usage limit reached","not_authorized":"plan permission unavailable",
                    "no_model":"no eligible Luna model available"}[state]
            detail=info.get("detail")
            auth_details={"sign_in_required":"sign-in required", "sharing_off":"plan sharing is off",
                          "http_401":"sign-in rejected (HTTP 401)", "http_403":"access denied (HTTP 403)"}
            if state=="not_authorized" and isinstance(detail,str):
                reason=auth_details.get(detail,reason)
            followup=(" Check: bash scripts/setup-chatgpt-commentary.sh status." if state=="not_authorized"
                      else f" Manage usage: {USAGE_URL}")
            print(f"ChatGPT commentary: {reason}. Local commentary for this session.{followup}",
                  file=sys.stderr,flush=True)
        line=clean_line(info.get("line"))
        reason_code=info.get("reason")
        if line:
            self.backoff=0.
        elif not self.disabled:
            if reason_code=="rate_limit":
                self.backoff=min(60.,2.*self.backoff) if self.backoff else 20.
                self.retry_at=self.now()+self.backoff
                print(f"ChatGPT commentary, hole {hole} ({event}): temporary rate limit. "
                      f"Using local calls for {self.backoff:.0f} seconds before trying again.",
                      file=sys.stderr,flush=True)
            else:
                reason={"deadline":"response timed out","too_long":"response too long",
                        "helper_error":"local sign-in helper unavailable","request_error":"request failed",
                        "empty_response":"model returned empty text"}.get(
                            reason_code if isinstance(reason_code,str) else "", "no usable line returned")
                if isinstance(info.get("line"),str) and info["line"].strip():
                    reason="generated text didn't fit the spoken-line format"
                if reason_code=="deadline":
                    reported_phase=info.get("phase")
                    phase={"model_discovery":"looking up the model","model_response":"waiting for the model",
                           }.get(reported_phase if isinstance(reported_phase,str) else "",
                                 "waiting for the local helper")
                    progress=("partial text arrived" if info.get("gotText") else "no text arrived") if reported_phase=="model_response" else ""
                    reason+=f" after {self.now()-started:.1f}s ({phase}"+(f", {progress})" if progress else ")")
                print(f"ChatGPT commentary, hole {hole} ({event}): {reason}; used local call. "
                      "The next eligible cue can still use ChatGPT.",file=sys.stderr,flush=True)
        return line


def launch(command,calls,source="api",voice_assets=None,*,full=False):
    env=os.environ.copy()
    key=env.pop("AIGOLFER_OPENAI_API_KEY","").strip()
    env.pop("AIGOLFER_COMMENTARY_PORT",None)
    env.pop("AIGOLFER_COMMENTARY_TOKEN",None)
    env.pop("AIGOLFER_COMMENTARY_SOURCE",None)
    env.pop("AIGOLFER_COMMENTARY_DENSITY",None)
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
        server=broker(key,token,Budget(calls,full=full),generator,voice,full=full,
                      player_name=env.get("AIGOLFER_PLAYER_NAME",""))
        env.update(AIGOLFER_COMMENTARY_PORT=str(server.server_port),AIGOLFER_COMMENTARY_TOKEN=token,
                   AIGOLFER_COMMENTARY_SOURCE=source,AIGOLFER_COMMENTARY_DENSITY="all" if full else "highlights")
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        if source=="chatgpt":
            mode="every cue" if full else "highlights only, 45-second cooldown"
            print(f"Using your ChatGPT plan for up to {calls} commentary attempts this launch ({mode}). Manage usage: {USAGE_URL}",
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
    p.add_argument("--density",choices=("highlights","all"),default="highlights")
    p.add_argument("--calls",type=int)
    p.add_argument("--voice-assets",type=Path)
    p.add_argument("command",nargs=argparse.REMAINDER)
    a=p.parse_args()
    command=a.command[1:] if a.command[:1]==["--"] else a.command
    if not command:
        p.error("missing game command")
    full=a.density=="all"
    default=DEFAULT_FULL_CALLS if full else DEFAULT_CALLS
    maximum=MAX_FULL_CALLS if full else MAX_CALLS
    calls=default if a.calls is None else a.calls
    if not 0<=calls<=maximum:
        p.error(f"call budget must be between 0 and {maximum} in {a.density} mode")
    sys.exit(launch(command,calls,a.source,a.voice_assets,full=full))
