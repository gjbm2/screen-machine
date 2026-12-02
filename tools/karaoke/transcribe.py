"""What is actually sung, and when: Whisper on a song's separated lead vocal (docs/KARAOKE.md). Run by Flask's karaoke
worker in the karaoke venv (deployment host.karaoke_python), never inside Flask.

    python tools/karaoke/transcribe.py --vocal vocals.wav [--model turbo] [--language en] [--engine fast|whisper]

Prints (last line) {"words": [{"w", "t0", "t1"}], "language", "model", "engine", "seconds"}: every word Whisper hears,
in song seconds; "seconds" is the whole run. The worker matches the lyric candidates' words against these to choose
the lyrics that fit this recording and to time each line to when it is really sung (routes/karaoke/lyrics.py
best_fit).

Two engines, the same model (large-v3-turbo); measured on PC22's RTX 4060, 1 Dec (docs/KARAOKE.md "Hearing the vocal"):
  fast     faster-whisper (CTranslate2), the default: a song in 6-15 s, start-up included, and ~2 GB of GPU memory,
           where openai-whisper took 24-44 s and 3.6-5.6 GB with nothing else on the GPU (60-164 s in the day's
           real preparations, paced under live TVs).
           Its settings (FAST) are the measured ones: greedy with the temperature ladder (temperature 0 alone loops
           on a chorus; beam 5 was slower and wrote words nobody sang), no voice detector (Silero's drops singing:
           I Wanna Dance with Somebody went from 360 words heard to 108), and the language judged from the loudest
           30 s, not the first 30 s (an intro with no singing: Sex on Fire was heard as Chinese, by both engines).
           The random choices of the ladder are seeded, so a song is heard the same way each time.
  whisper  openai-whisper on torch, the engine until 1 Dec, unchanged. Chosen with --engine whisper or
           SM_KARAOKE_HEAR=whisper, and used by itself whenever the fast engine can't load or fails (stderr says why).
Models are cached in ~/.cache/screen-machine/karaoke-models/ (faster-whisper/ and whisper/).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time

MODELS = "~/.cache/screen-machine/karaoke-models"
RATE = 16000
#: The fast engine's settings, as measured (above). no_speech_threshold and no carried-over text are the old engine's.
FAST = {"beam_size": 1, "temperature": (0.0, 0.2, 0.4, 0.6, 0.8, 1.0), "vad_filter": False, "no_speech_threshold": 0.5,
        "condition_on_previous_text": False, "word_timestamps": True}
FAST_COMPUTE = ("float16", "int8_float16")     # the second (~1.1 GB, a little less well heard) when the first can't load
#: A GPU without fast float16 (the careful pass's lane on PC22's Quadro P4000, Pascal): CTranslate2 refuses float16 there.
FAST_COMPUTE_FP32 = ("float32", "int8_float32")
LANGUAGE_WINDOW_S = 30.0                       # the language is judged from the loudest stretch this long...
LANGUAGE_HOP_S = 5.0                           # ...looked for at these steps
SEED = 1


def word_rows(words) -> list[dict]:
    """[(text, start, end)] -> the tool's rows [{w, t0, t1}], blanks dropped."""
    return [{"w": str(w).strip(), "t0": round(float(t0), 3), "t1": round(float(t1), 3)}
            for w, t0, t1 in words if str(w).strip()]


def engine_order(flag: str | None, env: str | None) -> list[str]:
    """The engines to try, in order: the fast one then openai-whisper; openai-whisper alone when asked for."""
    want = (flag or env or "fast").strip().lower()
    return ["whisper"] if want in ("whisper", "openai", "openai-whisper", "torch") else ["fast", "whisper"]


def loudest_window(audio, rate: int = RATE, window_s: float = LANGUAGE_WINDOW_S, hop_s: float = LANGUAGE_HOP_S) -> int:
    """The sample where the loudest ``window_s`` of ``audio`` (a 1-D float array) starts: where the singing is."""
    import numpy as np
    win, hop = int(window_s * rate), max(1, int(hop_s * rate))
    if len(audio) <= win:
        return 0
    energy = np.concatenate(([0.0], np.cumsum(np.square(audio, dtype=np.float64))))
    starts = np.arange(0, len(audio) - win + 1, hop)
    return int(starts[int(np.argmax(energy[starts + win] - energy[starts]))])


def hear(vocal: str, model: str, language: str | None, order: list[str], engines: dict) -> tuple[list[dict], str | None, str]:
    """(words, language, engine) from the first engine in ``order`` that works; the last one's error is raised."""
    for i, name in enumerate(order):
        try:
            words, lang = engines[name](vocal, model, language)
            return words, lang, name
        except Exception as e:  # noqa: BLE001  (the next engine hears it)
            if i == len(order) - 1:
                raise
            print(f"transcribe: the {name} engine failed ({type(e).__name__}: {str(e)[:300]}); using {order[i + 1]}",
                  file=sys.stderr)
    raise RuntimeError("no engine")


