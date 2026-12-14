"""Human recordings or offline neural narration. Preserve display text separately."""

import hashlib
import json
import os
import re
import subprocess
import tempfile

import numpy as np
from get_models import KOKORO, PARA
from scipy.io import wavfile
from scipy.signal import resample_poly

SR = 24000


def save(path, x):
    wavfile.write(path, SR, (np.clip(x, -1, 1) * 32767).round().astype("<i2"))


def read(path):
    rate, data = wavfile.read(path)
    if rate != SR or data.ndim != 1 or data.dtype != np.int16:
        raise ValueError(f"Bad cache {path}")
    return data.astype("f") / 32768


def model(folder):
    import sherpa_onnx as sh

    d = folder / KOKORO
    if not (d / "model.onnx").exists():
        raise FileNotFoundError(f"Use get_models.py {folder} voice, or supply recordings.")
    cfg = sh.OfflineTtsKokoroModelConfig(
        model=str(d / "model.onnx"),
        voices=str(d / "voices.bin"),
        tokens=str(d / "tokens.txt"),
        data_dir=str(d / "espeak-ng-data"),
        lexicon=str(d / "lexicon-zh.txt") + "," + str(d / "lexicon-us-en.txt"),
    )
    return sh.OfflineTts(
        sh.OfflineTtsConfig(
            model=sh.OfflineTtsModelConfig(kokoro=cfg, num_threads=2), max_num_sentences=1
        )
    )


def voice(doc, base, out, folder, mode, mute):
    cache = out / "voices"
    cache.mkdir(exist_ok=True)
    tts = None
    for i, s in enumerate(doc["scenes"]):
        for j, b in enumerate(s["beats"]):
            say = b.get("say", b["line"])
            if mode == "board" or mute:
                b["duration"] = float(b.get("seconds", max(1.7, len(b["line"]) / 4.55)))
                continue
            sid = doc.get("voice", 3)
            speed = doc.get("speed", 1.07)
            file = base / b["audio"] if b.get("audio") else None
            h = hashlib.sha256()
            if file:
                h.update(file.read_bytes())
            else:
                h.update(json.dumps([KOKORO, say, sid, speed], ensure_ascii=False).encode())
            path = cache / (h.hexdigest()[:24] + ".wav")
            if not path.exists():
                if file:
                    cmd = [
                        "ffmpeg",
                        "-nostdin",
                        "-v",
                        "error",
                        "-i",
                        str(file),
                        "-ar",
                        str(SR),
                        "-ac",
                        "1",
                        "-f",
                        "f32le",
                        "-",
                    ]
                    x = np.frombuffer(subprocess.check_output(cmd), dtype="<f4")
                else:
                    tts = tts or model(folder)
                    if not 0 <= sid < tts.num_speakers:
                        raise ValueError("voice index out of range")
                    r = tts.generate(say, sid=sid, speed=speed)
                    x = np.asarray(r.samples, dtype="f")
                    if r.sample_rate != SR:
                        x = resample_poly(x, SR, r.sample_rate)
                    good = np.flatnonzero(abs(x) > 0.006)
                    if len(good):
                        x = x[max(0, good[0] - 1200) : good[-1] + 3360]
                if len(x) < 0.18 * SR or not np.isfinite(x).all() or np.max(abs(x)) < 0.002:
                    raise ValueError(f"No speech at {i + 1}.{j + 1}")
                with tempfile.NamedTemporaryFile(dir=cache, delete=False) as tmp:
                    save(tmp.name, x)
                os.replace(tmp.name, path)
            b["wav"] = str(path)
            b["duration"] = len(read(path)) / SR
            print("Voice %s.%s %.2fs" % (i + 1, j + 1, b["duration"]), flush=True)


def verify(doc, folder, out):
    from difflib import SequenceMatcher

    import sherpa_onnx as sh
    from pypinyin import lazy_pinyin

    d = folder / PARA
    if not (d / "model.int8.onnx").exists():
        raise FileNotFoundError(f"Use get_models.py {folder} asr")
    rec = sh.OfflineRecognizer.from_paraformer(
        paraformer=str(d / "model.int8.onnx"), tokens=str(d / "tokens.txt"), num_threads=2
    )

    def normalize(t):
        return lazy_pinyin(re.sub(r"[^\u4e00-\u9fa5a-z0-9]", "", t.lower()))

    rows = []
    for i, s in enumerate(doc["scenes"]):
        for j, b in enumerate(s["beats"]):
            x = resample_poly(read(b["wav"]), 2, 3).astype("f")
            st = rec.create_stream()
            st.accept_waveform(16000, np.pad(x, (2400, 4600)))
            rec.decode_stream(st)
            text = st.result.text
            expected = b.get("say", b["line"])
            ratio = SequenceMatcher(None, normalize(expected), normalize(text)).ratio()
            rows.append(
                dict(
                    scene=i + 1,
                    cue=j + 1,
                    expected=expected,
                    heard=text,
                    score=round(ratio, 3),
                    review=ratio < 0.94,
                )
            )
    (out / "asr.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2))
    print("ASR review flags:", sum(r["review"] for r in rows), "of", len(rows))
