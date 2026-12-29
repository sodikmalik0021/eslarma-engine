"""More 3D things for the reels (owner 2026-12-27). python3 more3d.py OUTDIR name ... [draft]"""
import sys,os,math,random
import bpy
from mathutils import Vector
import things3d as T
from things3d import mat,box,cyl,lathe,tube,ball,tor,prism,rot,leaf,WOOD,gold,white,black,grey,fin
GRN,TEAL,RED,CREAM=(.02,.20,.13),(.0,.26,.30),(.55,.03,.03),(.80,.70,.52)
hp=math.pi/2
def money():  # bundles of plain notes, no signs of a real currency
    p=mat((.30,.46,.30),.7,noise=.12,scale=9); b=mat((.80,.72,.50),.6); R=random.Random(2)
    for x,y,n in((-.62,.1,5),(.62,0,3),(.0,-.75,2)):
        for k in range(n):
            a=R.uniform(-.08,.08); z=.12+k*.235
            for j in range(4): o=box(x,y,z-.085+j*.056,1.12,.60,.045,p,.008); o.rotation_euler=(0,0,a+R.uniform(-.015,.015))
            o=box(x,y,z,.24,.625,.235,b,.012); o.rotation_euler=(0,0,a)
            o=tor(x,y,z+.118,.10,.012,mat((.10,.25,.14),.6)); 
def moneybag():
    c=mat((.46,.28,.12),.92,noise=.3,scale=8); lathe([(.01,0),(.62,.0),(.98,.22),(1.10,.65),(.95,1.15),(.55,1.55),(.30,1.75),(.34,1.92),(.52,2.18),(.40,2.16),(.24,1.95),(.01,1.9)],c); tor(0,0,1.76,.31,.055,gold())
    R=random.Random(3); g=gold(.24)
    for i in range(9): a=R.uniform(-2.6,-.4); r=R.uniform(1.15,1.7); o=cyl(r*math.cos(a),r*math.sin(a),.04+.001*i,.22,.06,g,.01)
def weight():  # debt: a heavy load
    m=mat((.05,.055,.06),.38,.7); lathe([(.01,0),(.80,0),(.88,.06),(1.0,.45),(.95,.95),(.62,1.32),(.40,1.42),(.01,1.45)],m)
    tube([(-.36,0,1.25),(-.62,0,1.75),(-.42,0,2.25),(.0,0,2.38),(.42,0,2.25),(.62,0,1.75),(.36,0,1.25)],.135,.135,m); o=cyl(0,-.97,.62,.30,.05,gold(.3),.01); o.rotation_euler=(hp-.12,0,0)
def chain():
    m=mat((.35,.36,.38),.28,1)
    for i in range(6):
        x=-1.65+i*.66; e=tor(x,0,.55+.10*math.sin(i),.36,.105,m,(hp if i%2 else 0,0,0)); e.scale=(1.35,.85,1)
    ball(2.05,.1,.62,.62,mat((.05,.055,.06),.35,.7))
def lock():
    b=gold(.28); box(0,0,.75,1.7,.62,1.45,b,.12); m=mat((.55,.56,.58),.2,1); tube([(-.55,0,1.3),(-.55,0,1.95),(-.42,0,2.40),(0,0,2.58),(.42,0,2.40),(.55,0,1.95),(.55,0,1.3)],.125,.125,m)
    k=black(.4); o=cyl(0,-.32,.86,.15,.05,k,0); o.rotation_euler=(hp,0,0); prism([(-.06,.82),(.06,.82),(.11,.40),(-.11,.40)],-.345,-.30,k,0)
def key():
    g=gold(.22); o=tor(-1.05,0,1.0,.42,.12,g,(hp,0,0)); tube([(-.62,0,1.0),(0,0,1.0),(.6,0,1.0),(1.45,0,1.0)],.10,.10,g)
    for x,h in((1.32,.50),(1.02,.36),(.76,.44)): box(x,0,1.0-h/2,.15,.14,h,g,.02)
def phone():
    f=box(0,0,1.55,1.45,.15,2.95,mat((.05,.055,.06),.25,.6),.10); s=mat((.03,.30,.33),.15,em=.35); box(0,-.075,1.55,1.30,.02,2.76,s,.04); c=[(.85,.55,.12),(.80,.80,.78),(.10,.45,.22),(.65,.10,.08)]
    for r in range(4):
        for q in range(3): box(-.40+q*.40,-.092,2.42-r*.42,.27,.015,.27,mat(c[(r+q)%4],.4),.05)
    box(0,-.092,.35,.50,.012,.05,white(),.02); o=box(0,.42,.55,.7,.05,1.2,grey(),.02); o.rotation_euler=(-.55,0,0)