class Samples:
    """The vocal as Whisper takes it (16 kHz mono floats), decoded by ffmpeg as openai-whisper does, in a thread
    while the model loads."""

    def __init__(self, path: str) -> None:
        self.out, self.err = b"", b""
        self.p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1",
                                   "-acodec", "pcm_s16le", "-ar", str(RATE), "-"],
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.t = threading.Thread(target=self._read, daemon=True)
        self.t.start()

    def _read(self) -> None:
        self.out, self.err = self.p.communicate()

    def get(self):
        import numpy as np
        self.t.join()
        if self.p.returncode != 0:
            raise RuntimeError(f"ffmpeg could not read the vocal: {self.err.decode(errors='replace').strip()[-200:]}")
        return np.frombuffer(self.out, np.int16).astype(np.float32) / 32768.0


def cuda_libraries() -> None:
    """CTranslate2 opens cuBLAS and cuDNN by name. The venv has them as torch's own wheels (nvidia-*-cu12), which are
    not on the loader's path, so they are opened here first. None found: CTranslate2 says so itself."""
    import ctypes
    import glob
    import site
    for sp in site.getsitepackages():
        for pat in ("nvidia/cublas/lib/libcublasLt.so.*", "nvidia/cublas/lib/libcublas.so.*",
                    "nvidia/cudnn/lib/libcudnn*.so.*"):
            for f in sorted(glob.glob(os.path.join(sp, pat))):
                try:
                    ctypes.CDLL(f, mode=ctypes.RTLD_GLOBAL)
                except OSError:
                    pass


def compute_types(supported) -> tuple[str, ...]:
    """The weights to try in order on this GPU: FAST_COMPUTE where it has fast float16, else FAST_COMPUTE_FP32."""
    have = set(supported or ())
    return tuple(c for c in FAST_COMPUTE if c in have) or tuple(c for c in FAST_COMPUTE_FP32 if c in have) or FAST_COMPUTE


def model_files(model_name: str) -> str:
    """The fast engine's model folder: the cached one without asking the network; downloaded the first time."""
    from faster_whisper import download_model
    root = os.path.expanduser(f"{MODELS}/faster-whisper")
    try:
        return download_model(model_name, local_files_only=True, cache_dir=root)
    except Exception:  # noqa: BLE001  (not here yet)
        return download_model(model_name, cache_dir=root)


def hear_fast(vocal: str, model_name: str, language: str | None) -> tuple[list[dict], str | None]:
    """faster-whisper. The worker's pacing (routes/karaoke/pace.py) has no torch forward to hook here: each of
    CTranslate2's GPU calls (a 30 s window encoded, its words written, their times found) is followed by
    gpu_pace.Pacer, which sleeps to the same share."""
    samples = Samples(vocal)
    import ctranslate2
    if ctranslate2.get_cuda_device_count() < 1:
        raise RuntimeError("CTranslate2 sees no CUDA device")
    cuda_libraries()
    from faster_whisper import WhisperModel
    import gpu_pace
    ctranslate2.set_random_seed(SEED)
    path = model_files(model_name)
    model = None
    computes = compute_types(ctranslate2.get_supported_compute_types("cuda", 0))
    for i, compute in enumerate(computes):
        try:
            model = WhisperModel(path, device="cuda", device_index=0, compute_type=compute)
            break
        except Exception as e:  # noqa: BLE001  (no room on the GPU: the smaller weights)
            if i == len(computes) - 1 or "memory" not in str(e).lower():
                raise
            print(f"transcribe: {compute} did not fit ({str(e)[:200]}); loading {computes[i + 1]}", file=sys.stderr)
    model.model = gpu_pace.Pacer().wrap(model.model, ("encode", "generate", "align", "detect_language"))
    audio = samples.get()
    if not len(audio):
        return [], language
    if language is None:
        at = loudest_window(audio)
        language = model.detect_language(audio=audio[at:at + int(LANGUAGE_WINDOW_S * RATE)])[0]
    segs, _info = model.transcribe(audio, language=language, **FAST)
    return word_rows((w.word, w.start, w.end) for s in segs for w in (s.words or [])), language


def hear_whisper(vocal: str, model_name: str, language: str | None) -> tuple[list[dict], str | None]:
    """openai-whisper (torch), as it ran until 1 Dec."""
    import torch
    import gpu_pace  # the worker slows it while something plays live (routes/karaoke/pace.py)
    gpu_pace.install()
    import whisper
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    model = whisper.load_model(model_name, device=dev, download_root=os.path.expanduser(f"{MODELS}/whisper"))
    res = model.transcribe(vocal, word_timestamps=True, language=language, condition_on_previous_text=False,
                           fp16=dev == "cuda", no_speech_threshold=0.5, verbose=None)
    return (word_rows((w.get("word", ""), w["start"], w["end"]) for seg in res.get("segments", [])
                      for w in seg.get("words", [])), res.get("language"))


def main() -> int:
    t0 = time.perf_counter()
    ap = argparse.ArgumentParser()
    ap.add_argument("--vocal", required=True)
    ap.add_argument("--model", default="turbo")
    ap.add_argument("--language", default=None)
    ap.add_argument("--engine", default=None, help="fast (faster-whisper, the default) or whisper (openai-whisper)")
    a = ap.parse_args()
    words, language, engine = hear(a.vocal, a.model, a.language, engine_order(a.engine, os.environ.get("SM_KARAOKE_HEAR")),
                                   {"fast": hear_fast, "whisper": hear_whisper})
    print(json.dumps({"words": words, "language": language, "model": a.model, "engine": engine,
                      "seconds": round(time.perf_counter() - t0, 1)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
