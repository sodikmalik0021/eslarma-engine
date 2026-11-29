"""SVG illustration kit in the reference style: cream houses, stairs, blue doors, lanterns, flowers, faceless figures."""
import random, subprocess

SW, SH = 1242, 2208  # 1.15x of 1080x1920, room for camera moves
INK = "#4a4038"  # warm brown ink (bashar.uz look)
WALL, WALL2, WALL3 = "#efe4d2", "#e0d2bd", "#cdbfae"
DOOR = "#5e8f86"; WOOD = "#8a6a55"

def defs():
    return f'''<defs>
<linearGradient id="nightsky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#3b4660"/><stop offset="0.6" stop-color="#6b7088"/><stop offset="1" stop-color="#b3a5ad"/></linearGradient>
<linearGradient id="dawnsky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c3aab6"/><stop offset="0.5" stop-color="#e3cbbd"/><stop offset="1" stop-color="#f3e5cf"/></linearGradient>
<linearGradient id="daysky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#c8d6d8"/><stop offset="1" stop-color="#f1eadd"/></linearGradient>
<radialGradient id="glow"><stop offset="0" stop-color="#ffd98a" stop-opacity="0.85"/><stop offset="0.35" stop-color="#ffc96b" stop-opacity="0.35"/><stop offset="1" stop-color="#ffc96b" stop-opacity="0"/></radialGradient>
<radialGradient id="dusk" cx="0.5" cy="0.3" r="0.8"><stop offset="0" stop-color="#ffffff" stop-opacity="0"/><stop offset="1" stop-color="#4a4660" stop-opacity="0.22"/></radialGradient>
<filter id="soft"><feGaussianBlur stdDeviation="1.2"/></filter>
<filter id="wc" x="0" y="0" width="1" height="1"><feTurbulence type="fractalNoise" baseFrequency="0.012" numOctaves="3" seed="4"/><feColorMatrix values="0 0 0 0 0.25  0 0 0 0 0.24  0 0 0 0 0.32  0 0 0 0.10 0"/><feComposite in2="SourceGraphic" operator="in"/><feBlend in="SourceGraphic" mode="multiply"/></filter>
</defs>'''

def svg(body, sky="nightsky", night=True):
    over = '<rect width="100%" height="100%" fill="url(#dusk)"/>' if night else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SW}" height="{SH}" viewBox="0 0 {SW} {SH}">{defs()}'
            f'<g filter="url(#wc)"><rect width="100%" height="100%" fill="url(#{sky})"/>{body}{over}</g></svg>')

def render(svg_text, png):
    open(png[:-4] + ".svg", "w").write(svg_text)
    subprocess.run(["rsvg-convert", "-w", str(SW), "-h", str(SH), png[:-4] + ".svg", "-o", png], check=True)

def poly(pts, fill, stroke=INK, sw=2.2, op=1):
    p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return f'<polygon points="{p}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" stroke-linejoin="round" opacity="{op}"/>'

def rect(x, y, w, h, fill, stroke=INK, sw=2.2, rx=0):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'

def clouds(y, n=4, col="#d9d6e6", op=0.55, seed=1):
    r = random.Random(seed); out = ""
    for _ in range(n):
        x = r.uniform(-100, SW); w = r.uniform(250, 520); h = r.uniform(28, 55); yy = y + r.uniform(-60, 60)
        out += f'<path d="M{x},{yy} q{w*0.2},{-h} {w*0.45},{-h*0.4} q{w*0.2},{-h*0.9} {w*0.4},{-h*0.1} q{w*0.15},{h*0.2} {w*0.15},{h*0.5} z" fill="{col}" opacity="{op}" stroke="{INK}" stroke-width="1.5"/>'
    return out

def window(x, y, w, h, shut=True):
    s = rect(x, y, w, h, "#4d5770" if not shut else DOOR)
    if shut:
        s += f'<line x1="{x+w/2}" y1="{y}" x2="{x+w/2}" y2="{y+h}" stroke="{INK}" stroke-width="2"/>'
        for k in range(1, 6):
            s += f'<line x1="{x+4}" y1="{y+h*k/6}" x2="{x+w-4}" y2="{y+h*k/6}" stroke="#56698a" stroke-width="1.5"/>'
    return s

def door(x, y, w, h, col=DOOR):
    s = rect(x, y, w, h, col, rx=3)
    s += rect(x + w*0.14, y + h*0.08, w*0.72, h*0.36, "none", sw=1.6)
    s += rect(x + w*0.14, y + h*0.52, w*0.72, h*0.38, "none", sw=1.6)
    s += f'<circle cx="{x+w*0.82}" cy="{y+h*0.5}" r="4" fill="{INK}"/>'
    return s

