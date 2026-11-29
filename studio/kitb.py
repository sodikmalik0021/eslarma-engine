"""bashar.uz-level drawings for the shared kit (2026-11-29): watercolour-dab trees, poplar rows, a real Uzbek mosque
(teal dome with ribs, drum, porch on columns, arched windows, steps, flower pots, banded minaret) and an Uzbek house with an
ayvon (porch on wooden posts). Plain SVG that rsvg renders; soft colours, thin warm ink."""
import math, random

INK = "#4a4038"
LEAF = ["#a9b98a", "#93a874", "#b9c79a", "#7f9763", "#c5cfa3"]
TEAL, TEAL2 = "#6f9f96", "#5a8a81"
CREAM, CREAM2, SHADE = "#efe4d0", "#e3d5bd", "#d2c2a8"


def _r(x, y, w, h, fill, sw=2.0, rx=0, op=1):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{INK}" stroke-width="{sw}" opacity="{op}"/>'


def tree_wc(x, y, s=1.0, seed=0, n=34):
    """deciduous tree: thin trunk with branches, crown of soft overlapping colour dabs (no outlines), darker spots"""
    r = random.Random(seed * 7 + 3)
    g = f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{70*s:.1f}" ry="{10*s:.1f}" fill="#3a2f26" opacity="0.12"/>'
    g += f'<path d="M{x-6*s:.1f},{y:.1f} Q{x-2*s:.1f},{y-90*s:.1f} {x-4*s:.1f},{y-170*s:.1f} L{x+4*s:.1f},{y-170*s:.1f} Q{x+3*s:.1f},{y-90*s:.1f} {x+7*s:.1f},{y:.1f}z" fill="#8a7158" stroke="{INK}" stroke-width="1.4"/>'
    for k in range(4):
        a = r.uniform(-1.0, 1.0)
        g += f'<path d="M{x:.1f},{y-(110+k*18)*s:.1f} q{a*30*s:.1f},{-30*s:.1f} {a*70*s:.1f},{-60*s:.1f}" stroke="#8a7158" stroke-width="{3*s:.1f}" fill="none"/>'
    cy, rx, ry = y - 215 * s, 120 * s, 105 * s
    dabs = []
    for k in range(int(n * 2.2)):
        a = r.uniform(0, 2 * math.pi); d = r.uniform(0, 1) ** 0.55
        bx, by = x + math.cos(a) * rx * d, cy + math.sin(a) * ry * d
        dabs.append((by, bx, r.uniform(14, 30) * s, r.choice(LEAF), r.uniform(0.45, 0.8)))
    for by, bx, rr, c, op in sorted(dabs):
        g += f'<ellipse cx="{bx:.1f}" cy="{by:.1f}" rx="{rr:.1f}" ry="{rr*0.85:.1f}" fill="{c}" opacity="{op:.2f}"/>'
    for k in range(18):  # darker spots, like bashar's leaf texture
        a = r.uniform(0, 2 * math.pi); d = r.uniform(0.2, 1)
        g += f'<ellipse cx="{x+math.cos(a)*rx*0.9*d:.1f}" cy="{cy+math.sin(a)*ry*0.9*d:.1f}" rx="{r.uniform(5,10)*s:.1f}" ry="{r.uniform(4,8)*s:.1f}" fill="#5f7a4e" opacity="0.45"/>'
    return g


def poplar(x, y, h=420, s=1.0, seed=0, op=0.85):
    """slender poplar / cypress of soft dabs"""
    r = random.Random(seed * 13 + 1)
    g = f'<path d="M{x-2*s:.1f},{y:.1f} L{x-2*s:.1f},{y-h*0.2*s:.1f} M{x+2*s:.1f},{y:.1f} L{x+2*s:.1f},{y-h*0.2*s:.1f}" stroke="#8a7158" stroke-width="{2*s:.1f}"/>'
    for k in range(26):
        t = r.uniform(0.12, 1.0)
        w = 30 * s * math.sin(math.pi * min(1, t * 1.05)) + 6 * s
        g += f'<ellipse cx="{x + r.uniform(-w, w) * 0.6:.1f}" cy="{y - t * h * s:.1f}" rx="{r.uniform(10, 18)*s:.1f}" ry="{r.uniform(16, 30)*s:.1f}" fill="{r.choice(LEAF[:4])}" opacity="{op*r.uniform(0.55,0.9):.2f}"/>'
    return g


