"""Render a timed explainer from a story JSON file. Keep all outputs in the project."""

import argparse
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

import score
import visuals
from speech import verify, voice


def require(test, reason):
    if not test:
        raise ValueError(reason)


def text(obj, k, limit, ctx):
    value = obj.get(k)
    require(
        isinstance(value, str)
        and value.strip()
        and len(value) <= limit
        and not any(ord(c) < 32 for c in value),
        f"{ctx}: {k} needs 1–{limit} characters on one line",
    )


def fields(obj, keys, ctx):
    unknown = set(obj) - set(keys.split())
    require(not unknown, f"{ctx}: unknown fields {unknown}")


def load(path):
    doc = json.loads(path.read_text(encoding="utf-8"))
    fields(doc, "title brand note accent voice speed scenes", "story")
    text(doc, "title", 48, "story")
    for key, limit in [("brand", 26), ("note", 16)]:
        if key in doc:
            text(doc, key, limit, "story")
    require(
        re.fullmatch(r"#?[0-9a-fA-F]{6}", doc.get("accent", "144be2")),
        "Expected a six-digit accent",
    )
    require(
        isinstance(doc.get("voice", 3), int) and 0.65 <= doc.get("speed", 1.07) <= 1.4,
        "Check voice and speed",
    )
    require(
        isinstance(doc.get("scenes"), list) and doc["scenes"], "Expected a non-empty scenes array"
    )
    for i, s in enumerate(doc["scenes"]):
        ctx = f"scene {i + 1}"
        kind = s.get("type")
        sizes = {
            "hero": (1, 4),
            "flow": (2, 4),
            "compare": (2, 2),
            "steps": (1, 4),
            "metric": (1, 3),
            "evidence": (1, 3),
        }
        require(kind in sizes, ctx + " has an unknown type")
        fields(
            s,
            "type heading beats chapter "
            + {
                "hero": "focus tag art",
                "flow": "takeaway",
                "compare": "takeaway",
                "metric": "value total unit decimals",
                "evidence": "document",
                "steps": "",
            }[kind],
            ctx,
        )
        text(s, "heading", 15 if kind == "hero" else 26, ctx)
        if "chapter" in s:
            text(s, "chapter", 40, ctx)
        beats = s.get("beats")
        lo, hi = sizes[kind]
        require(
            isinstance(beats, list) and lo <= len(beats) <= hi,
            f"{ctx}: {kind} needs {lo}–{hi} beats",
        )
        if kind == "hero":
            text(s, "focus", 15, ctx)
            if "tag" in s:
                text(s, "tag", 14, ctx)
            if s.get("art"):
                pattern = Path(s["art"])
                require(
                    not pattern.is_absolute()
                    and ".." not in pattern.parts
                    and "**" not in str(pattern),
                    ctx + ": art must be project-relative",
                )
                frames = sorted(
                    str(p)
                    for p in path.parent.glob(str(pattern))
                    if p.is_file() and p.suffix.lower() in [".png", ".webp", ".jpg", ".jpeg"]
                )
                require(frames, ctx + ": no rendered art matches " + str(pattern))
                s["frames"] = frames
        if kind == "metric":
            require(
                0 <= s["value"] <= s["total"]
                and 0 < s["total"] < 1e9
                and math.isfinite(s["value"]),
                ctx + ": part must be within the total",
            )
            require(
                s.get("decimals", 0) in (0, 1, 2)
                and round(s["value"], s.get("decimals", 0)) == s["value"],
                ctx + ": set decimals to show the full value",
            )
            if "unit" in s:
                text(s, "unit", 5, ctx)
        if kind == "evidence":
            text(s, "document", 18, ctx)
        if "takeaway" in s:
            text(s, "takeaway", 34, ctx)
        for j, b in enumerate(beats):
            loc = f"{ctx}, beat {j + 1}"
            fields(
                b,
                "line say audio seconds label detail"
                + (" via" if kind == "flow" else "")
                + (" source" if kind == "evidence" else ""),
                loc,
            )
            text(b, "line", 43, loc)
            if kind != "hero" or "label" in b:
                text(b, "label", 12 if kind == "flow" else 16, loc)
            if kind not in ["hero", "flow"] or "detail" in b:
                text(b, "detail", 14 if kind == "flow" else 22, loc)
            if "via" in b:
                text(b, "via", 10, loc)
            if "say" in b:
                text(b, "say", 85, loc)
            if "seconds" in b:
                require(1 <= b["seconds"] <= 40, loc + " invalid seconds")
            if "audio" in b:
                p = (path.parent / b["audio"]).resolve()
                require(
                    p.is_relative_to(path.parent.resolve()) and p.is_file(),
                    loc + " missing project audio",
                )
            if kind == "evidence":
                text(b, "source", 23, loc)
    return doc


def timecode(t):
    ms = round(t * 1000)
    return "%02d:%02d:%02d,%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


def meta(s):
    return re.sub(r"([\\;#=])", r"\\\1", s)