def bank():
    st=mat(CREAM,.8,noise=.12,scale=6); z=.0
    for i in range(3): box(0,0,.07+i*.13,3.3-i*.22,1.9-i*.18,.13,st,.015)
    box(0,.2,1.25,2.5,1.1,1.75,st,.02); box(0,-.36,1.0,.55,.05,1.2,mat(GRN,.5),.02)
    for x in(-1.15,-.70,.70,1.15): lathe([(.15,.40),(.15,.48),(.105,.52),(.10,1.95),(.15,2.0),(.15,2.08)],white(.6),(x,-.62,0),32)
    box(0,-.05,2.16,2.9,1.55,.16,st,.02); prism([(-1.5,2.24),(1.5,2.24),(0,2.88)],-.80,.70,st,.02); o=cyl(0,-.82,2.48,.17,.05,gold(),.01); o.rotation_euler=(hp,0,0)
def plov():  # food
    d=mat((.80,.79,.75),.25); lathe([(.01,.0),(.55,0),(.60,.06),(1.45,.34),(1.62,.46),(1.58,.48),(1.40,.38),(.01,.20)],d,n=96); tor(0,0,.465,1.55,.022,mat(TEAL,.3)); R=random.Random(4)
    b=mat((.62,.33,.07),.7,noise=.3,scale=22); lathe([(1.25,.33),(1.05,.55),(.75,.82),(.35,1.02),(.01,1.08)],b,n=64)
    rc=[mat(c,.6) for c in((.80,.50,.13),(.72,.40,.09),(.85,.60,.22))]; me=[]
    for m in rc: q=bpy.data.meshes.new('r'); q.from_pydata([(-.05,0,0),(0,.015,0),(.05,0,0),(0,-.015,0),(0,0,.018)],[],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)]); q.materials.append(m); me.append(q)
    def top(r): return .33+.75*max(0,1-(r/1.28)**1.7)
    for _ in range(2600): a=R.uniform(0,6.28); r=1.26*math.sqrt(R.random()); o=bpy.data.objects.new('r',R.choice(me)); o.location=(r*math.cos(a),r*math.sin(a),top(r)+.012); o.rotation_euler=(R.uniform(-.7,.7),R.uniform(-.7,.7),R.uniform(0,6)); T.C.objects.link(o)
    ca=mat((.85,.26,.03),.5); mt=mat((.22,.09,.04),.7,noise=.4,scale=9)
    for _ in range(46): a=R.uniform(0,6.28); r=1.1*math.sqrt(R.random()); o=box(r*math.cos(a),r*math.sin(a),top(r)+.03,.26,.045,.04,ca,.008); o.rotation_euler=(R.uniform(-.4,.4),R.uniform(-.4,.4),R.uniform(0,6))
    for i in range(7): a=i*.9; r=.34 if i else 0; o=box(r*math.cos(a),r*math.sin(a),1.07-.09*(i>0),.24,.20,.17,mt,.05); o.rotation_euler=(R.uniform(-.3,.3),R.uniform(-.3,.3),a)
def spoon():
    m=mat((.62,.62,.63),.18,1); o=ball(0,-.95,.16,.42,m,.78,1.15,.30); tube([(0,-.50,.20),(0,.0,.36),(0,.7,.34),(0,1.5,.20)],.055,.085,m)
def honey():
    g=mat((.95,.47,.04),.12,em=.12); lathe([(.01,0),(.80,0),(.92,.10),(.95,.75),(.86,1.15),(.70,1.25),(.70,1.36),(.01,1.36)],g); c=mat((.72,.56,.30),.85,noise=.2,scale=9); lathe([(.80,1.30),(.80,1.52),(.70,1.62),(.01,1.64)],c); tor(0,0,1.30,.80,.035,mat((.50,.28,.10),.8))
    w=WOOD((.42,.20,.08))
    for k in range(6): o=cyl(1.35+k*.075,-.55-k*.02,.21,.20-.018*abs(k-2.5),.045,w,.01,32); o.rotation_euler=(0,hp,0)
    tube([(1.7,-.62,.21),(2.0,-.68,.25),(2.3,-.74,.29),(2.6,-.80,.33)],.045,.045,w)
def teapot():
    b=mat((.80,.79,.75),.18); t=mat(TEAL,.25); lathe([(.01,0),(.42,0),(.46,.05),(.80,.40),(.88,.72),(.74,1.06),(.42,1.24),(.36,1.28),(.01,1.28)],b); lathe([(.862,.56),(.89,.60),(.895,.80),(.855,.88)],t); lathe([(.40,1.27),(.40,1.32),(.20,1.42),(.05,1.46),(.05,1.52),(.09,1.58),(.01,1.64)],t)
    tube([(.70,0,.55),(1.12,0,.72),(1.18,0,1.10),(1.42,0,1.34)],.15,.07,b); tube([(-.68,0,1.05),(-1.18,0,1.12),(-1.30,0,.70),(-.80,0,.42)],.06,.06,b)
    lathe([(.01,.02),(.18,0),(.20,.05),(.36,.24),(.42,.40),(.40,.40),(.33,.25),(.01,.08)],b,(-1.0,-1.05,0)); lathe([(.01,.30),(.355,.31)],mat((.30,.10,.02),.1),(-1.0,-1.05,0)); tor(-1.0,-1.05,.40,.41,.012,t)
