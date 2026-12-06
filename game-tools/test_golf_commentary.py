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

from golf_commentary import Budget, MAX_OUTPUT, MIN_INTERVAL, broker, model_line, request_body

class CommentaryTest(unittest.TestCase):
    def test_prompt_small_and_stateless(self):
        d=request_body(4,"water")
        self.assertEqual(d["reasoning"],{"effort":"none"})
        self.assertEqual(d["max_output_tokens"],MAX_OUTPUT)
        self.assertFalse(d["store"])
        self.assertEqual(d["input"],"Hole 4. The ball finished in water.")
        self.assertLess(len(json.dumps(d)),640)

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

    def test_response_parsing_respects_bounds(self):
        def payload(line):
            return {"status":"completed","output":[{"type":"message","role":"assistant",
                "content":[{"type":"output_text","text":line}]}]}
        self.assertEqual(model_line(payload("That will be hard work from there.")),"That will be hard work from there.")
        for line in ('"Quoted!"',"Starts fine. Keeps going.","Twenty words "*12,"At 50 yards it spins back.","Line\nbreak."):
            self.assertIsNone(model_line(payload(line)))
        self.assertIsNone(model_line({**payload("That finds water."),"status":"incomplete"}))

    def test_real_loopback_path_and_fallback_without_upstream(self):
        requests=[]
        now=[0.]
        def fake(_key,hole,event):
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