def schedule(doc, fps, out):
    total = 0
    subs = []
    chap = []
    i = 0
    for h, s in enumerate(doc["scenes"]):
        s["at"] = total / fps
        if h == 0 or s.get("chapter"):
            chap.append((s["at"], s.get("chapter", s["heading"])))
        t = 0.48
        for b in s["beats"]:
            i += 1
            b["start"] = t
            b["stop"] = t + b["duration"]
            subs.extend(
                [
                    str(i),
                    timecode(t + s["at"]) + " --> " + timecode(s["at"] + b["stop"] + 0.12),
                    b["line"],
                    "",
                ]
            )
            t = max(t + 1.24, b["stop"] + 0.34)
        s["count"] = math.ceil((t + (0.42 if h < len(doc["scenes"]) - 1 else 1.42)) * fps)
        s["length"] = s["count"] / fps
        total += s["count"]
    doc["length"] = total / fps
    chapters = [";FFMETADATA1", "title=" + meta(doc["title"])]
    for (at, name), (stop, _) in zip(chap, chap[1:] + [(total / fps, "")]):
        chapters.extend(
            [
                "[CHAPTER]",
                "TIMEBASE=1/1000",
                "START=" + str(round(at * 1000)),
                "END=" + str(round(stop * 1000)),
                "title=" + meta(name),
            ]
        )
    (out / "captions.srt").write_text("\n".join(subs), encoding="utf-8")
    (out / "chapters.txt").write_text("\n".join(chapters) + "\n", encoding="utf-8")
    (out / "timing.json").write_text(
        json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"{len(chap)} chapter(s), {i} lines, {total} frames, {doc['length']:.2f} seconds",
        flush=True,
    )
    return len(chap), total


def encode(doc, i, w, fps, out):
    import av

    s = doc["scenes"][i]
    # The frame clock, artwork and renderer source influence the cache key.
    h = hashlib.sha256()
    for obj in [
        w,
        fps,
        doc.get("brand"),
        doc["title"],
        doc.get("note"),
        doc.get("accent"),
        len(doc["scenes"]),
        doc["length"],
        doc["scenes"][i + 1]["type"] if i < len(doc["scenes"]) - 1 else None,
        i,
        s,
    ]:
        h.update(json.dumps(obj, sort_keys=True).encode())
    for f in [__file__, visuals.__file__, *s.get("frames", [])]:
        h.update(Path(f).read_bytes())
    path = out / ("clip-" + h.hexdigest()[:20] + ".mp4")
    if path.exists():
        return path
    tmp = path.with_suffix(".tmp.mp4")
    print("Rendering", i + 1, s["heading"], flush=True)
    with av.open(str(tmp), "w") as container:
        stream = container.add_stream("libx264", rate=fps)
        codec = getattr(stream, "cctx", stream.codec_context)
        codec.width = w
        codec.height = w * 9 // 16
        codec.pix_fmt = "yuv420p"
        codec.thread_count = 4
        codec.options = {
            "crf": "17",
            "preset": "superfast",
            "tune": "animation",
            "x264-params": f"threads=4:keyint={fps * 2}",
        }
        for k in range(s["count"]):
            arr = visuals.frame(doc, i, k / fps, w)
            frame = av.VideoFrame.from_numpy_buffer(arr, format="bgra").reformat(format="yuv420p")
            frame.pts = k
            for packet in stream.encode(frame):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)
    tmp.replace(path)
    return path


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("story", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--mode", choices=["board", "draft", "final"], default="board")
    p.add_argument("--models", type=Path, default=Path.home() / ".cache" / "explainer-models")
    p.add_argument("--no-voice", action="store_true")
    p.add_argument("--no-music", action="store_true")
    p.add_argument("--asr", action="store_true")
    p.add_argument("--handout", action="store_true")
    a = p.parse_args()
    require(
        not (a.asr and (a.no_voice or a.mode == "board")),
        "ASR requires narration in draft or final",
    )
    doc = load(a.story)
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    target = out / a.mode
    target.mkdir(exist_ok=True)
    w, fps = (960, 12) if a.mode == "draft" else (1920, 24)
    voice(doc, a.story.parent, out, a.models.resolve(), a.mode, a.no_voice)
    chapters, total = schedule(doc, fps, target)
    if a.asr:
        verify(doc, a.models.resolve(), target)
    visuals.contact(doc, target)
    if a.handout:
        from handout import guide

        guide(doc, target)
    if a.mode == "board":
        return
    score.mix(doc, target, not a.no_music, not a.no_voice)
    clips = [encode(doc, i, w, fps, target) for i in range(len(doc["scenes"]))]
    (target / "cuts.txt").write_text(
        "ffconcat version 1.0\n" + "".join("file " + f.name + "\n" for f in clips)
    )
    subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-y",
            "-f",
            "concat",
            "-i",
            "cuts.txt",
            "-i",
            "mix.wav",
            "-i",
            "chapters.txt",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-map_chapters",
            "2",
            "-map_metadata",
            "2",
            "-c:v",
            "copy",
            "-ar",
            "48000",
            "-c:a",
            "aac",
            "-b:a",
            "160k",
            "-movflags",
            "+faststart",
            "verify.mp4",
        ],
        cwd=target,
        check=True,
    )
    info = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_streams",
                "-show_chapters",
                "-of",
                "json",
                "verify.mp4",
            ],
            cwd=target,
        )
    )
    v, audio = info["streams"][:2]
    require(
        v["width"] == w
        and int(v["nb_frames"]) == total
        and v["codec_name"] == "h264"
        and audio["codec_name"] == "aac",
        "Video stream mismatch",
    )
    require(
        len(info["chapters"]) == chapters
        and max(abs(float(x["duration"]) - doc["length"]) for x in [v, audio]) < 0.08,
        "Chapter or duration mismatch",
    )
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-xerror",
            "-i",
            "verify.mp4",
            "-map",
            "0:v:0",
            "-map",
            "0:a:0",
            "-f",
            "null",
            "-",
        ],
        cwd=target,
        check=True,
    )
    (target / "verify.mp4").replace(target / "movie.mp4")
    print("Verified", target / "movie.mp4", flush=True)


if __name__ == "__main__":
    main()