def apple():
    r=mat((.62,.03,.03),.22,noise=.25,scale=3); lathe([(.01,.16),(.22,.05),(.50,.03),(.88,.30),(1.05,.82),(.96,1.35),(.62,1.68),(.28,1.68),(.08,1.52),(.01,1.45)],r); tube([(0,0,1.45),(.03,0,1.7),(.08,0,1.9),(.16,0,2.08)],.04,.05,WOOD((.20,.10,.04))); leaf((.06,0,1.82),-.4,.75,.42,mat((.12,.42,.08),.4),.4)
def gift():
    c=mat(GRN,.5); g=gold(.3); box(0,0,.72,1.9,1.9,1.42,c,.03); box(0,0,1.52,2.06,2.06,.30,c,.03)
    for w,d in((.26,1.93),(1.93,.26)): box(0,0,.72,w,d,1.43,g,.01)
    for w,d in((.27,2.09),(2.09,.27)): box(0,0,1.525,w,d,.31,g,.01)
    for s in(-1,1): tube([(0,0,1.70),(s*.35,0,2.12),(s*.85,0,2.20),(s*.80,0,1.82),(s*.30,0,1.70),(0,0,1.70)],.075,.075,g)
    ball(0,0,1.74,.14,g)
def _door(a):
    z=0; st=mat(CREAM,.85,noise=.12,scale=6); w=WOOD((.32,.14,.05)); tq=mat((.02,.27,.27),.45)
    box(-1.0,0,1.55,.36,.5,3.1,st,.02); box(1.0,0,1.55,.36,.5,3.1,st,.02); box(0,0,3.22,2.36,.5,.36,st,.02); box(0,0,.05,2.5,1.0,.10,st,.02)
    if a: box(0,.24,1.55,1.64,.03,2.95,mat((1,.80,.42),.4,em=3.2),0)
    for s in(-1,1):
        P=bpy.data.objects.new('p',None); T.C.objects.link(P); P.location=(s*.80,-.20,0); P.rotation_euler=(0,0,s*a)
        L=[box(-s*.40,0,1.57,.79,.09,2.92,w,.015)]+[box(-s*.40,-.05,h,.56,.04,.72,tq,.02) for h in(.60,1.55,2.50)]+[box(-s*.40,-.075,h,.34,.03,.46,w,.02) for h in(.60,1.55,2.50)]+[tor(-s*.72,-.10,1.50,.085,.018,gold(),(hp,0,0))]
        for o in L: o.parent=P
def dooropen(): _door(1.75)
def doorclosed(): _door(0)
def ship():
    w=WOOD((.36,.16,.06)); n=24; v=[];f=[]
    for i in range(n+1):
        t=i/n; x=-1.7+3.4*t; b=.62*math.sin(math.pi*t)**.55+.03; top=.95+.55*(2*t-1)**2; bt=.18+.35*(2*t-1)**4
        for q in range(9): a=math.pi*q/8; v.append((x*(1-.10*math.sin(a)),-b*math.cos(a),top-(top-bt)*math.sin(a)**.8))
        if i<n:
            for q in range(8): k=i*9+q; f.append((k,k+1,k+10,k+9))
    me=bpy.data.meshes.new('h'); me.from_pydata(v,[],f); o=bpy.data.objects.new('h',me); T.C.objects.link(o); fin(o,w); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.07
    box(0,0,.86,2.5,.95,.06,WOOD((.50,.26,.11)),.01); tube([(0,0,.8),(0,0,1.6),(0,0,2.5),(0,0,3.4)],.06,.045,w); tube([(-.05,0,3.05),(.3,0,3.05),(.7,0,3.05),(1.0,0,3.05)],.03,.03,w)
    c=mat((.82,.76,.62),.9); v=[];f=[]; N=20
    for i in range(N+1):
        for j in range(N+1): x=-1.05+2.1*i/N; z=1.15+1.9*j/N; k=1-.25*(j/N); v.append((x*k,-.10-.42*math.sin(math.pi*j/N)*math.cos(1.2*x*.9),z))
    f=[(i*(N+1)+j,(i+1)*(N+1)+j,(i+1)*(N+1)+j+1,i*(N+1)+j+1) for i in range(N) for j in range(N)]; me=bpy.data.meshes.new('s'); me.from_pydata(v,[],f); o=bpy.data.objects.new('s',me); T.C.objects.link(o); fin(o,c); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.03
    a=mat((.01,.22,.32),.12); v=[];f=[]; N=60
    for i in range(N+1):
        for j in range(N+1): x=-2.2+4.4*i/N; y=-1.4+2.8*j/N; v.append((x,y,.34+.07*math.sin(3.2*x+1.2*y)+.04*math.sin(5*y-2*x)))
    f=[(i*(N+1)+j,(i+1)*(N+1)+j,(i+1)*(N+1)+j+1,i*(N+1)+j+1) for i in range(N) for j in range(N)]; me=bpy.data.meshes.new('w'); me.from_pydata(v,[],f); o=bpy.data.objects.new('w',me); T.C.objects.link(o); fin(o,a); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.40; s.offset=-1
