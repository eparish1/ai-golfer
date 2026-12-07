"""Optional local synthetic speech, with one bounded in-flight audio job."""
from dataclasses import dataclass, field
from pathlib import Path
import secrets
import sys
import threading
import time

RATE = 16000
MIN_BYTES = 8000
MAX_BYTES = RATE * 2 * 30  # mono s16le; longer monologues use macOS voice
AUDIO_WAIT = 2.8
VOICE_TTL = 7.
MODEL = "kokoro-v1.0.int8.onnx"
VOICES = "voices-v1.0.bin"


@dataclass
class VoiceJob:
    key: str
    expires: float
    done: threading.Event = field(default_factory=threading.Event)
    audio: bytes | None = None


class LiveVoice:
    def __init__(self, factory, now=time.monotonic):
        self.now = now
        self.lock = threading.Lock()
        self.speak = None
        self.job = None
        self.claimed = False
        self.loaded = threading.Event()

        def warm():
            try:
                self.speak = factory()
            except Exception as error:
                print(f"Golf neural voice unavailable ({type(error).__name__}); falling back to macOS speech when available.",
                      file=sys.stderr, flush=True)
            finally:
                self.loaded.set()

        threading.Thread(target=warm, daemon=True).start()

    def submit(self, validated_line):
        if len(validated_line)>600 or not self.loaded.is_set() or self.speak is None:
            return None
        with self.lock:
            if self.job is not None and not self.job.done.is_set():
                return None
            job = VoiceJob(secrets.token_hex(16), self.now() + VOICE_TTL)
            self.job, self.claimed = job, False

        def render():
            try:
                data = self.speak(validated_line)
                if isinstance(data, bytes) and MIN_BYTES <= len(data) <= MAX_BYTES and len(data) % 2 == 0:
                    job.audio = data
            except Exception as error:
                print(f"Golf neural voice skipped a line ({type(error).__name__}).",
                      file=sys.stderr, flush=True)
            finally:
                job.done.set()

        threading.Thread(target=render, daemon=True).start()
        return job.key

    def take(self, key):
        with self.lock:
            job = self.job
            if job is None or job.key != key or self.claimed or self.now() >= job.expires:
                return None
            self.claimed = True
        if not job.done.wait(AUDIO_WAIT) or self.now() >= job.expires:
            return None
        return job.audio


def load_voice(directory):
    import numpy as np
    import onnxruntime as ort
    from kokoro_onnx import Kokoro

    directory = Path(directory)
    ort.disable_telemetry_events()
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(str(directory / MODEL), opts, providers=["CPUExecutionProvider"])
    tts = Kokoro.from_session(session, str(directory / VOICES))
    style = .70 * tts.get_voice_style("am_michael") + .30 * tts.get_voice_style("am_adam")

    def synth(line):
        signal, sr = tts.create(line, voice=style, speed=.93, lang="en-us")
        if len(signal) <= 0 or len(signal) > 29.75 * sr or not np.isfinite(signal).all():
            return None
        active = np.flatnonzero(abs(signal) > .004)
        if not len(active):
            return None
        signal = signal[max(0, active[0] - int(.04 * sr)):active[-1] + int(.15 * sr) + 1]
        signal = np.concatenate([np.zeros(round(sr*.045)), signal, np.zeros(round(sr*.065))])
        peak = np.max(np.abs(signal))
        signal *= .78 / peak
        # Resample in memory: a three-tap low-pass ahead of the 24k -> 16k
        # interpolation. No FFmpeg process or single-use tmp files at runtime.
        if sr != RATE:
            signal = np.convolve(signal, [.25, .5, .25], mode="same")
            signal = np.interp(np.arange(int(len(signal) * RATE / sr)) * sr / RATE,
                               np.arange(len(signal)), signal)
        return (signal * 32767).astype("<i2").tobytes()

    return synth
