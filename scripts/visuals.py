"""Draw each frame in logical 1920 × 1080 coordinates."""

import functools
import math
from math import cos, pi, sin

import numpy as np
import skia as sk
from PIL import Image

cache = functools.lru_cache(None)
W, H = 1920, 1080

ink = 0xFF0C203C
navy = 0xFF091D3A
blue = 0xFF144BE2
sky = 0xFFA5D6FF
mint = 0xFF4FE2BD
sea = 0xFF007860
yellow = 0xFFFFC74B
orange = 0xFFFF642B
rust = 0xFFBE4216
red = 0xFFD73E19
gray = 0xFF52647C
paper = 0xFFF4F3EC
white = 0xFFFFFFFF
light = 0xFFD7E3F2
cloud = 0xFFEDF2FA


def clamp(t):
    return min(1, max(0, t))


def mix(a, b, x):
    return a + (b - a) * x


def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def q(t):
    return 1 - (1 - clamp(t)) ** 4


def e(start, d=0.65):
    return q((T - start) / d)


def ss(start, d=0.65):
    return ease((T - start) / d)


def cue(j, d=0.6):
    return e(beats[j]["start"] - 0.075, d)


def premul(c, a):
    return (round(255 * clamp(a)) << 24) | (c & 0xFFFFFF)


def brush(c, a=1, b=0):
    p = sk.Paint(AntiAlias=True, Color=premul(c, a))
    if b:
        p.setStyle(sk.Paint.kStroke_Style)
        p.setStrokeWidth(b)
        p.setStrokeCap(sk.Paint.kRound_Cap)
        p.setStrokeJoin(sk.Paint.kRound_Join)
    return p


def rect(x, y, w, h, c, r=0, a=1, b=0):
    if w <= 0 or h <= 0 or a <= 0:
        return
    R = sk.Rect.MakeXYWH(x, y, w, h)
    if r:
        C.drawRoundRect(R, r, r, brush(c, a, b))
    else:
        C.drawRect(R, brush(c, a, b))


def dot(x, y, r, c, a=1, b=0):
    if r > 0 and a > 0:
        C.drawCircle(x, y, r, brush(c, a, b))


def stroke(points, c=ink, b=4, a=1, p=1):
    if p <= 0 or a <= 0:
        return
    path = sk.Path()
    path.moveTo(*points[0])
    left = clamp(p) * sum(math.dist(i, j) for i, j in zip(points, points[1:]))
    for i, j in zip(points, points[1:]):
        f = clamp(left / max(0.0001, math.dist(i, j)))
        path.lineTo(mix(i[0], j[0], f), mix(i[1], j[1], f))
        left -= math.dist(i, j)
        if left <= 0:
            break
    C.drawPath(path, brush(c, a, b))


def ln(x, y, X, Y, c=ink, b=3, a=1, p=1):
    stroke([(x, y), (X, Y)], c, b, a, p)


def arrow(x, y, X, Y, col=ink, b=5, p=1):
    if p <= 0:
        return
    vx = X - x
    vy = Y - y
    m = math.hypot(vx, vy)
    u = vx / m
    v = vy / m
    x1 = x + vx * p
    y1 = y + vy * p
    ln(x, y, x1, y1, col, b)
    s = min(1, p * 4) * (b + 10)
    stroke(
        [
            (x1 - s * u - s * 0.7 * v, y1 - s * v + s * 0.7 * u),
            (x1, y1),
            (x1 - s * u + s * 0.7 * v, y1 - s * v - s * 0.7 * u),
        ],
        col,
        b,
    )


def tf(x, y, z=1, angle=0):
    C.save()
    C.translate(x, y)
    if angle:
        C.rotate(angle)
    C.scale(max(z, 0.0001), max(z, 0.0001))


def end():
    C.restore()


def fab(s):
    from pathlib import Path

    p = Path("/usr/share/fonts/truetype/artifacts/" + s + ".ttf")
    return (
        sk.Typeface.MakeFromFile(str(p))
        if p.is_file()
        else sk.Typeface.MakeFromFile(base + "SansCJK-Bold.ttc", 2)
    )