def scales():
    g=gold(.25); lathe([(.01,0),(.80,0),(.80,.10),(.30,.22),(.09,.36),(.07,2.5),(.13,2.6),(.01,2.75)],g); tube([(-1.45,0,2.42),(-.7,0,2.52),(.7,0,2.52),(1.45,0,2.42)],.05,.05,g)
    for s in(-1,1):
        x=s*1.45
        for a in(0,2.1,4.2): tube([(x,0,2.40),(x+.18*math.cos(a),.18*math.sin(a),2.0),(x+.36*math.cos(a),.36*math.sin(a),1.6),(x+.54*math.cos(a),.54*math.sin(a),1.16)],.012,.012,g)
        lathe([(.01,.98),(.25,1.0),(.48,1.08),(.60,1.18),(.57,1.18),(.45,1.12),(.01,1.03)],g,(x,0,0))
def heart():
    q=[]
    for i in range(60): t=2*math.pi*i/60; q.append((.098*16*math.sin(t)**3*.72,1.55+.071*(13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t))))
    me=prism(q,-.12,.12,mat((.62,.02,.03),.20),.0); b=me.modifiers.new('b','BEVEL'); b.width=.30; b.segments=10; b.limit_method='ANGLE'; b.angle_limit=.9
def clock():
    r=mat(GRN,.3); o=cyl(0,0,1.45,1.25,.55,r,.10,96); o.rotation_euler=(hp,0,0); o=cyl(0,-.25,1.45,1.08,.10,white(.5),.01,96); o.rotation_euler=(hp,0,0); g=gold()
    for i in range(12): a=i*math.pi/6; o=box(.90*math.sin(a),-.315,1.45+.90*math.cos(a),.05 if i%3 else .08,.03,.15 if i%3 else .22,black(),.005); o.rotation_euler=(0,a,0)
    for a,l,w in((-.95,.56,.075),(1.05,.80,.05)): o=box(.5*l*math.sin(a),-.34,1.45+.5*l*math.cos(a),w,.03,l,black(),.01); o.rotation_euler=(0,a,0)
    ball(0,-.35,1.45,.07,g)
    for s in(-1,1): ball(s*.72,0,2.62,.36,g,1,1,.72); tube([(s*.75,0,.42),(s*.85,0,.28),(s*.92,0,.14),(s*.98,0,.02)],.08,.07,g)
    tube([(-.35,0,2.72),(-.28,0,3.02),(.28,0,3.02),(.35,0,2.72)],.045,.045,g)
def wheel():  # a running wheel: the faster you run, the faster it turns
    m=mat((.55,.56,.58),.25,1); g=gold()
    for y in(-.42,.42): tor(0,y,1.6,1.35,.06,m,(hp,0,0))
    for i in range(26): a=2*math.pi*i/26; o=cyl(1.35*math.cos(a),0,1.6+1.35*math.sin(a),.028,.84,m,0,16); o.rotation_euler=(hp,0,0)
    for i in range(3): a=math.pi*i/3; o=cyl(0,.42,1.6,.035,2.7,m,0,16); o.rotation_euler=(0,a,0)
    ball(0,.46,1.6,.13,g); w=WOOD(); tube([(0,.62,1.6),(-.5,.62,1.0),(-.85,.62,.4),(-1.1,.62,.05)],.08,.08,w); tube([(0,.62,1.6),(.5,.62,1.0),(.85,.62,.4),(1.1,.62,.05)],.08,.08,w); box(0,.1,.05,2.7,1.5,.10,w,.02)
def cradle():  # beshik
    w=WOOD((.42,.17,.06)); t=mat((.02,.27,.27),.45); c=mat((.055,.24,.18),.85)
    for s in(-1,1):
        x=s*1.25; tube([(x,-.75,.28),(x,-.35,.08),(x,.35,.08),(x,.75,.28)],.075,.075,w)
        for y in(-.50,.50): lathe([(.05,.10),(.075,.2),(.05,.35),(.07,.6),(.045,.9),(.07,1.25),(.045,1.5),(.08,1.62),(.01,1.72)],w,(x,y,0),24)
        box(x,0,.75,.07,.95,.55,t,.02); box(x,0,1.52,.06,.95,.07,w,.01)
    for y in(-.50,.50): box(0,y,.62,2.45,.06,.10,w,.01); box(0,y,.98,2.45,.06,.08,w,.01); [cyl(-1.0+.25*i,y,.80,.025,.32,w,0,12) for i in range(9)]
    box(0,0,.62,2.35,.90,.10,w,.01); box(0,0,.80,2.25,.86,.24,white(.9),.10); T.cloth(-.55,1.10,-.47,.47,.97,c,.010,3,.20); ball(-.85,0,1.0,.30,white(.9),.75,1.05,.38)
    tube([(-1.25,0,1.62),(-.6,0,1.85),(.6,0,1.85),(1.25,0,1.62)],.055,.055,w)