def poplar_row(y, x0=-40, x1=1290, step=70, s=0.9, seed=4):
    r = random.Random(seed)
    g, x = "", x0
    while x < x1:
        g += poplar(x, y + r.uniform(-8, 8), r.uniform(330, 470), s, seed=int(x)); x += step * r.uniform(0.7, 1.3)
    return g


def mosque(x, y, s=1.0, minaret=True):
    """Uzbek mosque as bashar.uz draws it: porch on slim columns, teal band, arched door and windows, ribbed teal dome on a
    drum, steps with flower pots, banded minaret. (x,y) = middle of the ground line."""
    S = lambda v: v * s
    g = ""
    W, H = S(560), S(230)
    # main hall
    g += _r(x - W / 2, y - H - S(40), W, H, CREAM)
    for k in (-1, 1):  # arched windows
        for j in range(2):
            wx = x + k * S(150 + j * 85)
            g += f'<path d="M{wx-S(24):.1f},{y-S(70):.1f} l0,{-S(80):.1f} a{S(24):.1f},{S(24):.1f} 0 0 1 {S(48):.1f},0 l0,{S(80):.1f}z" fill="#f2d48c" stroke="{INK}" stroke-width="1.6"/>'
    # porch roof slab with teal band, columns
    g += _r(x - W / 2 - S(30), y - H - S(70), W + S(60), S(34), CREAM2)
    g += _r(x - W / 2 - S(30), y - H - S(52), W + S(60), S(10), TEAL, sw=1.2)
    for k in range(7):
        cx = x - W / 2 - S(10) + k * (W + S(20)) / 6
        g += _r(cx - S(7), y - H - S(36), S(14), H - S(4), "#ece2cf", sw=1.4)
    # door
    g += f'<path d="M{x-S(40):.1f},{y-S(40):.1f} l0,{-S(110):.1f} a{S(40):.1f},{S(40):.1f} 0 0 1 {S(80):.1f},0 l0,{S(110):.1f}z" fill="#e8c98a" stroke="{INK}" stroke-width="2"/>'
    g += f'<path d="M{x:.1f},{y-S(190):.1f} L{x:.1f},{y-S(40):.1f}" stroke="{INK}" stroke-width="1.4"/>'
    # steps and flower pots
    for k in range(3):
        g += _r(x - S(120) + k * S(14), y - S(40) + k * S(13), S(240) - k * S(28), S(13), SHADE, sw=1.2)
    for k in (-1, 1):
        px = x + k * S(150)
        g += f'<path d="M{px-S(14):.1f},{y-S(30):.1f} l{S(28):.1f},0 l{-S(5):.1f},{S(26):.1f} l{-S(18):.1f},0z" fill="#b97c5e" stroke="{INK}" stroke-width="1.2"/>'
        for j in range(5):
            g += f'<circle cx="{px+S((j-2)*6):.1f}" cy="{y-S(36+(j%2)*6):.1f}" r="{S(7):.1f}" fill="{["#e7b9c3","#f4efe4","#a9b98a"][j%3]}"/>'
    # drum and ribbed dome
    dy = y - H - S(70)
    g += _r(x - S(120), dy - S(50), S(240), S(50), CREAM2)
    g += f'<path d="M{x-S(130):.1f},{dy-S(50):.1f} Q{x-S(130):.1f},{dy-S(210):.1f} {x:.1f},{dy-S(220):.1f} Q{x+S(130):.1f},{dy-S(210):.1f} {x+S(130):.1f},{dy-S(50):.1f}z" fill="{TEAL}" stroke="{INK}" stroke-width="2"/>'
    for k in (-0.62, -0.25, 0.25, 0.62):
        g += f'<path d="M{x+k*S(130):.1f},{dy-S(50):.1f} Q{x+k*S(110):.1f},{dy-S(180):.1f} {x:.1f},{dy-S(220):.1f}" stroke="{TEAL2}" stroke-width="2" fill="none"/>'
    g += f'<line x1="{x:.1f}" y1="{dy-S(220):.1f}" x2="{x:.1f}" y2="{dy-S(262):.1f}" stroke="{INK}" stroke-width="2.4"/><circle cx="{x:.1f}" cy="{dy-S(268):.1f}" r="{S(8):.1f}" fill="#e2b84f" stroke="{INK}" stroke-width="1.6"/>'
    if minaret:
        mx = x + W / 2 + S(110)
        g += f'<path d="M{mx-S(34):.1f},{y:.1f} L{mx-S(26):.1f},{y-S(560):.1f} L{mx+S(26):.1f},{y-S(560):.1f} L{mx+S(34):.1f},{y:.1f}z" fill="#e9d2b4" stroke="{INK}" stroke-width="2"/>'
        for by in (S(160), S(330)):
            g += _r(mx - S(31), y - by - S(22), S(62), S(22), TEAL, sw=1.4)
        for by in range(40, 540, 28):
            g += f'<line x1="{mx-S(30):.1f}" y1="{y-S(by):.1f}" x2="{mx+S(30):.1f}" y2="{y-S(by):.1f}" stroke="#cbb394" stroke-width="1"/>'
        g += _r(mx - S(40), y - S(585), S(80), S(26), CREAM2)
        g += _r(mx - S(24), y - S(650), S(48), S(66), "#ece2cf")
        g += f'<path d="M{mx-S(30):.1f},{y-S(650):.1f} L{mx:.1f},{y-S(720):.1f} L{mx+S(30):.1f},{y-S(650):.1f}z" fill="{TEAL}" stroke="{INK}" stroke-width="2"/>'
    return g