base = "/usr/share/fonts/opentype/noto/Noto"
faces = {
    "b": sk.Typeface.MakeFromFile(base + "SansCJK-Bold.ttc", 2),
    "r": sk.Typeface.MakeFromFile(base + "SansCJK-Regular.ttc", 2),
    "s": sk.Typeface.MakeFromFile(base + "SerifCJK-Bold.ttc", 2),
    "m": fab("dm-mono/DMMono_400Regular"),
    "g": fab("space-grotesk/SpaceGrotesk_700Bold"),
    "n": fab("barlow-condensed/BarlowCondensed_700Bold"),
}


@cache
def font(k, sz):
    f = sk.Font(faces[k], sz)
    f.setSubpixel(True)
    f.setLinearMetrics(True)
    f.setHinting(sk.FontHinting.kNone)
    f.setEdging(sk.Font.Edging.kAntiAlias)
    return f


@cache
def shape(s, k, sz):
    f = font(k, sz)
    return sk.TextBlob.MakeFromString(s, f), f.measureText(s)


def width(s, sz, k="b"):
    return shape(str(s), k, sz)[1]


def tx(s, x, y, sz, col=ink, k="b", align="l", a=1, limit=0):
    if a <= 0 or not s:
        return
    s = str(s)
    blob, w = shape(s, k, sz)
    if limit and w > limit:
        scaled = int(sz * limit / w)
        if scaled < 27:
            raise ValueError("Shorten this text for legibility: " + s)
        return tx(s, x, y, scaled, col, k, align, a)
    x -= w * (0.5 if align == "c" else 1 if align == "r" else 0)
    C.drawTextBlob(
        blob,
        x,
        y + sz * ({"b": 0.363, "r": 0.363, "s": 0.368, "m": 0.35, "g": 0.34, "n": 0.35}[k]),
        brush(col, a),
    )


def mid(s, x, y, sz, col=ink, k="b", a=1, limit=0):
    tx(s, x, y, sz, col, k, "c", a, limit)


def show(s, x, y, sz, col=ink, at=0, k="b", align="l", d=0.65, limit=0):
    t = e(at, d)
    tx(s, x, y + 48 * (1 - t), sz, col, k, align, t, limit)


def badge(s, x, y, sz=28, bg=blue, col=white, k="b", a=1, pad=21):
    w = width(s, sz, k) + pad * 2
    rect(x, y - sz * 0.88, w, sz * 1.76, bg, sz * 0.88, a)
    tx(s, x + pad, y, sz, col, k, a=a)
    return w


def tick(x, y, r, col, p=1, b=5):
    stroke([(x - r, y), (x - 0.28 * r, y + 0.61 * r), (x + r, y - 0.69 * r)], col, b, 1, p)


def check(x, y, r, c=sea, p=1, fg=white):
    dot(x, y, r * p, c)
    tick(x, y, r * 0.54, fg, clamp(p * 2 - 1), max(3, r * 0.16))


@functools.lru_cache(maxsize=24)
def getimg(name):
    data = sk.Data.MakeFromFileName(name)
    im = sk.Image.MakeFromEncoded(data)
    return im.makeRasterImage()


sam = sk.SamplingOptions(sk.FilterMode.kLinear)


def img(name, x, y, h, rot=0, a=1):
    if a <= 0.001 or h < 1:
        return
    im = getimg(name)
    h = min(h, 730 * im.height() / im.width())
    w = h * im.width() / im.height()
    tf(x, y, 1, rot)
    C.drawImageRect(im, sk.Rect.MakeXYWH(-w / 2, -h / 2, w, h), sam, brush(white, a))
    end()


@cache
def shadowimg():
    surf = sk.Surface(520, 160)
    c = surf.getCanvas()
    p = sk.Paint(Color=ink)
    p.setMaskFilter(sk.MaskFilter.MakeBlur(sk.BlurStyle.kNormal_BlurStyle, 19))
    c.drawOval(sk.Rect.MakeXYWH(66, 56, 388, 48), p)
    return surf.makeImageSnapshot()