def briefcase():
    l=mat((.24,.10,.035),.45,noise=.25,scale=14); box(0,0,.92,2.5,.66,1.75,l,.10); box(0,-.02,1.42,2.54,.70,.80,mat((.18,.07,.025),.45,noise=.25,scale=14),.06); g=gold()
    for x in(-.75,.75): box(x,-.38,1.02,.20,.05,.28,g,.02)
    tube([(-.42,0,1.78),(-.38,0,2.10),(.38,0,2.10),(.42,0,1.78)],.07,.07,l)
def shovel():  # labour
    w=WOOD((.46,.24,.10)); m=mat((.40,.41,.43),.3,1); a=.0; tube([(0,0,1.0),(0,0,1.8),(0,0,2.6),(0,0,3.3)],.06,.06,w); o=cyl(0,0,3.34,.07,.62,w,.02,24); o.rotation_euler=(0,hp,0); lathe([(.085,.90),(.075,1.35)],m)
    prism([(-.44,1.02),(.44,1.02),(.46,.45),(.26,.12),(0,-.02),(-.26,.12),(-.46,.45)],-.03,.03,m,.02); d=mat((.16,.075,.03),1,noise=.6,scale=6); lathe([(1.25,0),(1.02,.18),(.62,.36),(.25,.46),(.01,.48)],d); R=random.Random(1)
    for _ in range(50): b=R.uniform(0,6.28); r=R.uniform(.7,1.4); ball(r*math.cos(b),r*math.sin(b),max(.03,.40-.30*r),R.uniform(.03,.09),d)
def fire():
    c=[mat((1,.16,.01),.6,em=2.2),mat((1,.38,.02),.6,em=3.2),mat((1,.72,.18),.6,em=4.5)]; w=WOOD((.16,.07,.03))
    for i in range(5): a=i*2.513; o=cyl(.32*math.cos(a),.32*math.sin(a),.20,.12,1.6,w,.02,20); o.rotation_euler=(1.25,0,a)
    for (x,y,h,r,k) in((0,.1,2.5,.62,0),(-.42,0,1.75,.40,0),(.45,.05,1.9,.42,0),(0,-.12,1.85,.42,1),(-.25,-.2,1.25,.27,1),(.28,-.2,1.35,.28,1),(0,-.32,1.15,.24,2)):
        pr=[(r*(math.sin(math.pi*min(1,t*1.0)**.55)*(1-.35*t)+.02),.25+h*t) for t in[q/22 for q in range(23)]]; n=28; v=[(x+q*math.cos(2*math.pi*i/n)+.16*r*math.sin(3.4*z),y+q*math.sin(2*math.pi*i/n),z) for q,z in pr for i in range(n)]; f=[(a*n+i,a*n+(i+1)%n,(a+1)*n+(i+1)%n,(a+1)*n+i) for a in range(22) for i in range(n)]; me=bpy.data.meshes.new('f'); me.from_pydata(v,[],f); o=bpy.data.objects.new('f',me); T.C.objects.link(o); fin(o,c[k])
def moonstars():
    g=mat((1,.70,.22),.3,.6,em=.35); q=[]
    for i in range(41): a=math.radians(50+260*i/40); q.append((1.25*math.cos(a),1.6+1.25*math.sin(a)))
    for i in range(41): a=math.radians(310-260*i/40); q.append((.42+.98*math.cos(a)*1.0,1.6+.975*math.sin(a)))
    prism(q,-.14,.14,g,.05)
    for x,z,r in((.95,2.25,.30),(1.45,1.45,.20),(.75,1.25,.15)): prism([((r if i%2==0 else r*.42)*math.sin(math.pi*i/5)+x,(r if i%2==0 else r*.42)*math.cos(math.pi*i/5)+z) for i in range(10)],-.07,.07,g,.015)
def sunny():
    g=mat((1,.55,.06),.35,em=.8); ball(0,0,1.6,.85,g)
    for i in range(12): a=math.pi*i/6; prism([(math.cos(a+d)*r,1.6+math.sin(a+d)*r) for d,r in((-.13,1.05),(.13,1.05),(0,1.55))],-.06,.06,g,.02)
