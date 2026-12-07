#!/usr/bin/env python3
"""Offline asset generation; never invoked by the game launcher."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent.parent
CPP = ROOT / "unreal/Source/AIGolfer/GolfWalkerBroadcast.cpp"
CLIPS = ROOT / "unreal/Content/GolfAnnouncer"
RATE = 16000


def lines():
    code = CPP.read_text()
    parts = [
        code.split("const TCHAR* LocalLine(", 1)[1].split("bool SafeLine(", 1)[0],
        code.split("void AGolfWalker::WelcomeBroadcast()", 1)[1].split("void AGolfWalker::ClearBroadcast()", 1)[0],
    ]
    return list(dict.fromkeys(x for part in parts for x in re.findall(r'TEXT\("([^"]*)"\)', part) if x))


def cue_file(line):
    h = 2166136261
    for b in line.encode("ascii"):
        h = ((h ^ b) * 16777619) & 0xffffffff
    return f"{h:08x}.pcm"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    p.add_argument("--missing-only", action="store_true", help="Keep the already recorded lines.")
    p.add_argument("--model", type=Path)
    p.add_argument("--voices", type=Path)
    a = p.parse_args()
    all_lines = lines()
    if len(all_lines) < 15 or len(set(map(cue_file, all_lines))) != len(all_lines):
        raise ValueError("Narrator cue list or hash collision")
    if a.check:
        import struct
        assert {cue_file(x) for x in all_lines} <= {x.name for x in CLIPS.glob("*.pcm")}
        for line in all_lines:
            spoke = (CLIPS / cue_file(line)).read_bytes()
            assert len(spoke) % 2 == 0 and RATE * 2 * .25 <= len(spoke) <= RATE * 2 * 6.0
            mag = max(abs(a) for (a,) in struct.iter_unpack("<h", spoke))
            assert 5000 < mag <= 30000, (line, mag)
        print(f"{len(all_lines)} local calls matched playable PCM clips.")
        return
    if not a.model or not a.voices:
        p.error("--model and --voices required to synthesize clips")
    import numpy as np
    import soundfile as sf
    from kokoro_onnx import Kokoro
    tts = Kokoro(str(a.model), str(a.voices))
    CLIPS.mkdir(parents=True, exist_ok=True)
    mix = .70 * tts.get_voice_style("am_michael") + .30 * tts.get_voice_style("am_adam")
    with tempfile.TemporaryDirectory() as d:
        wav = Path(d) / "source.wav"
        for line in all_lines:
            if a.missing_only and (CLIPS / cue_file(line)).is_file():
                continue
            pcm, fs = tts.create(line, voice=mix, speed=.93, lang="en-us")
            active = np.flatnonzero(abs(pcm) > .004)
            if len(active):
                pcm = pcm[max(0, active[0]-int(.04*fs)):active[-1]+int(.15*fs)+1]
            pcm = np.concatenate([np.zeros(round(fs*.045)), pcm, np.zeros(round(fs*.065))])
            peak = np.max(np.abs(pcm))
            if peak > 0:
                pcm *= .78 / peak
            sf.write(wav, pcm, fs)
            subprocess.run(["ffmpeg","-v","error","-y","-i",str(wav),"-ar",str(RATE),"-ac","1",
                            "-f","s16le",str(CLIPS / cue_file(line))],check=True)
            print(cue_file(line), f"{len(pcm)/fs:.2f}s", line, flush=True)
if __name__ == "__main__":
    main()