def shadow(x, y, w, a=0.22, h=102):
    C.drawImageRect(shadowimg(), sk.Rect.MakeXYWH(x - w / 2, y - h / 2, w, h), sam, brush(ink, a))


def circles(x, y, r, c, a=0.25):
    for j in [1, 1.15, 1.3]:
        dot(x, y, r * j, c, a / (2.4 if j > 1 else 1), 2)
    for j in range(32):
        an = j * pi / 16 + 0.05 * T
        xx = cos(an)
        yy = sin(an)
        l = 14 if j % 4 else 26
        ln(x + r * xx, y + r * yy, x + (r + l) * xx, y + (r + l) * yy, c, 2, a * 1.8)


def waves(x, y, s, c):
    for j in range(3):
        stroke(
            [
                (x + i * s / 24, y + s * (j * 0.17 + 0.074 * sin(2 * pi * i / 24)))
                for i in range(25)
            ],
            c,
            s * 0.068,
        )


if not all(faces.values()):
    raise RuntimeError("Install the Noto CJK fonts or adjust the typefaces in visuals.py")


def block(x, y):
    # Rotating perspective projection of an exploded stack. Sort faces by depth.
    a = 0.43 + 0.42 * U

    def point(X, Y, Z):
        u = X * cos(a) - Z * sin(a)
        v = X * sin(a) + Z * cos(a)
        d = v * 0.88 + Y * 0.475
        k = 1640 / (1640 - d)
        return (x + u * k, y + (Y * 0.88 - v * 0.475) * k, d)

    polys = []
    for j, color in enumerate([blue, sky, yellow]):
        yy = (1 - j) * (116 + 20 * sin(T * 1.35)) + 12 * sin(T * 0.9)
        p = [
            point(X, yy + Y, Z)
            for Y in (-30, 30)
            for X, Z in [(-180, -180), (180, -180), (180, 180), (-180, 180)]
        ]
        for ids, shade in [([0, 1, 2, 3], 0), ([2, 3, 7, 6], 0.14), ([1, 2, 6, 5], 0.34)]:
            polys.append((sum(p[k][2] for k in ids), [p[k] for k in ids], color, shade))
    for _, pts, color, shade in sorted(polys):
        path = sk.Path()
        path.moveTo(*pts[0][:2])
        for pt in pts[1:]:
            path.lineTo(*pt[:2])
        path.close()
        C.drawPath(path, brush(color))
        C.drawPath(path, brush(ink, shade))
        C.drawPath(path, brush(white, 0.65, 2))


def hero(s):
    rect(1012, 0, 914, 1080, 0xFFDBE5F6)
    circles(1450, 508, 321 + 17 * sin(T * 0.64), blue, 0.23)
    shadow(1440, 867, 586, 0.19)
    lst = s.get("frames", [])
    if lst:
        im = lst[round((len(lst) - 1) * clamp(U * 1.25))]
        img(im, 1447, 494 + 8 * sin(T * 1.6), 765)
    else:
        block(1440, 498)
    if s.get("tag"):
        badge(s["tag"], 105, 211, 37, blue, white)
    tx(s["heading"], 98, 377, 109, ink, limit=850)
    tx(s["focus"], 98, 545, 103, blue, limit=850)
    ln(108, 704, 905, 704, ink, 3, 0.32)
    j = max([0] + [j for j, b in enumerate(beats) if T > b["start"] - 0.03])
    b = beats[j]
    if b.get("label"):
        show(b["label"], 110, 793, 47, ink, b["start"] - 0.05, limit=850)
    if b.get("detail"):
        show(b["detail"], 110, 871, 34, gray, b["start"] + 0.02, "r", limit=852)