def prayermat():
    g=mat((.02,.16,.11),.95,noise=.2,scale=30); c=mat((.72,.52,.22),.9); r=mat((.42,.05,.04),.95); box(0,0,.03,2.1,3.3,.06,r,.02); box(0,0,.045,1.86,3.05,.06,c,.01); box(0,0,.06,1.74,2.93,.06,g,.01)
    q=[(-.58,-1.05),(.58,-1.05),(.58,.35)]+[(.58*(1-t)**.62,.35+.85*t) for t in[i/12 for i in range(13)]]+[(-.58*(1-t)**.62,.35+.85*t) for t in[1-i/12 for i in range(1,13)]]
    for s,z,m in((1,.092,c),(.90,.098,g)): v=[(x*s,(y+.1)*s-.1,z) for x,y in q]; me=bpy.data.meshes.new('n'); me.from_pydata(v,[],[tuple(range(len(v)))]); o=bpy.data.objects.new('n',me); T.C.objects.link(o); fin(o,m,0,False)
    for s in(-1,1): [tube([(-1.0+.08*i,s*1.64,.04),(-1.0+.08*i,s*1.72,.03),(-1.0+.08*i,s*1.80,.02),(-1.0+.08*i+.01,s*1.88,.02)],.012,.012,c) for i in range(26)]
    b=mat((.40,.16,.05),.25); [ball(.95+.42*math.cos(a)*1.0-.35,-.75+.42*math.sin(a),.14,.052,b) for a in[2*math.pi*i/33 for i in range(33)]]
def tasbih():
    b=mat((.46,.17,.05),.18,noise=.3,scale=3); g=gold(); n=33
    for i in range(n): a=-hp+2*math.pi*(i+.5)/n; ball(1.25*math.cos(a),1.0*math.sin(a),.13,.125,b)
    ball(0,-1.12,.14,.10,g); lathe([(.03,0),(.10,.05),(.07,.40),(.02,.5)],g,(0,-1.2,.10)).rotation_euler=(hp,0,0); [tube([(0,-1.62,.10),(.03*(i-3),-1.85,.07),(.05*(i-3),-2.05,.04),(.065*(i-3),-2.25,.03)],.013,.013,mat((.02,.25,.16),.8)) for i in range(7)]
def shield():
    q=lambda s:[(-1.05*s,2.55),(0,2.55+.28*s),(1.05*s,2.55),(1.05*s,1.55),(.78*s,.85),(.36*s,.38+.1*(1-s)),(0,.12+.25*(1-s)),(-.36*s,.38+.1*(1-s)),(-.78*s,.85),(-1.05*s,1.55)]
    prism(q(1),-.10,.14,gold(.28),.05); prism([(x,z*.97+.045) for x,z in q(.86)],-.17,.0,mat(GRN,.35),.04); prism([(-.42,1.55),(-.27,1.70),(-.07,1.48),(.40,1.98),(.55,1.83),(-.07,1.18)],-.24,-.14,gold(.28),.02)
def crown():
    g=gold(.2); n=48; v=[];f=[]
    for i in range(n): a=2*math.pi*i/n; k=abs(((i/n*8)%1)-.5)*2; h=.72+.95*k; r=1.12; v+=[(r*math.cos(a),r*math.sin(a),.12),((r+.16)*math.cos(a),(r+.16)*math.sin(a),h)]
    f=[(2*i,2*((i+1)%n),2*((i+1)%n)+1,2*i+1) for i in range(n)]; me=bpy.data.meshes.new('c'); me.from_pydata(v,[],f); o=bpy.data.objects.new('c',me); T.C.objects.link(o); fin(o,g,0,False); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.07
    tor(0,0,.14,1.13,.09,g); tor(0,0,.50,1.18,.035,g); cs=[(.55,.02,.03),(.0,.28,.30),(.02,.22,.12)]
    for i in range(8): a=2*math.pi*i/8; ball(1.30*math.cos(a),1.30*math.sin(a),1.72,.10,g); ball(1.20*math.cos(a+.39),1.20*math.sin(a+.39),.33,.09,mat(cs[i%3],.08))
def bubble():  # words
    m=mat(GRN,.4); o=box(0,0,1.75,2.7,.42,1.6,m,.20); prism([(-.75,1.05),(-.15,1.05),(-.95,.35)],-.20,.20,m,.03)
    for i,w in enumerate((1.7,1.7,1.0)): box(-.85+w/2,-.22,2.12-i*.36,w,.04,.13,white(),.02)
