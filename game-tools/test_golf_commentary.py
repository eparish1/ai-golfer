from io import StringIO
import json
import os
import subprocess
import sys
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from golf_live_voice import LiveVoice, MIN_BYTES
from augusta_commentary import HOLES, LANES, editorial_angle, editorial_lane
from golf_commentary import address_player, checked_player_name, RoundContext, Budget, MAX_OUTPUT, MIN_INTERVAL, MAX_FULL_CALLS, FULL_INTERVAL, broker, model_line, request_body, PlanCommentary, launch, plan_helper, clean_line, INSTRUCTIONS, MAX_SPOKEN_CHARS

class CommentaryTest(unittest.TestCase):
    def test_prompt_is_bounded_and_grounded(self):
        d=request_body(4,"water")
        self.assertEqual(d["reasoning"],{"effort":"none"})
        self.assertEqual(d["max_output_tokens"],MAX_OUTPUT)
        self.assertFalse(d["store"])
        self.assertIn("Flowering Crab Apple, par 3",d["input"])
        self.assertIn("The ball finished in water.",d["input"])
        self.assertLess(len(json.dumps(d)),1250)

    def test_course_cards_and_memory_are_bounded(self):
        self.assertEqual(set(HOLES),set(range(1,19)))
        self.assertEqual(sum(card[1] for card in HOLES.values()),72)
        history=RoundContext()
        for i in range(1,8):
            history.observe(12,"rough",{"stroke":i,"feet":330})
            history.remember("One short generic line.")
        context=history.observe(13,"read_tee",{"stroke":0,"feet":1500})
        self.assertEqual(len(context[1]),3)
        self.assertEqual(len(context[2]),2)
        text=request_body(13,"read_tee",context)["input"]
        self.assertIn("Azalea",text)
        self.assertIn("No. 12 rough",text)
        self.assertIn("500 yards",text)
        self.assertLessEqual(len(text),720)
        self.assertEqual(history.observe(1,"welcome",{})[1:],((),()))

    def test_color_and_player_name_stay_grounded(self):
        for i in HOLES:
            self.assertIn("Strategy:",request_body(i,"color")["input"])
            self.assertIn("Strategy:",request_body(i,"follow_color")["input"])
        for invalid in ("Player", "Sam \"Player", "-dash", "42", "A"*25, "Hołek"):
            self.assertEqual(checked_player_name(invalid),"")
        name=checked_player_name(" Eric   O'Neal ")
        self.assertEqual(name,"Eric O'Neal")
        self.assertEqual(address_player("Welcome to Augusta.",name,1,"welcome"),
                         "Eric O'Neal, welcome to Augusta.")
        self.assertEqual(address_player("In the fairway.",name,1,"fairway"),"In the fairway.")
        self.assertNotIn(name,json.dumps(request_body(1,"welcome")))

    def test_rundown_varies_but_never_changes_the_shot_fact(self):
        self.assertLessEqual(len(INSTRUCTIONS),720)
        sample=("welcome","read_par_three","read_approach","read_chip","read_lag",
                "fairway","water","putt_left","birdie")
        self.assertEqual(set(editorial_lane(e) for e in sample),set(LANES))
        for event in sample:
            self.assertNotEqual(editorial_angle(event,12,0),editorial_angle(event,12,1))
        history=RoundContext()
        first=request_body(12,"fairway",history.observe(12,"fairway",{"stroke":1,"feet":180}))
        second=request_body(12,"fairway",history.observe(12,"fairway",{"stroke":2,"feet":90}))
        third=request_body(12,"water",history.observe(12,"water",{"stroke":3,"feet":11}))
        for body in (first,second):
            self.assertIn("The ball finished on the fairway.",body["input"])
        self.assertNotEqual(first["input"].split("Broadcast assignment: ")[1].split(". ")[0],
                            second["input"].split("Broadcast assignment: ")[1].split(". ")[0])
        self.assertIn("The leave: about 60 yards",first["input"])
        self.assertIn("The ball finished in water.",third["input"])
        self.assertNotIn("11 feet",third["input"])
        missed=request_body(12,"read_lag",history.observe(12,"read_lag",{"stroke":3,"feet":36}))
        self.assertIn("Before the stroke: 36 feet",missed["input"])
        self.assertIn("No. 12 water.",missed["input"])

    def test_compact_repeat_memory_keeps_text_and_grounding_in_bounds(self):
        history=RoundContext()
        history.observe(11,"rough",{"stroke":3,"feet":270})
        history.remember("Well now here's something different. "+"Long sentence. "*60)
        history.remember("That's going to matter. "+"More stale transcript. "*60)
        packet=request_body(12,"color",history.observe(12,"color",{"stroke":0,"feet":630}))
        self.assertLessEqual(len(packet["input"]),720)
        self.assertIn("Rae's Creek",packet["input"])
        self.assertIn("about 210 yards",packet["input"])
        self.assertIn("well now here's something different",packet["input"])
        self.assertNotIn("stale transcript",packet["input"])
        self.assertNotIn("Long sentence",packet["input"])

    def test_budget_counts_failures_and_limits_attempts(self):
        now=[10.]
        b=Budget(2,lambda:now[0])
        self.assertTrue(b.reserve())
        now[0]+=MIN_INTERVAL
        self.assertFalse(b.reserve())
        b.done()
        self.assertTrue(b.reserve())
        b.done()
        now[0]+=100
        self.assertFalse(b.reserve())
        self.assertFalse(Budget(0).reserve())
        with self.assertRaises(ValueError):
            Budget(13)

    def test_every_cue_cooldown_is_one_tenth_of_a_second(self):
        now=[100.]
        budget=Budget(3,lambda:now[0],full=True)
        self.assertEqual(FULL_INTERVAL,.1)
        self.assertTrue(budget.reserve())
        now[0]=100.11
        self.assertFalse(budget.reserve())  # a slow request is still in flight
        budget.done()
        self.assertTrue(budget.reserve())
        budget.done()
        now[0]=100.20
        self.assertFalse(budget.reserve())
        now[0]=100.22
        self.assertTrue(budget.reserve())

    def test_response_parsing_respects_bounds(self):
        def payload(line):
            return {"status":"completed","output":[{"type":"message","role":"assistant",
                "content":[{"type":"output_text","text":line}]}]}
        self.assertEqual(model_line(payload("That will be hard work from there.")),"That will be hard work from there.")
        for line in ('Use $(bad).',"Twenty words "*120,' `script` ','A command! | nope.'):
            self.assertIsNone(model_line(payload(line)))
        self.assertEqual(model_line(payload('“It leaves 18 feet!”')),"It leaves 18 feet.")
        self.assertEqual(model_line(payload("That finds the rough. The angle gets tighter.")),
                         "That finds the rough. The angle gets tighter.")
        self.assertEqual(model_line(payload("Leaves a shorter putt")),"Leaves a shorter putt.")
        self.assertEqual(model_line(payload("That’s well placed.")),"That's well placed.")
        self.assertIsNone(model_line({**payload("That finds water."),"status":"incomplete"}))

    def test_natural_and_long_commentary_is_not_rejected(self):
        play="150 yards left, but the rough could take spin off it."
        self.assertEqual(clean_line(play),play)
        self.assertEqual(clean_line('Analyst: **150 yards** (and a flyer lie) at No. 1.'),
                         "150 yards, and a flyer lie, at No. 1.")
        self.assertEqual(clean_line('It takes a “flyer” at 50% power.'),
                         "It takes a flyer at 50 percent power.")
        self.assertEqual(clean_line("Résumé with a 45° wedge!"),"Resume with a 45 degrees wedge.")
        sentences=("The rough takes spin off the ball, so that front flag is a much less inviting target than it looks. "
                   "There is plenty of green behind it, and leaving an uphill putt is a better result than chasing the perfect yardage. "
                   "That right bunker also makes a useful target if the player is trying to shape a shot away from the trouble. "
                   "The center is still the safer play if there is any doubt about how the ball will come out.")
        self.assertGreater(len(sentences),350)
        self.assertEqual(clean_line(sentences),sentences)
        self.assertEqual(clean_line(sentences+" "+("This tangential thought never ends "*80)),sentences)
        self.assertEqual(clean_line("No. 7 leaves 17.5 yards."),"No. 7 leaves 17.5 yards.")
        self.assertIsNone(clean_line("Look at https://example.com before you hit."))
        self.assertIsNone(clean_line("a"*(MAX_SPOKEN_CHARS+1)))

    def test_real_loopback_path_and_fallback_without_upstream(self):
        requests=[]
        now=[0.]
        def fake(_key,hole,event,context):
            requests.append((hole,event))
            if event=="out":
                raise TimeoutError()
            return "It settles in the water."
        server=broker("unused","test-secret",Budget(2,lambda:now[0]),fake)
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        def call(event,hole=4,token="test-secret",extra=None):
            body={"hole":hole,"event":event}
            if extra:body.update(extra)
            r=urllib.request.Request(f"http://127.0.0.1:{server.server_port}/comment",
                data=json.dumps(body).encode(),headers={"Authorization":"Bearer "+token})
            try:
                with urllib.request.urlopen(r,timeout=2) as response:
                    return response.status,json.load(response)["line"]
            except urllib.error.HTTPError as e:
                with e:
                    return e.code,None
        try:
            self.assertEqual(call("water",token="bad"),(403,None))
            self.assertEqual(call("water",hole=True),(400,None))
            self.assertEqual(call("par"),(400,None))
            self.assertEqual(call("water",extra={"prompt":"not allowed"}),(400,None))
            for invalid in ({"stroke":True},{"feet":3001},{"feet":"eight"}):
                self.assertEqual(call("water",extra=invalid),(400,None))
            self.assertEqual(call("water"),(200,"It settles in the water."))
            self.assertEqual(call("out"),(200,None))
            now[0]+=MIN_INTERVAL
            self.assertEqual(call("out"),(200,None))
            now[0]+=MIN_INTERVAL
            self.assertEqual(call("tight"),(200,None))
            self.assertEqual(requests,[(4,"water"),(4,"out")])
        finally:
            server.shutdown()
            server.server_close()
            thread.join()

    def test_full_mode_grounding_includes_recent_shots(self):
        seen=[]
        now=[0.]
        def fake(_key,hole,event,context):
            seen.append((hole,event,request_body(hole,event,context)["input"]))
            return "A fresh line for the round."
        server=broker("unused","test-secret",Budget(5,lambda:now[0],full=True),fake,full=True)
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        def request(event,hole=12,**shot):
            data=json.dumps({"hole":hole,"event":event,**shot}).encode()
            req=urllib.request.Request(f"http://127.0.0.1:{server.server_port}/comment",
                data=data,headers={"Authorization":"Bearer test-secret"})
            with urllib.request.urlopen(req,timeout=2) as response:
                return json.load(response)["line"]
        try:
            self.assertIsNotNone(request("welcome",1))
            self.assertIsNone(request("read_chip")) # one brief pacing guard
            now[0]+=FULL_INTERVAL+.001
            self.assertIsNotNone(request("read_chip"))
            now[0]+=FULL_INTERVAL+.001
            self.assertIsNotNone(request("fairway",stroke=1,feet=180))
            self.assertIn("about 60 yards",seen[-1][2])
            now[0]+=FULL_INTERVAL+.001
            self.assertIsNotNone(request("putt_left",stroke=2,feet=8))
            self.assertIn("No. 12 fairway (about 60 yards",seen[-1][2])
            self.assertIn("8 feet",seen[-1][2])
            now[0]+=FULL_INTERVAL+.001
            with self.assertRaises(urllib.error.HTTPError) as bad:
                request("color",19)
            self.assertEqual(bad.exception.code,400)
            self.assertIsNotNone(request("color"))
            self.assertIn("Rae's Creek",seen[-1][2])
            self.assertIn("Recent shots",seen[-1][2])
            self.assertLessEqual(len(seen[-1][2]),720)
            now[0]+=FULL_INTERVAL+.001
            self.assertIsNone(request("bogey"))
            self.assertEqual([x[1] for x in seen],["welcome","read_chip","fairway","putt_left","color"])
        finally:
            server.shutdown()
            server.server_close()
            worker.join()
        self.assertTrue(Budget(MAX_FULL_CALLS,full=True).reserve())
        with self.assertRaises(ValueError):
            Budget(MAX_FULL_CALLS+1,full=True)

    def test_transient_plan_throttle_does_not_disable_the_round(self):
        replies=iter([{"model":"gpt-6-luna","reason":"rate_limit"},
                      {"model":"gpt-6-luna","line":"It settles in the rough."}])
        now=[0.]
        plan=PlanCommentary(lambda *args:next(replies),lambda:now[0])
        self.assertIsNone(plan("unused",4,"rough"))
        self.assertFalse(plan.disabled)
        self.assertFalse(plan.ready())
        self.assertIsNone(plan("unused",5,"rough"))
        now[0]+=20.
        self.assertEqual(plan("unused",5,"rough"),"It settles in the rough.")

    def test_fresh_text_arrives_before_local_audio_without_extra_plan_calls(self):
        release=threading.Event()
        calls=[]
        pcm=b"\x00\x05"*MIN_BYTES
        def synth(line):
            self.assertEqual(line,"The putt takes one last turn.")
            self.assertTrue(release.wait(2.))
            return pcm
        def generate(key,hole,event,context):
            calls.append((hole,event))
            return "The putt takes one last turn."
        voice=LiveVoice(lambda:synth)
        self.assertTrue(voice.loaded.wait(1.))
        budget=Budget(1)
        server=broker("unused","test-secret",budget,generate,voice)
        worker=threading.Thread(target=server.serve_forever,daemon=True)
        worker.start()
        def url(path, data=None, token="test-secret"):
            r=urllib.request.Request(f"http://127.0.0.1:{server.server_port}{path}",
                  data=data,headers={"Authorization":"Bearer "+token})
            return urllib.request.urlopen(r,timeout=4.)
        try:
            with url("/comment",b'{"hole":12,"event":"long_putt"}') as response:
                text=json.load(response)
            self.assertEqual(text["line"],"The putt takes one last turn.")
            route="/voice/"+text["voice_id"]
            with self.assertRaises(urllib.error.HTTPError) as deny:
                url(route,token="wrong")
            self.assertEqual(deny.exception.code,403)
            release.set()
            with url(route) as response:
                self.assertEqual(response.status,200)
                self.assertEqual(response.read(),pcm)
            with url(route) as response:
                self.assertEqual(response.status,204)
            self.assertEqual(calls,[(12,"long_putt")])
            self.assertEqual(budget.left,0)
        finally:
            release.set()
            server.shutdown()
            server.server_close()
            worker.join()

    def test_accepts_full_caption_audio_past_the_old_limit(self):
        audio=b"\x00\x05"*(16000*8)
        voice=LiveVoice(lambda:lambda _line: audio)
        self.assertTrue(voice.loaded.wait(1.))
        key=voice.submit("That putt starts uphill before it slips away toward the back of the green.")
        self.assertEqual(voice.take(key),audio)

    def test_slow_or_invalid_speech_keeps_text(self):
        voice=LiveVoice(lambda:lambda _line:b"too short")
        self.assertTrue(voice.loaded.wait(1.))
        key=voice.submit("Some valid text.")
        self.assertIsNotNone(key)
        self.assertIsNone(voice.take(key))
        self.assertIsNone(voice.take(key))

    def test_plan_uses_only_small_models_and_stops_after_usage_limit(self):
        observed=[]
        def fake(verb,payload):
            observed.append((verb,payload))
            if len(observed)==1:
                return {"model":"gpt-6-luna","line":"It finds the water."}
            return {"disabled":"usage_limit"}
        plan=PlanCommentary(fake)
        self.assertEqual(plan("not-a-secret",4,"water"),"It finds the water.")
        self.assertEqual(observed[0][1]["model"],None)
        self.assertIsNone(plan("not-a-secret",6,"eagle"))
        self.assertEqual(observed[1][1]["model"],"gpt-6-luna")
        self.assertTrue(plan.disabled)
        self.assertIsNone(plan("not-a-secret",8,"birdie"))
        self.assertEqual(len(observed),2)

    def test_plan_deadline_logs_the_phase_without_disabling_later_cues(self):
        now=[0.]
        def slow(*args):
            now[0]=6.3
            return {"reason":"deadline","phase":"model_response"}
        plan=PlanCommentary(slow,lambda:now[0])
        with patch("sys.stderr",new_callable=StringIO) as logged:
            self.assertIsNone(plan("unused",2,"sand"))
        self.assertIn("after 6.3s (waiting for the model, no text arrived)",logged.getvalue())
        self.assertTrue(plan.ready())

    def test_plan_helper_uses_project_node_without_shell_setup(self):
        with patch("pathlib.Path.is_file",return_value=True), \
             patch("golf_commentary.os.access",return_value=True), \
             patch("golf_commentary.subprocess.run") as run:
            run.return_value.returncode=0
            run.return_value.stdout='{"sharing":true}'
            self.assertEqual(plan_helper("probe",timeout=3),{"sharing":True})
        argv=run.call_args.args[0]
        self.assertTrue(argv[0].endswith("/data/commentary-runtime/node/bin/node"))
        self.assertTrue(argv[1].endswith("/game-tools/golf_chatgpt.mjs"))
        self.assertNotIn("NODE_OPTIONS",run.call_args.kwargs["env"])

    def test_plan_without_opt_in_never_spends_an_api_key(self):
        code=("import os; assert 'AIGOLFER_OPENAI_API_KEY' not in os.environ;"
              " assert 'OPENAI_API_KEY' not in os.environ;"
              " assert 'AIGOLFER_COMMENTARY_PORT' not in os.environ")
        with patch.dict(os.environ,{"AIGOLFER_OPENAI_API_KEY":"fake-key","OPENAI_API_KEY":"another-fake"}), \
             patch("golf_commentary.plan_helper",return_value={"sharing":False}) as check:
            self.assertEqual(launch([sys.executable,"-c",code],6,"chatgpt"),0)
        check.assert_called_once_with("probe",timeout=3)

    def test_editor_process_does_not_receive_api_credential(self):
        script=Path(__file__).with_name("golf_commentary.py")
        code=("import os; assert 'AIGOLFER_OPENAI_API_KEY' not in os.environ;"
              " assert len(os.environ['AIGOLFER_COMMENTARY_TOKEN'])==48;"
              " assert int(os.environ['AIGOLFER_COMMENTARY_PORT'])>0")
        with patch.dict(os.environ,{"AIGOLFER_OPENAI_API_KEY":"fake-no-network"}):
            result=subprocess.run([sys.executable,str(script),"--calls","1","--",sys.executable,"-c",code],
                                  capture_output=True,text=True,timeout=8)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertNotIn("fake-no-network",result.stdout+result.stderr)

if __name__=="__main__":
    unittest.main()