def lantern(x, y, s=1.0, lit=True):
    g = f'<circle cx="{x}" cy="{y+30*s}" r="{140*s}" fill="url(#glow)"/>' if lit else ""
    g += f'<path d="M{x-45*s},{y-40*s} q{-10*s},{-35*s} {30*s},{-40*s} l{15*s},0 l0,{40*s}" fill="none" stroke="{INK}" stroke-width="{3*s}"/>'
    g += poly([(x-18*s, y), (x+18*s, y), (x+14*s, y+60*s), (x-14*s, y+60*s)], "#ffe3a1" if lit else "#7a7f93", sw=2.5*s)
    g += poly([(x-24*s, y), (x, y-16*s), (x+24*s, y)], "#3f3f4f", sw=2*s)
    g += f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y+60*s}" stroke="{INK}" stroke-width="{1.5*s}"/>'
    return g

def pot(x, y, s=1.0, seed=0, flowers=True):
    r = random.Random(seed)
    g = poly([(x-22*s, y-34*s), (x+22*s, y-34*s), (x+16*s, y), (x-16*s, y)], "#b9785a", sw=1.8*s)
    if flowers:
        for _ in range(7):
            lx, ly = x + r.uniform(-30, 30)*s, y - 34*s - r.uniform(5, 45)*s
            g += f'<ellipse cx="{lx}" cy="{ly}" rx="{9*s}" ry="{5*s}" fill="#5f8a55" stroke="{INK}" stroke-width="1" transform="rotate({r.uniform(-50,50)} {lx} {ly})"/>'
        for _ in range(4):
            fx, fy = x + r.uniform(-24, 24)*s, y - 34*s - r.uniform(15, 50)*s
            g += f'<circle cx="{fx}" cy="{fy}" r="{7*s}" fill="{r.choice(["#d04a7a","#e06b8f","#c43d55","#f2a1b8"])}" stroke="{INK}" stroke-width="1"/>'
    return g

def man(x, y, s=1.0, back=True, walk=0.0, cap=True, coat="#5f8a6c"):
    """Faceless man in the bashar.uz look: long chapan to the knees, grey trousers, dark shoes, white skullcap; (x,y) = feet center.
    back=True: seen from behind (hair under the cap); back=False: from the front with a plain face (no features)."""
    h = 300 * s
    dark = _shade(coat, 0.82)
    g = f'<ellipse cx="{x}" cy="{y}" rx="{52*s}" ry="{9*s}" fill="#3a2f26" opacity="0.16"/>'
    lx = walk * 22 * s
    # trousers and shoes
    g += poly([(x-21*s, y-h*0.36), (x-3*s, y-h*0.36), (x-6*s+lx, y-7*s), (x-22*s+lx, y-7*s)], "#7a7a72", sw=2)
    g += poly([(x+3*s, y-h*0.36), (x+21*s, y-h*0.36), (x+22*s-lx, y-7*s), (x+6*s-lx, y-7*s)], "#7a7a72", sw=2)
    g += f'<ellipse cx="{x-14*s+lx}" cy="{y-5*s}" rx="{12*s}" ry="{6*s}" fill="#3e352d" stroke="{INK}" stroke-width="1.6"/>'
    g += f'<ellipse cx="{x+14*s-lx}" cy="{y-5*s}" rx="{12*s}" ry="{6*s}" fill="#3e352d" stroke="{INK}" stroke-width="1.6"/>'
    # chapan: shoulders to knees, slightly A-line, one shaded side, centre line
    g += poly([(x-33*s, y-h*0.80), (x+33*s, y-h*0.80), (x+40*s, y-h*0.33), (x-40*s, y-h*0.33)], coat, sw=2)
    g += poly([(x+10*s, y-h*0.80), (x+33*s, y-h*0.80), (x+40*s, y-h*0.33), (x+14*s, y-h*0.33)], dark, sw=0)
    g += f'<path d="M{x},{y-h*0.78} L{x},{y-h*0.34}" stroke="{_shade(coat, 0.7)}" stroke-width="{2*s:.1f}"/>'
    g += f'<path d="M{x-33*s},{y-h*0.33} L{x+40*s},{y-h*0.33}" stroke="{INK}" stroke-width="2"/>'
    # sleeves hanging down with hands
    for side in (-1, 1):
        sx = x + side * 33 * s
        g += poly([(sx, y-h*0.79), (sx + side*12*s, y-h*0.74), (sx + side*14*s, y-h*0.50), (sx + side*2*s, y-h*0.50)], dark if side > 0 else coat, sw=2)
        g += f'<ellipse cx="{sx + side*8*s}" cy="{y-h*0.48}" rx="{6.5*s}" ry="{8*s}" fill="#d6b592" stroke="{INK}" stroke-width="1.5"/>'
    # collar, neck, head
    g += poly([(x-16*s, y-h*0.81), (x+16*s, y-h*0.81), (x+9*s, y-h*0.76), (x-9*s, y-h*0.76)], _shade(coat, 0.75), sw=1.6)
    g += rect(x-7*s, y-h*0.86, 14*s, h*0.05, "#d6b592", sw=1.4)
    g += f'<ellipse cx="{x}" cy="{y-h*0.92}" rx="{17*s}" ry="{20*s}" fill="#d6b592" stroke="{INK}" stroke-width="2"/>'
    if back:
        g += f'<path d="M{x-17*s},{y-h*0.93} q{-1*s},{17*s} {10*s},{21*s} l{14*s},0 q{11*s},{-4*s} {10*s},{-21*s}z" fill="#3a3129"/>'
        g += f'<ellipse cx="{x-17*s}" cy="{y-h*0.915}" rx="{3.5*s}" ry="{6*s}" fill="#d6b592" stroke="{INK}" stroke-width="1.2"/>'
        g += f'<ellipse cx="{x+17*s}" cy="{y-h*0.915}" rx="{3.5*s}" ry="{6*s}" fill="#d6b592" stroke="{INK}" stroke-width="1.2"/>'
    if cap:
        g += f'<path d="M{x-17.5*s},{y-h*0.935} q{0},{-20*s} {17.5*s},{-21*s} q{17.5*s},{1*s} {17.5*s},{21*s} q{-17.5*s},{-5*s} {-35*s},0z" fill="#f3efe6" stroke="{INK}" stroke-width="1.8"/>'
    return g