def basket():
    w=mat((.52,.30,.12),.8,noise=.35,scale=18); n=40
    for k in range(9): z=.08+k*.105; r=.86+.045*k; o=tor(0,0,z,r,.058,w)
    for i in range(24): a=2*math.pi*i/24; tube([(.84*math.cos(a),.84*math.sin(a),.03),(1.0*math.cos(a),1.0*math.sin(a),.35),(1.12*math.cos(a),1.12*math.sin(a),.7),(1.22*math.cos(a),1.22*math.sin(a),1.0)],.035,.035,w)
    tube([(-1.18,0,.95),(-1.05,0,1.75),(0,0,2.25),(1.05,0,1.75),(1.18,0,.95)],.06,.06,w); cyl(0,0,.55,.95,.8,w,0); R=random.Random(5)
    for i in range(17): a=i*2.4; r=.24*math.sqrt(i); ball(r*math.cos(a),r*math.sin(a),1.08+.18*(1-r),.23,mat(((.62,.04,.03),(.80,.45,.05),(.25,.45,.08))[i%3],.3))
def trash():  # waste: food thrown away
    m=mat((.28,.30,.31),.4,.6); lathe([(.01,0),(.72,0),(.95,1.65),(1.02,1.70),(1.02,1.78),(.92,1.78),(.70,.08)],m)
    for i in range(16): a=2*math.pi*i/16; tube([(.745*math.cos(a),.745*math.sin(a),.12),(.80*math.cos(a),.80*math.sin(a),.6),(.87*math.cos(a),.87*math.sin(a),1.1),(.925*math.cos(a),.925*math.sin(a),1.6)],.03,.03,m)
    b=mat((.72,.38,.13),.6,noise=.3,scale=6); n=lambda x,y,z,r: rot(lathe([(.01,.08),(.28,.10),(.42,.20),(.55,.18),(.58,.08),(.45,0),(.01,0)],b,(x,y,z)),r)
    n(-.25,-.05,1.75,(.9,.3,0)); n(.35,.1,1.85,(-.5,.5,1)); n(.05,-.35,1.70,(1.2,-.3,2)); ball(.55,-.35,1.80,.20,mat((.62,.04,.03),.3)); g=gold(.24)
    for x,y,z,a in((1.35,-.5,.04,0),(1.6,.1,.04,0),(-1.35,-.55,.04,0)): cyl(x,y,z,.24,.06,g,.01)
def bird():  # qush (owner 2026-12-29: birds were shown as money): a sparrow on a branch
    br=WOOD((.26,.13,.05)); tube([(-1.7,0,.45),(-.6,0,.52),(.5,0,.48),(1.6,0,.62)],.10,.07,br); leaf((1.25,0,.60),.6,.62,.32,mat((.10,.40,.07),.4),.4)
    body=mat((.42,.22,.09),.7,noise=.3,scale=7); bel=mat((.93,.84,.66),.8); dk=mat((.24,.12,.05),.65,noise=.35,scale=9); cap=mat((.33,.17,.07),.7)
    ball(0,0,1.18,.62,body,1.25,.85,.92); ball(.18,-.14,1.02,.46,bel,1.1,.72,.82); ball(.74,0,1.68,.40,cap)
    ball(.82,-.12,1.58,.30,bel,1,.9,.8)
    for y in(-.30,.30): ball(.95,y,1.80,.075,black(.15))
    o=lathe([(.01,0),(.12,0),(.01,.34)],mat((.95,.62,.12),.35),(1.10,0,1.66)); rot(o,(0,hp,0))
    for s in(-1,1): ball(-.12,s*.50,1.28,.48,dk,1.35,.22,.62)
    prism([(-.62,1.30),(-1.62,1.68),(-1.70,1.42),(-.70,1.06)],-.20,.20,dk,.03)
    for y in(-.18,.18): tube([(.08,y,.62),(.08,y,.50),(.16,y,.48)],.035,.03,mat((.40,.26,.14),.6))
def snow():  # qor: deep snow on the ground and snowflakes falling (blue-white, so it shows on the white screen)
    s=mat((.74,.84,.96),.5,noise=.10,scale=5); ice=mat((.30,.56,.92),.25,em=.15)
    lathe([(.01,.62),(.9,.58),(1.6,.36),(2.05,.12),(2.15,0),(.01,0)],s)
    for x,y,r in((-1.05,-.55,.55),(.95,-.35,.48),(.15,.65,.62)): ball(x,y,.42,r,s,1,1,.55)
    w=WOOD((.26,.13,.05)); tube([(.35,0,.5),(.40,0,1.35),(.58,0,2.05)],.07,.04,w); tube([(.40,0,1.30),(.80,0,1.70)],.04,.025,w)
    ball(.58,0,2.06,.10,s); ball(.80,0,1.72,.08,s)
    R=random.Random(11)
    for i in range(14):
        x,z=R.uniform(-1.9,1.9),R.uniform(1.15,3.25); y=R.uniform(-.6,.6); L=R.uniform(.24,.40); a0=R.uniform(0,1)
        for k in range(3): o=box(x,y,z,L,.035,.04,ice,.01); o.rotation_euler=(0,a0+k*math.pi/3,0)
def question():
    g=gold(.25); tube([(-.72,0,2.15),(-.62,0,2.75),(0,0,3.05),(.72,0,2.75),(.68,0,2.05),(.10,0,1.65),(0,0,1.30),(0,0,.95)],.20,.20,g); ball(0,0,.30,.27,g)