def house_uz(x, y, s=1.0):
    """Uzbek house: flat roof with a wooden beam edge, ayvon (porch) on wooden posts, teal door, framed windows with shutters"""
    S = lambda v: v * s
    W, H = S(640), S(330)
    g = _r(x - W / 2, y - H, W, H, CREAM)
    g += _r(x - W / 2 - S(26), y - H - S(26), W + S(52), S(26), "#9b7a58")  # roof beam edge
    g += _r(x - W / 2 - S(10), y - H - S(36), W + S(20), S(12), "#b9987a", sw=1.2)
    g += _r(x - W / 2 + S(30), y - S(8), W - S(60), S(8), SHADE, sw=1.2)  # porch floor
    for k in range(5):  # ayvon posts
        px = x - W / 2 + S(40) + k * (W - S(80)) / 4
        g += _r(px - S(6), y - H, S(12), H - S(8), "#a98663", sw=1.3)
    g += f'<path d="M{x-W/2:.1f},{y-H+S(4):.1f} L{x+W/2:.1f},{y-H+S(4):.1f}" stroke="#a98663" stroke-width="{S(8):.1f}"/>'
    g += _r(x - S(55), y - S(225), S(110), S(217), TEAL)  # door
    g += f'<line x1="{x:.1f}" y1="{y-S(225):.1f}" x2="{x:.1f}" y2="{y-S(8):.1f}" stroke="{INK}" stroke-width="1.4"/>'
    for k in (-1, 1):
        wx = x + k * S(190)
        g += _r(wx - S(55), y - S(250), S(110), S(120), "#f2d48c")
        g += f'<path d="M{wx:.1f},{y-S(250):.1f} L{wx:.1f},{y-S(130):.1f} M{wx-S(55):.1f},{y-S(190):.1f} L{wx+S(55):.1f},{y-S(190):.1f}" stroke="#9b7a58" stroke-width="2.4"/>'
        g += _r(wx - S(80), y - S(255), S(24), S(130), "#efe8da", sw=1.4) + _r(wx + S(56), y - S(255), S(24), S(130), "#efe8da", sw=1.4)
    return g