def flow(s):
    m = len(beats)
    span = 1360 / (m - 1)
    for j, b in enumerate(beats):
        x = 280 + j * span
        y = 471
        u = cue(j)
        if j:
            a = e(b["start"] - 0.36, 0.52)
            x0 = x - span + 120
            arrow(x0, y, x - 121, y, sky, 5, a)
            p = clamp((T - b["start"] + 0.3) / 0.64)
            dot(mix(x0, x - 125, p), y, 12, yellow, sin(p * pi))
            mid(b.get("via", ""), x - span * 0.5, y - 71, 36, sky, "r", a, span - 108)
        dot(x, y, 93, white, 0.24, 2)
        dot(x, y, 96 * u, yellow if j == m - 1 else blue)
        mid("%02d" % (j + 1), x, y, 67, ink if j == m - 1 else white, "g", u)
        show(
            b["label"],
            x,
            y + 185,
            54,
            white,
            b["start"] - 0.08,
            "b",
            "c",
            limit=min(span - 30, 462),
        )
        mid(b.get("detail", ""), x, y + 271, 37, sky, "r", u, min(span - 25, 484))
    mid(s.get("takeaway", ""), 960, 875, 41, yellow, "b", cue(m - 1), 1640)


def steps(s):
    count = len(beats)
    for j, b in enumerate(beats):
        x = 147
        y = 329 + (j + 0.50) * (542 / count)
        u = cue(j)
        p = u * (1 - (cue(j + 1) if j + 1 < count else 0))
        rect(101, y - 57, 1710, 115, blue, 12, 0.075 * p)
        dot(x + 22, y, 32, blue, u)
        mid("%02d" % (j + 1), x + 22, y, 29, white, "m", u)
        tx(b["label"], 257, y + 22 * (1 - u), 52, ink, a=u, limit=501)
        tx(b["detail"], 804, y, 43, gray, "r", a=u, limit=852)
        check(1726, y, 29, sea, e(b["start"] + 0.33))
        ln(108, y + 62, 1802, y + 62, gray, 2, 0.22, u)


def compare(s):
    for j, b in enumerate(beats):
        x = 510 + j * 900
        u = cue(j, 0.84)
        if not u:
            continue
        t = 31 * (1 - u)
        tf(x, 574 + t, 0.95 + 0.05 * u, (-1 + 2 * j) * (5 - 3 * u))
        rect(-363, -232, 776, 515, ink, 9, 0.10 * u)
        rect(-374, -249, 776, 515, white, 9, u)
        rect(-374, -249, 776, 15, blue if j == 0 else sea, 4, u)
        tx("%02d" % (j + 1), -303, -151, 37, gray, "m", a=u)
        tx(b["label"], -304, -41, 65, ink, a=u, limit=645)
        ln(-303, 47, 325, 47, gray, 3, 0.25 * u)
        tx(b["detail"], -303, 135, 44, blue if j == 0 else sea, "b", a=u, limit=640)
        end()
    mid(s.get("takeaway", ""), 960, 896, 41, ink, "b", cue(1), 1650)


def metric(s):
    v = s["value"]
    total = s["total"]
    p = ss(0.34, min(D * 0.42, 2.1))
    f = p * v / total
    tf(492, 588)
    dot(0, 0, 233, light, 1, 43)
    C.drawArc(sk.Rect.MakeXYWH(-233, -233, 466, 466), -90, 360 * f, False, brush(blue, 1, 43))
    mid(f"{v * p:.{s.get('decimals', 0)}f}", 0, -40, 124, ink, "g", 1, 354)
    mid("/ " + str(total) + " " + s.get("unit", ""), 0, 77, 50, gray, "b", 1, 355)
    end()
    for j, b in enumerate(beats):
        u = cue(j)
        y = 330 + (j + 0.5) * 508 / len(beats)
        tx(b["label"], 897, y - 36, 53, ink, a=u, limit=885)
        tx(b["detail"], 899, y + 41, 40, blue, "r", a=u, limit=887)
        ln(898, y + 84, 1777, y + 84, gray, 2, 0.22, u)