def medicine():
    g=mat((.50,.22,.05),.12); lathe([(.01,0),(.60,0),(.66,.06),(.66,1.25),(.50,1.45),(.40,1.50),(.01,1.5)],g); lathe([(.46,1.48),(.46,1.86),(.42,1.90),(.01,1.90)],white(.5)); lathe([(.668,.30),(.675,.30),(.675,1.05),(.668,1.05)],white(.7)); r=mat(GRN,.4); lathe([(.676,.42),(.684,.42),(.684,.58),(.676,.58)],r); lathe([(.676,.74),(.684,.74),(.684,.80),(.676,.80)],r)
    for x,y,a in((1.15,-.4,.4),(1.35,.25,1.5),(-1.1,-.6,2.2)):
        o=ball(x,y,.16,.16,mat((.70,.05,.04),.2),1.9,1,1); o.rotation_euler=(0,0,a)
def sieve():
    w=WOOD((.46,.22,.09)); m=mat((.45,.46,.47),.4,.8); lathe([(1.25,.55),(1.25,.98),(1.17,.98),(1.17,.55)],w,n=96); 
    for i in range(25):
        x=-1.15+2.3*i/24; l=2*math.sqrt(max(0.001,1.18**2-x*x)); o=cyl(x,0,.60,.010,l,m,0,8); o.rotation_euler=(hp,0,0); o=cyl(0,x,.60,.010,l,m,0,8); o.rotation_euler=(0,hp,0)
    g=gold(.24); R=random.Random(7); [rot(cyl(R.uniform(-.75,.75),R.uniform(-.75,.75),.67+i*.004,.20,.055,g,.01),(R.uniform(-.15,.15),R.uniform(-.15,.15),0)) for i in range(16)]; [cyl(R.uniform(-.8,.8),R.uniform(-.8,.6),.03+.002*i,.20,.055,g,.01) for i in range(8)]
def mirror():
    g=gold(.28); o=tor(0,0,1.75,1.12,.11,g,(hp,0,0)); o.scale=(.82,1.12,1); o=cyl(0,.02,1.75,1.10,.05,mat((.75,.82,.85),.03,1),0,96); o.rotation_euler=(hp,0,0); o.scale=(.82,1.12,1); lathe([(.70,0),(.70,.08),(.2,.16),(.08,.30),(.07,.52)],g)
T.CAM.update({'plov':((0,-9.5,6.4),(0,0,.40),78),'prayermat':((-1.8,-9,8.2),(0,0,0),74),'tasbih':((0,-7,9),(0,-.45,0),82),'spoon':((-4,-8,6.5),(0,.2,.15),84),'chain':((-1.5,-10.5,5),(.2,0,.5),78),'money':((-3.2,-10,5.2),(0,-.1,.65),82),'gift':((-4,-10.5,4.6),(0,0,1.05),74),'ship':((-3.6,-11.5,4.6),(0,0,1.45),62),
 'dooropen':((-2.2,-12.5,3.2),(0,0,1.6),64),'doorclosed':((-2.2,-12.5,3.2),(0,0,1.6),64),'bank':((-4.2,-11,3.9),(0,0,1.25),70),'cradle':((-4.4,-10.5,4.2),(0,0,.85),74),'crown':((0,-11,4.4),(0,0,.85),84),'sieve':((-1.5,-9.5,6.2),(0,0,.55),84),'heart':((-3.6,-11,2.4),(0,0,1.55),78),'shield':((-3.2,-11,2.4),(0,0,1.45),74),
 'clock':((-3,-11,2.5),(0,0,1.5),70),'phone':((-3.2,-11,2.6),(0,0,1.5),72),'wheel':((-4.5,-11,3.2),(0,0,1.45),70),'briefcase':((-3.6,-11,3.4),(0,0,1.0),80),'basket':((0,-10.5,4.6),(0,0,1.05),78),'honey':((-1.2,-11,3.8),(.45,-.1,.75),82),'teapot':((-1.0,-11,3.6),(-.1,-.2,.75),82),'bubble':((-3,-11,2.4),(0,0,1.5),80),'lock':((-3,-11,2.8),(0,0,1.25),76),'key':((-3,-11,3),(.15,0,.85),82),'mirror':((-2.6,-11.5,2.4),(0,0,1.45),68),'shovel':((-2,-12.5,2.8),(0,0,1.65),66)})
if __name__=='__main__':
    os.makedirs(sys.argv[1],exist_ok=True)
    for n in [x for x in sys.argv[2:] if x!='draft']:
        if n in globals() and not hasattr(T,n): setattr(T,n,globals()[n])
        try: T.shoot(n,sys.argv[1],'draft' in sys.argv); print('DONE',n,flush=True)
        except Exception as e: print('ERR',n,repr(e),flush=True)
