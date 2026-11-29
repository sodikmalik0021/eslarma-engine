"""People in poses + everyday Uzbek parts in the bashar.uz look (2026-11-29). Plain SVG for rsvg.

person(x, y, s, kind, pose, facing): kind man|oldman|woman|boy|girl; pose stand|walk|sit|kneel|dua|give|talk|carry|crouch|bow;
facing left|right (side view) or back. Faces are never drawn (back of the head, or a plain side head)."""
import math, random

INK = "#4a4038"
SKIN, HAIR, CAP = "#d6b592", "#3a3129", "#f3efe6"
LOOK = {"man": ("#5f8a6c", "#7a7a72"), "oldman": ("#8c8a7e", "#6f6d66"), "woman": ("#6f9a86", "#6f9a86"),
        "boy": ("#c46f55", "#6f7078"), "girl": ("#d29b88", "#d29b88")}


def _p(pts, fill, sw=2.0):
    return '<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f'" fill="{fill}" stroke="{INK}" stroke-width="{sw}" stroke-linejoin="round"/>'


def _shade(c, k):
    c = c.lstrip("#")
    return "#" + "".join(f"{max(0, min(255, int(int(c[i:i+2], 16) * k))):02x}" for i in (0, 2, 4))


def _head(x, y, r, kind, side=0):
    """side=0: back view (hair covers the head under the cap, ears show); side=+1/-1: plain profile facing right/left"""
    hair = HAIR if kind != "oldman" else "#bdb6aa"
    if kind in ("woman", "girl"):
        g = f'<path d="M{x-r*1.25:.1f},{y+r*1.4:.1f} Q{x-r*1.35:.1f},{y-r*1.5:.1f} {x:.1f},{y-r*1.45:.1f} Q{x+r*1.35:.1f},{y-r*1.5:.1f} {x+r*1.25:.1f},{y+r*1.4:.1f}z" fill="#f1ece2" stroke="{INK}" stroke-width="1.8"/>'
        if side:
            g += f'<ellipse cx="{x+side*r*0.5:.1f}" cy="{y+r*0.05:.1f}" rx="{r*0.5:.1f}" ry="{r*0.72:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.2"/>'
        return g
    if side == 0:
        g = f'<ellipse cx="{x-r*1.0:.1f}" cy="{y+r*0.1:.1f}" rx="{r*0.22:.1f}" ry="{r*0.38:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.1"/>'
        g += f'<ellipse cx="{x+r*1.0:.1f}" cy="{y+r*0.1:.1f}" rx="{r*0.22:.1f}" ry="{r*0.38:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.1"/>'
        g += f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{r:.1f}" ry="{r*1.15:.1f}" fill="{hair}" stroke="{INK}" stroke-width="1.8"/>'
    else:
        g = f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{r:.1f}" ry="{r*1.15:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.8"/>'
        g += f'<path d="M{x-side*r*0.98:.1f},{y-r*0.35:.1f} q{-side*r*0.1:.1f},{r*1.0:.1f} {side*r*0.55:.1f},{r*1.05:.1f} q{side*r*0.25:.1f},{-r*0.6:.1f} {side*r*0.05:.1f},{-r*1.05:.1f}z" fill="{hair}"/>'
        g += f'<ellipse cx="{x-side*r*0.15:.1f}" cy="{y+r*0.05:.1f}" rx="{r*0.2:.1f}" ry="{r*0.34:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.0"/>'
        if kind == "oldman":
            g += f'<path d="M{x+side*r*0.1:.1f},{y+r*0.55:.1f} q{side*r*0.9:.1f},{r*0.1:.1f} {side*r*0.8:.1f},{-r*0.5:.1f} q{side*r*0.1:.1f},{r*1.2:.1f} {-side*r*0.7:.1f},{r*1.0:.1f}z" fill="#eeeae2" stroke="{INK}" stroke-width="1.2"/>'
    g += f'<path d="M{x-r*1.02:.1f},{y-r*0.15:.1f} q0,{-r*1.15:.1f} {r*1.02:.1f},{-r*1.2:.1f} q{r*1.02:.1f},{r*0.05:.1f} {r*1.02:.1f},{r*1.2:.1f} q{-r*1.02:.1f},{-r*0.3:.1f} {-r*2.04:.1f},0z" fill="{CAP}" stroke="{INK}" stroke-width="1.6"/>'
    return g


def person(x, y, s=1.0, kind="man", pose="stand", facing="back"):
    kind = kind if kind in LOOK else "man"
    small = kind in ("boy", "girl")
    k = s * (0.62 if small else 1.0)
    coat, legs = LOOK[kind]
    dark = _shade(coat, 0.82)
    side = 0 if facing == "back" else (1 if facing == "right" else -1)
    if pose in ("walk", "give", "talk", "carry", "crouch", "bow", "sit") and side == 0:
        side = 1
    H = 300 * k
    r = 17 * k
    g = f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{50*k:.1f}" ry="{8*k:.1f}" fill="#3a2f26" opacity="0.15"/>'
    long_dress = kind in ("woman", "girl")

    if pose == "kneel":  # prayer, sitting on the heels, seen from behind
        g += _p([(x-62*k, y), (x-55*k, y-48*k), (x+55*k, y-48*k), (x+62*k, y)], legs if not long_dress else coat)
        g += f'<ellipse cx="{x-28*k:.1f}" cy="{y-4*k:.1f}" rx="{16*k:.1f}" ry="{8*k:.1f}" fill="#4b463f"/><ellipse cx="{x+28*k:.1f}" cy="{y-4*k:.1f}" rx="{16*k:.1f}" ry="{8*k:.1f}" fill="#4b463f"/>'
        g += _p([(x-44*k, y-170*k), (x+44*k, y-170*k), (x+60*k, y-40*k), (x-60*k, y-40*k)], coat)
        g += _p([(x+12*k, y-170*k), (x+44*k, y-170*k), (x+60*k, y-40*k), (x+18*k, y-40*k)], dark, 0)
        g += f'<path d="M{x:.1f},{y-168*k:.1f} L{x:.1f},{y-42*k:.1f}" stroke="{_shade(coat,0.7)}" stroke-width="2"/>'
        g += _head(x, y - 195 * k, r, kind, 0)
        return g

    if pose == "floorsit":  # sitting cross-legged on the floor / at a dastarxon, seen from the side or behind
        g += f'<ellipse cx="{x:.1f}" cy="{y-18*k:.1f}" rx="{58*k:.1f}" ry="{20*k:.1f}" fill="{legs if not long_dress else coat}" stroke="{INK}" stroke-width="1.8"/>'
        g += _p([(x-40*k, y-150*k), (x+40*k, y-150*k), (x+52*k, y-24*k), (x-52*k, y-24*k)], coat)
        g += _p([(x+10*k, y-150*k), (x+40*k, y-150*k), (x+52*k, y-24*k), (x+16*k, y-24*k)], dark, 0)
        g += _head(x, y - 176 * k, r, kind, side if side else 0)
        return g

    if pose == "sit":  # side view, seated on something at knee height
        hip = y - 95 * k
        g += _p([(x-30*k*side, hip), (x+45*k*side, hip-8*k), (x+48*k*side, hip+12*k), (x-30*k*side, hip+18*k)], legs)  # thigh
        g += _p([(x+38*k*side, hip), (x+52*k*side, hip), (x+50*k*side, y-6*k), (x+36*k*side, y-6*k)], legs)  # shin
        g += f'<ellipse cx="{x+52*k*side:.1f}" cy="{y-4*k:.1f}" rx="{14*k:.1f}" ry="{6*k:.1f}" fill="#3e352d"/>'
        g += _p([(x-34*k*side, hip+14*k), (x-30*k*side, hip-150*k), (x+20*k*side, hip-150*k), (x+26*k*side, hip+10*k)], coat)
        g += _p([(x+2*k*side, hip-140*k), (x+22*k*side, hip-140*k), (x+46*k*side, hip-40*k), (x+30*k*side, hip-32*k)], dark)  # arm to the knee
        g += _head(x - 4 * k * side, hip - 180 * k, r, kind, side)
        return g

    if pose == "crouch":  # side view, knees bent, leaning to a child
        g += _p([(x-20*k*side, y-110*k), (x+30*k*side, y-70*k), (x+20*k*side, y-4*k), (x+6*k*side, y-4*k), (x+12*k*side, y-62*k), (x-30*k*side, y-92*k)], legs)
        g += f'<ellipse cx="{x+20*k*side:.1f}" cy="{y-3*k:.1f}" rx="{14*k:.1f}" ry="{6*k:.1f}" fill="#3e352d"/>'
        g += _p([(x-40*k*side, y-100*k), (x-10*k*side, y-235*k), (x+30*k*side, y-225*k), (x+10*k*side, y-90*k)], coat)
        g += _p([(x+20*k*side, y-215*k), (x+34*k*side, y-208*k), (x+70*k*side, y-150*k), (x+58*k*side, y-140*k)], dark)
        g += f'<ellipse cx="{x+66*k*side:.1f}" cy="{y-142*k:.1f}" rx="{7*k:.1f}" ry="{8*k:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.2"/>'
        g += _head(x + 14 * k * side, y - 258 * k, r, kind, side)
        return g

    # standing poses
    lean = {"bow": 0.18, "carry": 0.12, "walk": 0.03}.get(pose, 0.0)
    sh = y - H * 0.80
    nx = x + side * H * lean * 0.5
    if pose == "walk" or pose == "carry":
        g += _p([(x-6*k, y-H*0.36), (x+8*k, y-H*0.36), (x+30*k*side+6*k, y-6*k), (x+16*k*side, y-6*k)], legs, 1.8)
        g += _p([(x-6*k, y-H*0.36), (x+8*k, y-H*0.36), (x-20*k*side+4*k, y-6*k), (x-32*k*side, y-6*k)], _shade(legs, 0.88), 1.8)
        g += f'<ellipse cx="{x+26*k*side:.1f}" cy="{y-5*k:.1f}" rx="{12*k:.1f}" ry="{5.5*k:.1f}" fill="#3e352d"/><ellipse cx="{x-26*k*side:.1f}" cy="{y-5*k:.1f}" rx="{12*k:.1f}" ry="{5.5*k:.1f}" fill="#3e352d"/>'
    elif not long_dress:
        g += _p([(x-20*k, y-H*0.36), (x-3*k, y-H*0.36), (x-6*k, y-7*k), (x-21*k, y-7*k)], legs, 1.8)
        g += _p([(x+3*k, y-H*0.36), (x+20*k, y-H*0.36), (x+21*k, y-7*k), (x+6*k, y-7*k)], legs, 1.8)
        g += f'<ellipse cx="{x-14*k:.1f}" cy="{y-5*k:.1f}" rx="{12*k:.1f}" ry="{6*k:.1f}" fill="#3e352d"/><ellipse cx="{x+14*k:.1f}" cy="{y-5*k:.1f}" rx="{12*k:.1f}" ry="{6*k:.1f}" fill="#3e352d"/>'
    bottom = y - 4 * k if long_dress else y - H * 0.33
    wide = 38 * k if long_dress else 34 * k
    g += _p([(nx - 30*k, sh), (nx + 30*k, sh), (x + wide, bottom), (x - wide, bottom)], coat)
    g += _p([(nx + 8*k, sh), (nx + 30*k, sh), (x + wide, bottom), (x + 12*k, bottom)], dark, 0)
    if pose == "carry":  # a sack on the back
        bx = nx - side * 40 * k
        g += f'<ellipse cx="{bx:.1f}" cy="{sh+40*k:.1f}" rx="{42*k:.1f}" ry="{55*k:.1f}" fill="#c9b28a" stroke="{INK}" stroke-width="1.8"/>'
    # arms
    if pose == "dua":
        for sd in (-1, 1):
            g += _p([(nx+sd*26*k, sh+6*k), (nx+sd*36*k, sh-4*k), (nx+sd*44*k, sh-70*k), (nx+sd*32*k, sh-72*k)], dark if sd > 0 else coat)
            g += f'<ellipse cx="{nx+sd*39*k:.1f}" cy="{sh-80*k:.1f}" rx="{8*k:.1f}" ry="{10*k:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.2"/>'
    elif pose in ("give", "talk"):
        reach = 70 if pose == "give" else 45
        g += _p([(nx+side*18*k, sh+8*k), (nx+side*30*k, sh+2*k), (nx+side*(reach+10)*k, sh+70*k), (nx+side*reach*k, sh+80*k)], dark)
        g += f'<ellipse cx="{nx+side*(reach+8)*k:.1f}" cy="{sh+80*k:.1f}" rx="{7.5*k:.1f}" ry="{8*k:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.2"/>'
    else:
        for sd in (-1, 1):
            ax = nx + sd * 30 * k
            g += _p([(ax, sh+4*k), (ax+sd*12*k, sh+10*k), (ax+sd*10*k, sh+H*0.30), (ax-sd*2*k, sh+H*0.30)], dark if sd > 0 else coat, 1.8)
    g += f'<rect x="{nx-7*k:.1f}" y="{sh-16*k:.1f}" width="{14*k:.1f}" height="{18*k:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.2"/>'
    g += _head(nx + side * 2 * k, sh - 34 * k, r, kind, side)
    if kind == "oldman" and pose in ("stand", "walk"):  # walking stick
        g += f'<path d="M{x+side*48*k:.1f},{y:.1f} L{x+side*40*k:.1f},{sh+70*k:.1f} q{side*4*k:.1f},{-12*k:.1f} {-side*10*k:.1f},{-10*k:.1f}" stroke="#7a5b3d" stroke-width="{4*k:.1f}" fill="none"/>'
    return g


# ---------------- everyday Uzbek parts ----------------
def sedan(x, y, s=1.0, facing=1):
    """old white sedan (Zhiguli-like), side view, bashar.uz style"""
    f = facing
    g = f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{230*s:.1f}" ry="{16*s:.1f}" fill="#3a2f26" opacity="0.15"/>'
    body = [(-230, -30), (-230, -95), (-120, -105), (-75, -175), (95, -175), (150, -110), (230, -95), (232, -30)]
    g += _p([(x + f * px * s, y + py * s) for px, py in body], "#f1eee6")
    for wx0, wx1 in ((-62, 8), (18, 88)):
        g += _p([(x + f * wx0 * s, y - 112 * s), (x + f * (wx0 + 12) * s, y - 165 * s), (x + f * wx1 * s, y - 165 * s), (x + f * (wx1 + 28) * s, y - 112 * s)], "#9eb3bb", 1.6)
    g += f'<path d="M{x-f*225*s:.1f},{y-62*s:.1f} L{x+f*228*s:.1f},{y-62*s:.1f}" stroke="#c9c3b6" stroke-width="{3*s:.1f}"/>'
    g += f'<rect x="{x+(f*222-(10 if f>0 else 0))*s:.1f}" y="{y-86*s:.1f}" width="{10*s:.1f}" height="{16*s:.1f}" fill="#f2d48c" stroke="{INK}" stroke-width="1"/>'
    for wx in (-140, 140):
        g += f'<circle cx="{x+f*wx*s:.1f}" cy="{y-26*s:.1f}" r="{36*s:.1f}" fill="#3e3a36" stroke="{INK}" stroke-width="2"/><circle cx="{x+f*wx*s:.1f}" cy="{y-26*s:.1f}" r="{17*s:.1f}" fill="#cfcac0"/>'
    return g


def tapchan(x, y, s=1.0, food=True):
    """wooden tapchan (raised platform) with a red rug and a dastarxon"""
    g = _p([(x-260*s, y-110*s), (x+260*s, y-110*s), (x+260*s, y-80*s), (x-260*s, y-80*s)], "#a98663")
    for lx in (-250, -10, 230):
        g += f'<rect x="{x+lx*s:.1f}" y="{y-80*s:.1f}" width="{20*s:.1f}" height="{80*s:.1f}" fill="#9b7a58" stroke="{INK}" stroke-width="1.6"/>'
    g += _p([(x-240*s, y-112*s), (x+240*s, y-112*s), (x+220*s, y-132*s), (x-220*s, y-132*s)], "#b9685a", 1.6)
    if food:
        g += f'<ellipse cx="{x:.1f}" cy="{y-134*s:.1f}" rx="{120*s:.1f}" ry="{16*s:.1f}" fill="#f1ece2" stroke="{INK}" stroke-width="1.4"/>'
        g += f'<ellipse cx="{x-40*s:.1f}" cy="{y-142*s:.1f}" rx="{30*s:.1f}" ry="{9*s:.1f}" fill="#d9a65a" stroke="{INK}" stroke-width="1.2"/>'
        g += f'<path d="M{x+30*s:.1f},{y-136*s:.1f} q0,{-34*s:.1f} {26*s:.1f},{-34*s:.1f} q{26*s:.1f},0 {26*s:.1f},{34*s:.1f}z" fill="#5e8f86" stroke="{INK}" stroke-width="1.4"/>'
    return g


def stall(x, y, s=1.0):
    """bazaar stall with a striped awning, crates of fruit"""
    g = f'<rect x="{x-230*s:.1f}" y="{y-110*s:.1f}" width="{460*s:.1f}" height="{110*s:.1f}" fill="#b98d57" stroke="{INK}" stroke-width="2"/>'
    for k in range(6):
        g += f'<path d="M{x+(-230+k*80)*s:.1f},{y-300*s:.1f} l{80*s:.1f},0 l0,{34*s:.1f} q{-40*s:.1f},{18*s:.1f} {-80*s:.1f},0z" fill="{"#efe4d0" if k%2 else "#d98d6a"}" stroke="{INK}" stroke-width="1.6"/>'
    for px in (-220, 210):
        g += f'<rect x="{x+px*s:.1f}" y="{y-300*s:.1f}" width="{10*s:.1f}" height="{300*s:.1f}" fill="#8a6a55" stroke="{INK}" stroke-width="1.2"/>'
    r = random.Random(3)
    for cx in (-150, -40, 70, 170):
        g += f'<rect x="{x+(cx-45)*s:.1f}" y="{y-150*s:.1f}" width="{90*s:.1f}" height="{40*s:.1f}" fill="#c9a274" stroke="{INK}" stroke-width="1.4"/>'
        col = r.choice(["#c9584a", "#e2b84f", "#9bb06a", "#e48a4f"])
        for j in range(5):
            g += f'<circle cx="{x+(cx-30+j*15)*s:.1f}" cy="{y-155*s:.1f}" r="{10*s:.1f}" fill="{col}" stroke="{INK}" stroke-width="0.8"/>'
    return g


def bank(x, y, s=1.0, label="BANK"):
    """bank: a grey stone building with columns and a plate"""
    g = _p([(x-260*s, y-90*s), (x+260*s, y-90*s), (x+260*s, y), (x-260*s, y)], "#d8d3c8")
    g += _p([(x-280*s, y-470*s), (x+280*s, y-470*s), (x, y-560*s)], "#cfc8ba")
    g += f'<rect x="{x-270*s:.1f}" y="{y-470*s:.1f}" width="{540*s:.1f}" height="{30*s:.1f}" fill="#c8c1b3" stroke="{INK}" stroke-width="1.8"/>'
    for k in range(6):
        cx = x - 225 * s + k * 90 * s
        g += f'<rect x="{cx-16*s:.1f}" y="{y-440*s:.1f}" width="{32*s:.1f}" height="{350*s:.1f}" fill="#eceae4" stroke="{INK}" stroke-width="1.6"/>'
    g += f'<rect x="{x-40*s:.1f}" y="{y-220*s:.1f}" width="{80*s:.1f}" height="{130*s:.1f}" fill="#4f6670" stroke="{INK}" stroke-width="1.6"/>'
    if label:
        g += f'<text x="{x:.1f}" y="{y-448*s:.1f}" font-family="Inter, sans-serif" font-weight="800" font-size="{26*s:.1f}" fill="#4a4038" text-anchor="middle">{label[:10]}</text>'
    return g


def houses_mix(x, y, s=1.0):
    """a big rich house and a small poor hut side by side (kattadur-kichikdur, koshona-cho'ldivor)"""
    g = f'<rect x="{x-330*s:.1f}" y="{y-420*s:.1f}" width="{360*s:.1f}" height="{420*s:.1f}" fill="#efe4d0" stroke="{INK}" stroke-width="2"/>'
    g += f'<rect x="{x-350*s:.1f}" y="{y-440*s:.1f}" width="{400*s:.1f}" height="{24*s:.1f}" fill="#9b7a58" stroke="{INK}" stroke-width="2"/>'
    for wx in (-300, -210, -120, -30 + 0):
        for wy in (-380, -250):
            g += f'<rect x="{x+wx*s:.1f}" y="{y+wy*s:.1f}" width="{50*s:.1f}" height="{70*s:.1f}" fill="#f2d48c" stroke="{INK}" stroke-width="1.4"/>'
    g += f'<rect x="{x-175*s:.1f}" y="{y-120*s:.1f}" width="{60*s:.1f}" height="{120*s:.1f}" fill="#5e8f86" stroke="{INK}" stroke-width="1.6"/>'
    g += f'<rect x="{x+120*s:.1f}" y="{y-150*s:.1f}" width="{200*s:.1f}" height="{150*s:.1f}" fill="#d9c7a8" stroke="{INK}" stroke-width="2"/>'
    g += _p([(x+105*s, y-150*s), (x+335*s, y-150*s), (x+300*s, y-190*s), (x+140*s, y-190*s)], "#b9a07c")
    g += f'<rect x="{x+150*s:.1f}" y="{y-80*s:.1f}" width="{44*s:.1f}" height="{80*s:.1f}" fill="#8a6a55" stroke="{INK}" stroke-width="1.4"/>'
    g += f'<rect x="{x+230*s:.1f}" y="{y-120*s:.1f}" width="{40*s:.1f}" height="{36*s:.1f}" fill="#f2d48c" stroke="{INK}" stroke-width="1.2"/>'
    return g


def short_blanket(x, y, s=1.0):
    """'ko'rpangga qarab oyoq uzat': a man lying under a blanket that is too short, his feet stick out (live within your means)"""
    g = f'<rect x="{x-300*s:.1f}" y="{y-60*s:.1f}" width="{600*s:.1f}" height="{60*s:.1f}" fill="#b9685a" stroke="{INK}" stroke-width="2"/>'
    g += f'<ellipse cx="{x-250*s:.1f}" cy="{y-82*s:.1f}" rx="{45*s:.1f}" ry="{24*s:.1f}" fill="#f1ece2" stroke="{INK}" stroke-width="1.6"/>'
    g += f'<ellipse cx="{x-245*s:.1f}" cy="{y-110*s:.1f}" rx="{26*s:.1f}" ry="{24*s:.1f}" fill="{HAIR}" stroke="{INK}" stroke-width="1.6"/>'
    g += f'<path d="M{x-235*s:.1f},{y-128*s:.1f} q{-26*s:.1f},{-4*s:.1f} {-36*s:.1f},{18*s:.1f} q{20*s:.1f},{-4*s:.1f} {36*s:.1f},{0}z" fill="{CAP}" stroke="{INK}" stroke-width="1.2"/>'
    g += f'<path d="M{x-210*s:.1f},{y-70*s:.1f} Q{x-60*s:.1f},{y-150*s:.1f} {x+130*s:.1f},{y-70*s:.1f}z" fill="#5e8f86" stroke="{INK}" stroke-width="2"/>'  # the short blanket
    g += f'<path d="M{x+130*s:.1f},{y-86*s:.1f} L{x+230*s:.1f},{y-86*s:.1f} L{x+230*s:.1f},{y-66*s:.1f} L{x+130*s:.1f},{y-66*s:.1f}z" fill="#7a7a72" stroke="{INK}" stroke-width="1.6"/>'  # legs out
    g += f'<ellipse cx="{x+245*s:.1f}" cy="{y-82*s:.1f}" rx="{16*s:.1f}" ry="{20*s:.1f}" fill="{SKIN}" stroke="{INK}" stroke-width="1.6"/>'  # bare feet
    return g