def _shade(hexcol, k):
    c = hexcol.lstrip("#")
    if len(c) != 6:
        return hexcol
    return "#" + "".join(f"{max(0, min(255, int(int(c[i:i+2], 16) * k))):02x}" for i in (0, 2, 4))


def woman(x, y, s=1.0, dress="#6f9a86", scarf="#f1ece2"):
    """woman in a long dress and hijab, seen from behind, no face"""
    h = 310 * s
    g = f'<ellipse cx="{x}" cy="{y}" rx="{52*s}" ry="{9*s}" fill="#3a2f26" opacity="0.16"/>'
    g += poly([(x-26*s, y-h*0.72), (x+26*s, y-h*0.72), (x+36*s, y-3*s), (x-36*s, y-3*s)], dress, sw=2)
    g += poly([(x+8*s, y-h*0.72), (x+26*s, y-h*0.72), (x+36*s, y-3*s), (x+12*s, y-3*s)], _shade(dress, 0.84), sw=0)
    g += f'<path d="M{x-28*s},{y-h*0.64} q{0},{-h*0.34} {28*s},{-h*0.34} q{28*s},0 {28*s},{h*0.34} q{-28*s},{h*0.09} {-56*s},0z" fill="{scarf}" stroke="{INK}" stroke-width="2"/>'
    return g

def stairs(x0, y0, x1, y1, wb, wt, n=22, col="#e6e0d6"):
    """Stairs from bottom (x0,y0,width wb) to top (x1,y1,width wt) in perspective."""
    g = ""
    for i in range(n):
        t0, t1 = i / n, (i + 1) / n
        k0, k1 = t0 ** 0.8, t1 ** 0.8
        ya, yb = y0 + (y1 - y0) * k0, y0 + (y1 - y0) * k1
        xa, xb = x0 + (x1 - x0) * k0, x0 + (x1 - x0) * k1
        wa, wbb = wb + (wt - wb) * k0, wb + (wt - wb) * k1
        mid = ya + (yb - ya) * 0.45
        g += poly([(xa - wa/2, ya), (xa + wa/2, ya), (xa + wa/2, mid), (xa - wa/2, mid)], "#d4cdc3", sw=1.4)
        g += poly([(xa - wa/2, mid), (xa + wa/2, mid), (xb + wbb/2, yb), (xb - wbb/2, yb)], col, sw=1.4)
    return g

def car(x, y, s=1.0, col="#355078", tilt=0):
    g = f'<g transform="rotate({tilt} {x} {y})">'
    g += f'<ellipse cx="{x}" cy="{y+6*s}" rx="{170*s}" ry="{16*s}" fill="#000" opacity="0.18"/>'
    g += f'<path d="M{x-165*s},{y-20*s} l0,{-45*s} q{10*s},{-25*s} {60*s},{-28*s} l{30*s},{-45*s} q{75*s},{-14*s} {150*s},0 l{40*s},{45*s} q{50*s},{5*s} {50*s},{30*s} l0,{43*s} z" fill="{col}" stroke="{INK}" stroke-width="3"/>'
    g += f'<path d="M{x-62*s},{y-96*s} l{22*s},{-32*s} q{55*s},{-10*s} {110*s},0 l{28*s},{32*s}z" fill="#c9d6e3" stroke="{INK}" stroke-width="2"/>'
    for wx in (-100, 100):
        g += f'<circle cx="{x+wx*s}" cy="{y-18*s}" r="{30*s}" fill="#2b2b33" stroke="{INK}" stroke-width="2"/><circle cx="{x+wx*s}" cy="{y-18*s}" r="{13*s}" fill="#9aa0ad"/>'
    return g + "</g>"