def evidence(s):
    j = max([0] + [k for k, b in enumerate(beats) if T >= b["start"] - 0.08])
    b = beats[j]
    u = cue(j)
    rect(102, 325, 769, 525, white, 14)
    tx(s["document"], 155, 416, 46, gray, limit=664)
    ln(155, 477, 816, 477, ink, 3, 0.23)
    for k, beat in enumerate(beats):
        up = cue(k)
        y = 550 + k * 113
        rect(142, y - 42, 657, 93, yellow, 7, up * 0.75 if k == j else 0)
        tx(beat["label"], 161, y, 46, ink, a=up, limit=626)
    stroke([(871, 550 + 113 * j), (959, 550 + 113 * j), (1028, 584)], blue, 5, u, u)
    rect(1026, 325, 780, 525, blue, 16, u)
    tx("依据", 1090, 423, 42, white, "b", a=u)
    tx(b["detail"], 1090, 552, 48, white, a=u, limit=649)
    ln(1090, 667, 1732, 667, white, 3, 0.38 * u)
    tx(b["source"], 1090, 756, 34, white, "r", a=u, limit=648)


def draw(canvas, doc, index, t):
    global C, T, U, D, beats, blue
    C = canvas
    T = t
    s = doc["scenes"][index]
    D = s["length"]
    U = clamp(t / D)
    beats = s["beats"]
    blue = int("ff" + doc.get("accent", "144be2").lstrip("#"), 16)
    dark = s["type"] == "flow"
    col = white if dark else ink
    C.clear(navy if dark else (cloud if s["type"] in ["evidence", "compare"] else paper))
    if s["type"] != "hero":
        show(s["heading"], 106, 205, 81, col, -0.65 if index == 0 else 0, limit=1692)
    {
        "hero": hero,
        "flow": flow,
        "steps": steps,
        "compare": compare,
        "metric": metric,
        "evidence": evidence,
    }[s["type"]](s)
    waves(106, 60, 54, col)
    tx(
        doc.get("brand", doc["title"] if len(doc["title"]) <= 26 else "讲解视频"),
        183,
        70,
        30,
        col,
        limit=798,
    )
    tx(doc.get("note", ""), 1520, 70, 28, col, "r", "r", limit=480)
    tx("%02d   /   %02d" % (index + 1, len(doc["scenes"])), 1814, 70, 30, col, "m", "r")
    for b in beats:
        a = min(clamp((T - b["start"] + 0.06) / 0.13), clamp((b["stop"] + 0.15 - T) / 0.13))
        if a > 0:
            txt = b["line"]
            sz = min(46, math.floor(46 * 1625 / max(1, width(txt, 46, "r"))))
            w = width(txt, sz, "r") + 80
            rect(960 - w / 2, 946, w, 90, 0xFF071529, 15, a * 0.94)
            mid(txt, 960, 990, sz, white, "r", a)
    if index < len(doc["scenes"]) - 1 and T > D - 0.36:
        x = 2220 * (1 - ease((T - D + 0.36) / 0.36))
        rect(x - 300, 0, 148, 1080, yellow)
        rect(x - 152, 0, 152, 1080, blue)
        nxt = doc["scenes"][index + 1]["type"]
        rect(
            x,
            0,
            1920,
            1080,
            navy if nxt == "flow" else cloud if nxt in ("evidence", "compare") else paper,
        )
    rect(0, 1073, 1920 * (s["at"] + T) / doc["length"], 7, yellow if dark else blue)
    assert C.getSaveCount() == 1


def frame(doc, index, t, w):
    buf = np.empty((w * 9 // 16, w, 4), np.uint8)
    surface = sk.Surface(buf, colorType=sk.kBGRA_8888_ColorType)
    cv = surface.getCanvas()
    cv.scale(w / 1920, w / 1920)
    draw(cv, doc, index, t)
    return buf


def contact(doc, out):
    # Sample the first frame and a readable moment from every narration cue.
    shots = [(0, 0.0)] + [
        (i, b["start"] + 0.78 * b["duration"])
        for i, s in enumerate(doc["scenes"])
        for b in s["beats"]
    ]
    for off in range(0, len(shots), 10):
        group = shots[off : off + 10]
        sheet = Image.new("RGB", (1280, 360 * ((len(group) + 1) // 2)), (210, 220, 234))
        for j, (i, t) in enumerate(group):
            arr = frame(doc, i, t, 640)
            sheet.paste(Image.fromarray(arr[:, :, 2::-1]), (640 * (j % 2), 360 * (j // 2)))
        sheet.save(out / ("board-%02d.jpg" % (off // 10 + 1)), quality=93)
