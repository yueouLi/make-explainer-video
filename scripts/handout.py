"""Generate a chapter-indexed companion sheet from the approved script."""

import skia as sk
import visuals as v


def guide(doc, out):
    stream = sk.FILEWStream(str(out / "guide.pdf"))
    pdf = sk.PDF.MakeDocument(stream)
    scenes = doc["scenes"]
    w = 1785
    for off in range(0, len(scenes), 5):
        c = pdf.beginPage(595, 842)
        c.scale(1 / 3, 1 / 3)
        v.C = c
        c.clear(v.white)
        v.waves(106, 94, 58, v.blue)
        v.tx(doc.get("brand", "讲解手册"), 192, 105, 34, v.ink, limit=900)
        v.tx(doc.get("note", ""), w - 100, 105, 32, v.gray, "r", "r", limit=580)
        v.ln(101, 167, w - 98, 167, v.ink, 3)
        v.tx(doc["title"], 98, 269, 68, v.ink, limit=w - 196)
        for j, s in enumerate(scenes[off : off + 5]):
            y = 388 + 391 * j
            if j % 2 == 0:
                v.rect(80, y - 21, w - 160, 371, v.cloud, 12)
            m, sec = divmod(int(s["at"]), 60)
            v.tx("%02d:%02d" % (m, sec), 118, y + 48, 40, v.blue, "m")
            v.tx(s["heading"], 321, y + 46, 46, v.ink, limit=1304)
            for k, b in enumerate(s["beats"]):
                v.dot(268, y + 135 + 59 * k, 7, v.blue)
                v.tx(b["line"], 320, y + 134 + k * 59, 35, v.ink, "r", limit=1320)
        v.ln(101, 2369, w - 98, 2369, v.gray, 2)
        v.tx("视频章节与旁白", 103, 2440, 34, v.gray, "r")
        v.tx(
            "%02d / %02d" % (1 + off // 5, (len(scenes) + 4) // 5),
            w - 100,
            2440,
            32,
            v.gray,
            "m",
            "r",
        )
        pdf.endPage()
    pdf.close()
    stream.flush()