def village_far(y, seed=2):
    """far background: a row of poplars and flat-roofed houses (instead of plain boxes)"""
    r = random.Random(seed)
    g = poplar_row(y - 10, seed=seed)
    x = -60
    while x < 1300:
        w = r.uniform(90, 160); h = r.uniform(45, 70)
        g += _r(x, y - h, w, h, r.choice([CREAM, CREAM2, "#e6d9c4"]), sw=1.3)
        g += _r(x - 4, y - h - 6, w + 8, 6, "#a98663", sw=0.8)
        if r.random() < 0.5:
            g += _r(x + w * 0.4, y - h * 0.65, w * 0.16, h * 0.32, "#f2d48c", sw=0.8)
        x += w + r.uniform(20, 120)
    return g


def room(col="#efe3cf", floor=1650, night=False, win=True, W=1242, H=2208):
    """bashar.uz room: warm wall with soft stains, wooden ceiling beams in perspective, a window with shutters and a blossoming
    tree outside, wooden floor line, a red rug in perspective"""
    wall = "#8f8072" if night else col
    g = f'<rect width="{W}" height="{H}" fill="{wall}"/>'
    r = random.Random(7)
    for _ in range(9):  # watercolour stains on the wall
        g += f'<ellipse cx="{r.uniform(0,W):.0f}" cy="{r.uniform(300,floor-80):.0f}" rx="{r.uniform(60,160):.0f}" ry="{r.uniform(40,110):.0f}" fill="#b59a7c" opacity="0.07"/>'
    g += f'<rect width="{W}" height="330" fill="{"#6a6068" if night else "#e2d3bb"}"/>'
    for x0, x1 in ((-60, 90), (200, 270), (470, 490), (760, 720), (1060, 970), (1300, 1150)):
        g += f'<path d="M{x0},0 L{x1},330 L{x1+70},330 L{x0+90},0z" fill="{"#7d6a5c" if night else "#cdb895"}" stroke="{INK}" stroke-width="3"/>'
    g += f'<line x1="0" y1="330" x2="{W}" y2="330" stroke="{INK}" stroke-width="3"/>'
    if win:
        wx, wy, ww, wh = 760, 620, 280, 380
        sky = "#3f4a66" if night else "#ead7dc"
        g += f'<rect x="{wx}" y="{wy}" width="{ww}" height="{wh}" fill="{sky}" stroke="{INK}" stroke-width="3"/>'
        if not night:
            for _ in range(14):
                g += f'<circle cx="{wx+r.uniform(30,ww-30):.0f}" cy="{wy+r.uniform(40,wh*0.7):.0f}" r="{r.uniform(18,40):.0f}" fill="{r.choice(["#e7b9c3","#efc8cf","#f3dbe0"])}" opacity="0.8"/>'
        g += f'<line x1="{wx+ww/2}" y1="{wy}" x2="{wx+ww/2}" y2="{wy+wh}" stroke="{INK}" stroke-width="3"/><line x1="{wx}" y1="{wy+wh*0.45}" x2="{wx+ww}" y2="{wy+wh*0.45}" stroke="{INK}" stroke-width="2"/>'
        g += _r(wx - 60, wy - 15, 56, wh + 30, "#efe9dc") + _r(wx + ww + 4, wy - 15, 56, wh + 30, "#efe9dc")
        g += _r(wx - 10, wy + wh, ww + 20, 22, "#cdb895")
        g += f'<path d="M{wx+50},{wy+wh} q-16,-46 6,-70 q22,24 6,70z" fill="#c98f6b" stroke="{INK}" stroke-width="2"/>'
    g += f'<rect x="0" y="{floor}" width="{W}" height="{H-floor}" fill="{"#6b5a50" if night else "#d9c4a2"}"/><line x1="0" y1="{floor}" x2="{W}" y2="{floor}" stroke="{INK}" stroke-width="3"/>'
    g += f'<path d="M{W*0.12:.0f},{floor+120} L{W*0.88:.0f},{floor+120} L{W*0.98:.0f},{H} L{W*0.02:.0f},{H}z" fill="#b9685a" stroke="{INK}" stroke-width="3"/>'
    g += f'<path d="M{W*0.16:.0f},{floor+150} L{W*0.84:.0f},{floor+150} L{W*0.92:.0f},{H-30} L{W*0.08:.0f},{H-30}z" fill="none" stroke="#e3c49a" stroke-width="3"/>'
    return g
