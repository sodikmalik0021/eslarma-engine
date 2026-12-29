"""3D objects for the reels: transparent pictures rendered by Blender (bpy). No AI, no tokens.  python3 obj.py OUTDIR name name ... [draft]"""
import bpy,math,random,sys,os
from mathutils import Vector
S=C=None
def mat(c,r=.55,m=0,tr=0,em=0,noise=0,scale=6,stretch=(1,1,1)):
    M=bpy.data.materials.new('m'); M.use_nodes=True; N=M.node_tree; b=N.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value=(*c,1); b.inputs['Roughness'].default_value=r; b.inputs['Metallic'].default_value=m; b.inputs['Transmission Weight'].default_value=tr
    if tr: b.inputs['IOR'].default_value=1.45
    if tr:  # light passes through the glass, so the sand inside is not black
        L=N.links; mx=N.nodes.new('ShaderNodeMixShader'); lp=N.nodes.new('ShaderNodeLightPath'); tp=N.nodes.new('ShaderNodeBsdfTransparent'); mm=N.nodes.new('ShaderNodeMath'); mm.operation='MAXIMUM'
        L.new(lp.outputs['Is Shadow Ray'],mm.inputs[0]); L.new(lp.outputs['Is Diffuse Ray'],mm.inputs[1]); L.new(mm.outputs[0],mx.inputs[0]); L.new(b.outputs[0],mx.inputs[1]); L.new(tp.outputs[0],mx.inputs[2]); L.new(mx.outputs[0],N.nodes['Material Output'].inputs[0])
    if em: b.inputs['Emission Color'].default_value=(*c,1); b.inputs['Emission Strength'].default_value=em
    if noise:
        L=N.links; co=N.nodes.new('ShaderNodeTexCoord'); mp=N.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=stretch; t=N.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value=scale; t.inputs['Detail'].default_value=8
        rp=N.nodes.new('ShaderNodeValToRGB'); rp.color_ramp.elements[0].position=.32; rp.color_ramp.elements[1].position=.7; k=1-noise; rp.color_ramp.elements[0].color=(c[0]*k,c[1]*k,c[2]*k,1); rp.color_ramp.elements[1].color=(*c,1)
        L.new(co.outputs['Object'],mp.inputs[0]); L.new(mp.outputs[0],t.inputs['Vector']); L.new(t.outputs[0],rp.inputs[0]); L.new(rp.outputs[0],b.inputs['Base Color'])
        bp=N.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value=.25; L.new(t.outputs[0],bp.inputs['Height']); L.new(bp.outputs[0],b.inputs['Normal'])
    return M
def fin(o,m,bev=0,sm=True):
    o.data.materials.append(m)
    if bev: b=o.modifiers.new('b','BEVEL'); b.width=bev; b.segments=4; b.limit_method='ANGLE'
    if sm:
        for p in o.data.polygons: p.use_smooth=True
    return o
def box(x,y,z,sx,sy,sz,m,bev=.02):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z)); o=bpy.context.object; o.scale=(sx,sy,sz); bpy.ops.object.transform_apply(location=False,rotation=False,scale=True); return fin(o,m,bev,False)
def cyl(x,y,z,r,h,m,bev=.02,v=64):
    bpy.ops.mesh.primitive_cylinder_add(vertices=v,radius=r,depth=h,location=(x,y,z)); return fin(bpy.context.object,m,bev)
def lathe(pr,m,loc=(0,0,0),n=72,cap=False):
    v=[(r*math.cos(2*math.pi*i/n),r*math.sin(2*math.pi*i/n),z) for r,z in pr for i in range(n)]
    f=[(a*n+i,a*n+(i+1)%n,(a+1)*n+(i+1)%n,(a+1)*n+i) for a in range(len(pr)-1) for i in range(n)]
    if cap: f+=[tuple(range(n))[::-1],tuple(range((len(pr)-1)*n,len(pr)*n))]
    me=bpy.data.meshes.new('l'); me.from_pydata(v,[],f); o=bpy.data.objects.new('l',me); o.location=loc; C.objects.link(o); return fin(o,m)
def tube(pts,r0,r1,m):
    c=bpy.data.curves.new('t','CURVE'); c.dimensions='3D'; c.bevel_depth=1; c.bevel_resolution=4; sp=c.splines.new('NURBS'); sp.points.add(len(pts)-1); sp.use_endpoint_u=True; sp.order_u=4
    for i,(p,q) in enumerate(zip(sp.points,pts)): p.co=(*q,1); p.radius=r0+(r1-r0)*i/(len(pts)-1)
    o=bpy.data.objects.new('t',c); C.objects.link(o); c.materials.append(m)
def leaf(base,yaw,l,w,m,lift=.6):
    n=14; v=[]; f=[]
    for i in range(n+1):
        t=i/n; h=w*math.sin(math.pi*t**.8)*.5; x=l*t; z=lift*l*(t-.55*t*t); v+=[(x,-h,z+h*.35),(x,0,z),(x,h,z+h*.35)]
        if i<n: a=i*3; f+=[(a,a+3,a+4,a+1),(a+1,a+4,a+5,a+2)]
    me=bpy.data.meshes.new('f'); me.from_pydata(v,[],f); o=bpy.data.objects.new('f',me); o.location=base; o.rotation_euler=(0,0,yaw); C.objects.link(o); fin(o,m)
    s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.018; s=o.modifiers.new('u','SUBSURF'); s.levels=s.render_levels=2
def world(c,s): W=bpy.data.worlds.new('w'); S.world=W; W.use_nodes=True; b=W.node_tree.nodes['Background']; b.inputs[0].default_value=(*c,1); b.inputs[1].default_value=s
def aim(o,to): o.rotation_euler=(Vector(to)-o.location).to_track_quat('-Z','Y').to_euler()
def area(l,s,e,c,to): d=bpy.data.lights.new('a','AREA'); d.size=s; d.energy=e; d.color=c; o=bpy.data.objects.new('a',d); o.location=l; aim(o,to); C.objects.link(o)
def sun(frm,to,e,c,ang=1.2): d=bpy.data.lights.new('s','SUN'); d.energy=e; d.color=c; d.angle=math.radians(ang); o=bpy.data.objects.new('s',d); o.location=frm; aim(o,to); C.objects.link(o)
def cam(l,to,lens=60,f=0):
    d=bpy.data.cameras.new('c'); d.lens=lens; o=bpy.data.objects.new('c',d); o.location=l; aim(o,to); C.objects.link(o); S.camera=o
    if f: d.dof.use_dof=True; d.dof.focus_distance=(Vector(to)-Vector(l)).length; d.dof.aperture_fstop=f
WOOD=lambda c=(.46,.22,.09):mat(c,.42,noise=.55,scale=3,stretch=(1,8,8)); GR,GR2=(.10,.42,.13),(.22,.58,.16)

PAL=dict(W=(.80,.79,.77),K=(.035,.036,.04),D=(.22,.22,.23),AU=(.83,.52,.13))
white=lambda r=.5:mat(PAL['W'],r); black=lambda r=.3:mat(PAL['K'],r); grey=lambda:mat(PAL['D'],.5); gold=lambda r=.22:mat(PAL['AU'],r,1)
def ball(x,y,z,r,m,sx=1,sy=1,sz=1): bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=r,location=(x,y,z)); o=bpy.context.object; o.scale=(sx,sy,sz); return fin(o,m)
def tor(x,y,z,R,r,m,rot=(0,0,0)): bpy.ops.mesh.primitive_torus_add(major_radius=R,minor_radius=r,major_segments=72,minor_segments=18,location=(x,y,z),rotation=rot); return fin(bpy.context.object,m)
def prism(pts,y0,y1,m,bev=.03):  # a side view (x,z) pushed along y
    n=len(pts); v=[(x,y0,z) for x,z in pts]+[(x,y1,z) for x,z in pts]; f=[tuple(range(n)),tuple(range(n,2*n))[::-1]]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in range(n)]
    me=bpy.data.meshes.new('p'); me.from_pydata(v,[],f); me.update(); o=bpy.data.objects.new('p',me); C.objects.link(o); bpy.context.view_layer.objects.active=o; o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT'); o.select_set(False); return fin(o,m,bev,False)
def rot(o,a): o.rotation_euler=a; return o
def pot(s=1): lathe([(.01,0),(.42*s,0),(.47*s,.05),(.60*s,.78*s),(.68*s,.80*s),(.68*s,.95*s),(.60*s,.95*s),(.58*s,.86*s)],mat((.56,.20,.09),.75,noise=.2,scale=7)); lathe([(.59*s,.84*s),(.3*s,.90*s),(.01,.91*s)],mat((.07,.035,.018),1,noise=.6,scale=30))
def plant(h,pairs,l):
    st=mat(GR2,.5); tube([(0,0,.8),(.03,0,.8+h*.35),(-.03,0,.8+h*.7),(0,0,.8+h)],.045+.012*pairs,.022,st)
    for i in range(pairs):
        z=.8+h*(.42+.58*(i+1)/pairs) if pairs>1 else .8+h; k=1-.12*i; a=.25+i*1.25
        for q in(0,math.pi): leaf((0,0,z-.03),a+q-.3,l*k,l*.58*k,mat(GR if i%2 else GR2,.42),.95)
def sprout1(): pot(); plant(.55,1,.55)
def sprout2(): pot(); plant(1.15,3,.70)
def sprout3(): pot(); plant(2.0,6,.86)
def tree():
    R=random.Random(3); bk=mat((.20,.115,.06),.85,noise=.45,scale=6,stretch=(6,6,1)); ends=[]
    def br(p,d,l,r,k):
        pts=[p]; 
        for _ in range(4): d=(d+Vector((R.uniform(-.16,.16),R.uniform(-.16,.16),R.uniform(-.02,.12)))).normalized(); p=p+d*l/4; pts.append(p)
        tube([tuple(q) for q in pts],r,r*.62,bk)
        if k==0: ends.append(p); return
        if k<2: ends.append(p)
        for i in range(3): a=2*math.pi*i/3+R.uniform(0,2); br(p,(d*.75+Vector((math.cos(a),math.sin(a),.25))*.72).normalized(),l*.74,r*.6,k-1)
    br(Vector((0,0,0)),Vector((0,0,1)),1.25,.20,3)
    for i in range(7): a=2*math.pi*i/7; tube([(.08*math.cos(a),.08*math.sin(a),.35),(.24*math.cos(a),.24*math.sin(a),.08),(.62*math.cos(a+.2),.62*math.sin(a+.2),-.02)],.10,.03,bk)
    ms=[mat(c,.6) for c in((.075,.30,.09),(.12,.40,.12),(.20,.50,.15))]; me=[]
    for m in ms:
        v=[(0,0,0),(.055,.035,.012),(.13,0,.0),(.055,-.035,.012)]; q=bpy.data.meshes.new('lf'); q.from_pydata(v,[],[(0,1,2),(0,2,3)]); q.materials.append(m); me.append(q)
    for e in ends:
        for _ in range(95 if len(ends)<60 else 62):
            d=Vector((R.gauss(0,1),R.gauss(0,1),R.gauss(0,1))).normalized()*(.44*R.random()**.45); o=bpy.data.objects.new('f',me[min(2,int(R.random()*2+(d.z>.1)))]); o.location=e+d; o.rotation_euler=(R.uniform(-1,1),R.uniform(-1,1),R.uniform(0,6.3)); s=R.uniform(.9,1.6); o.scale=(s,s,s); C.objects.link(o)
def cloth(x0,x1,y0,y1,z,m,amp,seed=1,drop=0):
    n=70; R=random.Random(seed); ph=[(R.uniform(3,9),R.uniform(-5,5),R.uniform(0,6),R.uniform(.4,1)) for _ in range(7)]; v=[];f=[]
    for i in range(n+1):
        for j in range(n+1):
            x=x0+(x1-x0)*i/n; y=y0+(y1-y0)*j/n; h=sum(a*math.sin(p*x+q*y+r) for p,q,r,a in ph)*amp; e=max(0,abs(y-(y0+y1)/2)/((y1-y0)/2)-.82)/.18; v.append((x,y*(1-.06*e*e),z+h-drop*e*e))
            if i<n and j<n: k=i*(n+1)+j; f.append((k,k+n+1,k+n+2,k+1))
    me=bpy.data.meshes.new('c'); me.from_pydata(v,[],f); o=bpy.data.objects.new('c',me); C.objects.link(o); fin(o,m); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.05
def bed():
    w=WOOD((.34,.15,.06)); box(0,0,.42,3.3,1.75,.20,w,.04); box(-1.62,0,.95,.12,1.85,1.5,w,.05); box(1.62,0,.55,.10,1.80,.62,w,.04)
    for x in(-1.55,1.55):
        for y in(-.78,.78): box(x,y,.17,.12,.12,.34,w,.02)
    box(0,0,.66,3.12,1.66,.30,white(.8),.12)
    for y in(-.40,.40): o=ball(-1.18,y,.90,.40,mat((.86,.85,.83),.9),.72,.88,.34)
    cloth(-.72,1.56,-.93,.93,.90,mat((.055,.22,.16),.85),.012,2,.42); cloth(-.78,-.42,-.94,.94,.945,mat((.86,.85,.83),.9),.010,5,.42)
def bread():  # non
    m=mat((.72,.38,.13),.55,noise=.35,scale=5); lathe([(.01,.10),(.30,.10),(.52,.13),(.66,.26),(.86,.34),(1.05,.30),(1.15,.17),(1.08,.04),(.9,0),(.01,0)],m); R=random.Random(2)
    for k in range(3):
        for i in range(6+k*7): a=2*math.pi*i/(6+k*7); r=.10+k*.16; ball(r*math.cos(a),r*math.sin(a),.115+.02*k*(k>1),.018,mat((.28,.12,.04),.8))
    for _ in range(120): a=R.uniform(0,6.28); r=R.uniform(.66,1.04); o=ball(r*math.cos(a),r*math.sin(a),.262+.08*math.sin((r-.62)/.45*math.pi),.02,mat((.93,.84,.62),.6),1.7,1,.6); o.rotation_euler=(0,0,R.uniform(0,3))
def jug():  # a glazed jug and a bowl
    g=mat((.0,.26,.30),.16,noise=.3,scale=5); cl=mat((.60,.30,.14),.8,noise=.2,scale=8); au=gold()
    lathe([(.01,0),(.40,0),(.44,.05),(.66,.45),(.72,.78),(.62,1.10),(.36,1.38),(.28,1.55),(.30,1.74),(.40,1.86),(.37,1.86),(.26,1.72),(.24,1.5)],g); lathe([(.40,0),(.445,.05),(.565,.27),(.56,.27)],cl); tor(0,0,1.44,.325,.022,au); tor(0,0,1.86,.385,.018,au)
    tube([(.34,0,1.74),(.66,0,1.78),(.90,0,1.45),(.86,0,1.10),(.62,0,.92)],.055,.055,g)
    lathe([(.01,.04),(.20,.0),(.22,.06),(.40,.24),(.46,.42),(.44,.42),(.37,.25),(.18,.09),(.01,.08)],g,(-1.0,-.45,0)); tor(-1.0,-.45,.42,.45,.014,au); cyl(-1.0,-.45,.31,.40,.02,mat((.42,.70,.85),.05),0)
def ground(rx,ry,z=.16,m=None):  # a rounded piece of land: every thing stands in the same small world
    o=box(0,0,-z/2+.0,rx*2,ry*2,z,mat((.22,.11,.05),.95,noise=.5,scale=5),.07); o.location.z=z/2; g=box(0,0,z+.03,rx*2+.05,ry*2+.05,.10,m or mat((.10,.27,.05),.95,noise=.45,scale=9),.05); return z+.08
def grass(rx,ry,z,n,free,seed=1):
    R=random.Random(seed); ms=[mat(c,.7) for c in((.09,.30,.05),(.16,.40,.07),(.24,.46,.09))]; me=[]
    for m in ms:
        q=bpy.data.meshes.new('gr'); v=[];f=[]
        for k in range(5): a=k*1.3; x,y=.025*math.cos(a),.025*math.sin(a); w=.010; i=len(v); v+=[(x-w,y,0),(x+w,y,0),(x*2.6,y*2.6,.10+.02*(k%3))]; f.append((i,i+1,i+2))
        q.from_pydata(v,[],f); q.materials.append(m); me.append(q)
    for _ in range(n):
        x=R.uniform(-rx,rx)*.985; y=R.uniform(-ry,ry)*.985
        if not free(x,y): continue
        o=bpy.data.objects.new('g',R.choice(me)); o.location=(x,y,z-.005); o.rotation_euler=(0,0,R.uniform(0,6)); q=R.uniform(.6,1.15); o.scale=(q,q,q); C.objects.link(o)
def bush(x,y,z,r,seed=1,fl=None):
    R=random.Random(seed); ms=[mat(c,.6) for c in((.05,.20,.04),(.09,.30,.06),(.16,.40,.09))]; me=[]
    for m in ms: q=bpy.data.meshes.new('l'); q.from_pydata([(0,0,0),(.05,.03,.015),(.115,0,0),(.05,-.03,.015)],[],[(0,1,2),(0,2,3)]); q.materials.append(m); me.append(q)
    for _ in range(int(900*r)):
        d=Vector((R.gauss(0,1),R.gauss(0,1),R.gauss(0,1))).normalized()*r*(.72+.3*R.random())
        if d.z<-r*.8: continue
        o=bpy.data.objects.new('b',me[0 if d.z<0 else R.choice((1,1,2))]); o.location=(x+d.x,y+d.y,z+r*.8+d.z); o.rotation_euler=(R.uniform(-1,1),R.uniform(-1,1),R.uniform(0,6)); k=R.uniform(.8,1.4); o.scale=(k,k,k); C.objects.link(o)
        if fl and d.z>-.1 and R.random()<.05: ball(x+d.x*1.06,y+d.y*1.06,z+r*.8+d.z*1.06,.035,fl)
def house():  # an Uzbek yard: clay walls, carved door, terrace on wooden columns, clay tiles
    z=ground(1.95,1.65); pl=mat((.76,.60,.40),.92,noise=.16,scale=5); w=WOOD((.30,.13,.05)); tl=[mat(c,.75,noise=.2,scale=8) for c in((.50,.13,.05),(.58,.17,.07),(.42,.10,.04))]; tq=mat((.02,.27,.27),.45); lit=mat((1,.62,.22),.4,em=2.2); br=mat((.45,.20,.11),.9,noise=.3,scale=12)
    box(0,.35,z+.62,2.5,1.5,1.24,pl,.02); box(0,.35,z+.06,2.58,1.58,.12,br,.02)
    def gable(x0): prism([(-.62,z+1.22),(1.32,z+1.22),(.35,z+1.98)],x0,x0+.05,pl,0)
    me=bpy.data.meshes.new('g'); v=[(x,y,h) for x in(-1.22,1.22) for y,h in((-.40,z+1.22),(1.10,z+1.22),(.35,z+1.92))]; me.from_pydata(v,[],[(0,1,2),(3,5,4),(0,2,5,3),(1,4,5,2),(0,3,4,1)]); o=bpy.data.objects.new('g',me); C.objects.link(o); fin(o,pl,0,False)
    R=random.Random(3)
    for side in(-1,1):  # rows of half-round tiles
        L=1.42 if side<0 else 1.12; an=math.radians(43 if side>0 else 34); 
        for i in range(27):
            x=-1.43+i*.11
            for k in range(7):
                t=(k+.5)/7*L; y=.35+side*math.cos(an)*t; h=z+2.03-math.sin(an)*t; bpy.ops.mesh.primitive_cylinder_add(vertices=20,radius=.066,depth=L/7*1.18,location=(x,y,h)); o=bpy.context.object; o.rotation_euler=(side*(math.pi/2-an)+(0 if side>0 else math.pi)+math.radians(2)*side,0,0) if False else ((math.pi/2+an) if side<0 else (math.pi/2-an),0,0); fin(o,R.choice(tl))
    for i in range(14): o=cyl(-1.40+i*.215,.35,z+2.06,.085,.24,R.choice(tl),.01,24); o.rotation_euler=(0,math.pi/2,0)
    for x in(-1.15,-.40,.40,1.15):  # terrace columns
        lathe([(.075,z),(.075,z+.10),(.045,z+.14),(.06,z+.34),(.035,z+.44),(.032,z+.95),(.05,z+1.0),(.075,z+1.06)],w,(x,-.74,0),28,True); box(x,-.74,z+1.09,.26,.09,.06,w,.02)
    box(0,-.74,z+1.15,2.62,.10,.09,w,.02); box(0,-.60,z+.05,2.6,.55,.10,WOOD((.42,.20,.09)),.02)
    box(0,-.42,z+.50,.50,.06,.86,tq,.02); box(0,-.44,z+.50,.60,.04,.94,w,.02)
    for a in(-.125,.125):
        box(a,-.47,z+.50,.22,.04,.82,tq,.02)
        for h in(.24,.50,.76): box(a,-.495,z+h,.13,.02,.17,w,.015); ball(a,-.51,z+h,.022,gold())
    for x in(-.78,.78):
        box(x,-.42,z+.66,.50,.04,.56,w,.02); box(x,-.445,z+.66,.40,.02,.46,lit,0); box(x,-.46,z+.66,.025,.02,.46,w,0); box(x,-.46,z+.74,.40,.02,.025,w,0); box(x,-.47,z+.36,.56,.09,.04,w,.01)
    for k in range(9): box(R.uniform(-.05,.05),-.98-k*.075,z+.012,.44+R.uniform(-.05,.05),.065,.03,br,.01)
    bush(-1.55,-1.15,z,.26,1,mat((.75,.03,.05),.5)); bush(1.55,-1.12,z,.24,2,mat((.9,.62,.05),.5)); bush(1.05,-1.28,z,.15,4); bush(-1.02,-1.32,z,.14,5)
    grass(1.95,1.65,z,1700,lambda x,y: not(abs(x)<1.33 and y>-.9) and not(abs(x)<.28 and y<-.85))
def mosque():
    z=ground(1.95,1.70); st=mat((.80,.70,.52),.85,noise=.12,scale=6); tq=mat((.0,.30,.33),.28,noise=.18,scale=14); tq2=mat((.01,.16,.30),.35); au=gold(.22); w=WOOD((.28,.12,.05)); lit=mat((1,.62,.22),.4,em=2.4); pv=mat((.70,.62,.50),.9,noise=.2,scale=10)
    box(0,.35,z+.03,3.0,2.1,.08,pv,.02); box(0,-1.15,z+.02,.8,1.1,.05,pv,.01); box(0,.45,z+.62,2.0,1.5,1.14,st,.02); box(0,.45,z+1.21,2.1,1.6,.08,tq,.02)
    lathe([(.66,z+1.24),(.66,z+1.52),(.70,z+1.54),(.70,z+1.60)],st,(0,.45,0),64); lathe([(.665,z+1.36),(.672,z+1.36),(.672,z+1.46),(.665,z+1.46)],tq2,(0,.45,0),64)
    n=64; pr=[(.68,1.60),(.76,1.72),(.79,1.86),(.76,2.02),(.66,2.20),(.50,2.36),(.30,2.50),(.12,2.60),(.03,2.68)]
    v=[];f=[]
    for r,h in pr:
        for i in range(n*2): a=math.pi*i/n; q=r*(1+.028*abs(math.sin(a*12))); v.append((q*math.cos(a),q*math.sin(a)+.45,z+h))
    N=n*2; f=[(k*N+i,k*N+(i+1)%N,(k+1)*N+(i+1)%N,(k+1)*N+i) for k in range(len(pr)-1) for i in range(N)]
    me=bpy.data.meshes.new('d'); me.from_pydata(v,[],f); o=bpy.data.objects.new('d',me); C.objects.link(o); fin(o,tq); u=o.modifiers.new('u','SUBSURF'); u.levels=u.render_levels=1
    def moon(x,y,h,k=1):
        tube([(x,y,h),(x,y,h+.08*k),(x,y,h+.16*k),(x,y,h+.22*k)],.014*k,.012*k,au); ball(x,y,h+.10*k,.035*k,au); q=[]
        for i in range(25): a=math.radians(130+280*i/24); q.append((x+.085*k*math.cos(a+math.pi*.0-math.radians(0)),h+.31*k+.085*k*math.sin(a)))
        for i in range(25): a=math.radians(410-280*i/24); q.append((x+.022*k+.072*k*math.cos(a)*.95,h+.325*k+.070*k*math.sin(a)))
        prism(q,y-.012,y+.012,au,0)
    moon(0,.45,z+2.64)
    def arch(cx,y,wd,h0,hh,m,d=.03):
        q=[(cx-wd,h0),(cx+wd,h0)]+[(cx+wd*(1-t**1.0)**.62,h0+hh*(.58+.42*t)) for t in[i/14 for i in range(15)]]+[(cx-wd*(1-t)**.62,h0+hh*(.58+.42*t)) for t in[1-i/14 for i in range(1,15)]]; prism(q,y-d,y+d,m,0)
    box(0,-.40,z+.80,1.02,.30,1.50,st,.02); box(0,-.555,z+.80,.92,.02,1.40,tq2,.01); arch(0,-.575,.34,z+.06,1.16,st,.02); arch(0,-.60,.28,z+.06,1.06,lit,.015); arch(0,-.63,.20,z+.06,.78,w,.02); box(0,-.66,z+.42,.012,.02,.72,au,0)
    R=random.Random(1)
    for i in range(12):
        for sx in(-1,1): o=box(sx*.41,-.575,z+.16+i*.112,.055,.02,.055,au if i%2 else tq,.005); o.rotation_euler=(0,math.pi/4,0)
    for x in(-.76,.76): arch(x,-.31,.15,z+.28,.70,tq2,.02); arch(x,-.335,.11,z+.32,.60,lit,.015)
    for sx in(-1,1):
        x=sx*1.42; y=-.30; lathe([(.19,z),(.19,z+.14),(.155,z+.18),(.115,z+1.92),(.17,z+2.0),(.17,z+2.08),(.0,z+2.08)],st,(x,y,0),40); 
        for h in(.55,.95,1.35,1.72): r=.155-.04*(h-.18)/1.74; lathe([(r+.002,z+h),(r+.010,z+h),(r+.008,z+h+.09),(r,z+h+.09)],tq,(x,y,0),40)
        for i in range(8): a=2*math.pi*i/8; cyl(x+.13*math.cos(a),y+.13*math.sin(a),z+2.20,.014,.24,st,0,12)
        lathe([(.17,z+2.32),(.18,z+2.36),(.17,z+2.42),(.10,z+2.56),(.02,z+2.66)],tq,(x,y,0),40); moon(x,y,z+2.64,.62)
    for i,(x,y,k) in enumerate(((-1.72,1.25,1.1),(1.72,1.25,1.0),(-1.75,.45,.75),(1.78,.5,.8))): lathe([(.05*k,z),(.17*k,z+.16*k),(.19*k,z+.5*k),(.12*k,z+1.0*k),(.01,z+1.42*k)],mat((.035,.18,.06),.9,noise=.5,scale=16),(x,y,0),24,True)
    bush(-.85,-1.30,z,.17,1,mat((.75,.03,.05),.5)); bush(.85,-1.30,z,.17,2,mat((.75,.03,.05),.5))
    grass(1.95,1.70,z,1700,lambda x,y: not(abs(x)<1.53 and y>-.72) and not(abs(x)<.42))
def car():
    P=mat((.012,.085,.055),.20,.55); P.node_tree.nodes['Principled BSDF'].inputs['Coat Weight'].default_value=1; K=black(.12); T=mat((.02,.02,.02),.8); L=1.95; W2=.80
    side=[(-1.98,.44),(-2.03,.70),(-1.98,.93),(-1.78,1.05),(-1.22,1.10),(-.66,1.60),(-.30,1.70),(.42,1.69),(.78,1.58),(1.30,1.15),(1.86,1.02),(2.02,.86),(2.04,.60),(1.98,.40)]
    # rounded skin: the side line repeated over y, narrower at the top and at the sides
    def pr(t): return side
    n=26; q=[]
    bez=[]
    for i in range(len(side)-1):
        p0,p1,p2,p3=side[max(0,i-1)],side[i],side[i+1],side[min(len(side)-1,i+2)]
        for t in[k/6 for k in range(6)]: bez.append(tuple(.5*(2*p1[c]+(p2[c]-p0[c])*t+(2*p0[c]-5*p1[c]+4*p2[c]-p3[c])*t*t+(3*p1[c]-p0[c]-3*p2[c]+p3[c])*t**3) for c in(0,1)))
    bez.append(side[-1]); bez+=[(1.98,.30),(-1.98,.30)]; m=len(bez); v=[];f=[]
    for j in range(n+1):
        u=-1+2*j/n; 
        for x,z in bez:
            taper=1-.20*max(0,(z-1.02)/.68)**1.0-.07*(abs(x)/2.03)**4; k=abs(u); rnd=(1-k**9)
            v.append((x*(1-.035*k**6),u*W2*taper,(z-.72)*(1-.055*k**7)+.72))
        if j<n: f+=[(j*m+i,j*m+(i+1)%m,(j+1)*m+(i+1)%m,(j+1)*m+i) for i in range(m)]
    f+=[tuple(range(m))[::-1],tuple(range(n*m,(n+1)*m))]; me=bpy.data.meshes.new('car'); me.from_pydata(v,[],f); o=bpy.data.objects.new('car',me); C.objects.link(o); bpy.context.view_layer.objects.active=o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT'); o.select_set(False); fin(o,P,.05)
    for x in(-1.24,1.24):  # wheel arches cut out
        bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.44,depth=3,location=(x,0,.38),rotation=(math.pi/2,0,0)); h=bpy.context.object; h.hide_render=True; b=o.modifiers.new('c','BOOLEAN'); b.object=h; b.operation='DIFFERENCE'
        for s in(-1,1):
            y=s*.70; tor(x,y,.38,.29,.095,T,(math.pi/2,0,0)); r=cyl(x,y+s*.02,.38,.235,.13,mat((.75,.75,.76),.18,1),.02); r.rotation_euler=(math.pi/2,0,0)
            for i in range(5): a=2*math.pi*i/5; e=box(x+.12*math.cos(a),y+s*.095,.38+.12*math.sin(a),.20,.03,.05,gold(),.01); e.rotation_euler=(0,-a,0)
            e=cyl(x,y+s*.10,.38,.05,.05,gold(),.01); e.rotation_euler=(math.pi/2,0,0); e=cyl(x,s*.50,.38,.43,.30,T,0); e.rotation_euler=(math.pi/2,0,0)
    def win(pts,s):  # side glass lies on the leaning cabin side
        q=[(x,s*(W2*(1-.20*max(0,(z-1.02)/.68)-.07*(abs(x)/2.03)**4)+.004),z) for x,z in pts]; me=bpy.data.meshes.new('w'); me.from_pydata(q,[],[tuple(range(len(q)))]); w=bpy.data.objects.new('w',me); C.objects.link(w); fin(w,K,0,False); d=w.modifiers.new('s','SOLIDIFY'); d.thickness=.012; d.offset=0
    for s in(-1,1):
        win([(-1.02,1.14),(-.60,1.50),(-.32,1.58),(-.02,1.59),(-.02,1.14)],s); win([(.05,1.14),(.05,1.59),(.42,1.575),(.72,1.46),(1.06,1.14)],s); box(.18,s*.795,1.02,.18,.025,.03,gold(),.01); box(-.78,s*.795,1.02,.18,.025,.03,gold(),.01); ball(-1.0,s*.86,1.16,.09,P,1.1,.8,.75); box(0,s*.80,.40,1.7,.04,.05,K,.01)
    for a,b,c,d in(((-1.20,1.13),(-.68,1.60),.66,.56),((1.24,1.18),(.80,1.585),.66,.56)):  # front and rear glass
        sg=-1 if a[0]<0 else 1; q=[(a[0]+sg*.012,-c,a[1]+.012),(a[0]+sg*.012,c,a[1]+.012),(b[0]+sg*.012,d,b[1]+.012),(b[0]+sg*.012,-d,b[1]+.012)]; me=bpy.data.meshes.new('w'); me.from_pydata(q,[],[(0,1,2,3)]); w=bpy.data.objects.new('w',me); C.objects.link(w); fin(w,K,0,False); d_=w.modifiers.new('s','SOLIDIFY'); d_.thickness=.03; d_.offset=0
    li=mat((1,.93,.78),.1,em=2.5)
    for s in(-1,1): ball(-1.95,s*.52,.80,.13,li,.45,1.25,.72); ball(1.98,s*.55,.80,.11,mat((.6,.02,.02),.2,em=.6),.4,1.3,.7)
    box(-2.02,0,.60,.05,.80,.16,K,.02); box(-2.03,0,.60,.05,.34,.05,gold(),.01)
def coins():
    g=gold(.24); R=random.Random(4)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=.36,depth=.074); c=bpy.context.object; c.data.materials.append(g); c.hide_render=True
    for p in c.data.polygons: p.use_smooth=True
    def put(x,y,z,a=(0,0)): o=bpy.data.objects.new('c',c.data); C.objects.link(o); o.location=(x,y,z); o.rotation_euler=(a[0],a[1],R.uniform(0,6)); b=o.modifiers.new('b','BEVEL'); b.width=.010; b.segments=2; b.limit_method='ANGLE'
    for x,y,n in((-.80,.1,14),(0,.25,33),(.80,.05,23),(-.42,-.55,7),(.45,-.60,11)):
        for k in range(n): put(x+R.uniform(-.014,.014),y+R.uniform(-.014,.014),.038+k*.0762)
def target():
    for i,(r,m) in enumerate(((1.5,mat((.02,.20,.13),.5)),(1.24,white()),(.96,mat((.02,.20,.13),.5)),(.68,white()),(.40,gold()))): o=cyl(0,-.03*i,1.85,r,.16,m,.02,96); o.rotation_euler=(math.pi/2,0,0)
    w=WOOD((.30,.15,.07)); tube([(-.9,.15,1.6),(-1.1,.25,.8),(-1.3,.3,0)],.07,.06,w); tube([(.9,.15,1.6),(1.1,.25,.8),(1.3,.3,0)],.07,.06,w); tube([(0,.15,1.6),(0,.8,.8),(0,1.4,0)],.07,.06,w)
    a=Vector((.04,-.2,1.87)); d=Vector((.62,-1.35,.42)).normalized(); tube([tuple(a),tuple(a+d*.6),tuple(a+d*1.2),tuple(a+d*1.75)],.035,.035,gold())
    for i in range(3):
        t=2*math.pi*i/3; n=d.orthogonal().normalized(); b=d.cross(n); s=n*math.cos(t)+b*math.sin(t); q=[a+d*1.35,a+d*1.45+s*.22,a+d*1.85+s*.22,a+d*1.75]; me=bpy.data.meshes.new('f'); me.from_pydata([tuple(p) for p in q],[],[(0,1,2,3)]); o=bpy.data.objects.new('f',me); C.objects.link(o); fin(o,mat(GR,.5),0,False); z=o.modifiers.new('s','SOLIDIFY'); z.thickness=.02
def path():  # his own road, winding up to the top of the hill
    rx,ry=1.9,1.7; bz=.18; n=130; H=lambda x,y: bz+.12+1.25*math.exp(-((x-.25)**2/.75+(y-.75)**2/.62))+.10*math.sin(2.2*x+1)*math.cos(1.7*y)
    P=[(-.55,-1.70),(-.50,-1.25),(.45,-1.00),(1.25,-.60),(.95,-.12),(.05,-.10),(-.62,.18),(-.42,.58),(.18,.62),(.28,.80)]
    def cr(t):
        t=min(max(t,0),.99999)*(len(P)-1); i=int(t); u=t-i; q=[P[max(0,min(len(P)-1,i+d))] for d in(-1,0,1,2)]
        return tuple(.5*(2*q[1][c]+(q[2][c]-q[0][c])*u+(2*q[0][c]-5*q[1][c]+4*q[2][c]-q[3][c])*u*u+(3*q[1][c]-q[0][c]-3*q[2][c]+q[3][c])*u**3) for c in(0,1))
    S0=[cr(i/500) for i in range(501)]
    W=lambda t:.19*(1-.45*t)
    def near(x,y):
        d,i=min(((x-a)**2+(y-b)**2,i) for i,(a,b) in enumerate(S0[::5])); return math.sqrt(d),i*5/500
    v=[];f=[];hh={}
    for i in range(n+1):
        for j in range(n+1):
            x=-rx+2*rx*i/n; y=-ry+2*ry*j/n; h=H(x,y); d,t=near(x,y); c=S0[int(t*500)]; k=max(0,min(1,(W(t)*2.1-d)/(W(t)*1.1))); h=h*(1-k)+(H(*c)-.012)*k; v.append((x,y,h)); hh[i,j]=h
            if i<n and j<n: a=i*(n+1)+j; f.append((a,a+n+1,a+n+2,a+1))
    me=bpy.data.meshes.new('g'); me.from_pydata(v,[],f); o=bpy.data.objects.new('g',me); C.objects.link(o); fin(o,mat((.11,.29,.05),.95,noise=.4,scale=7))
    E=[(i,0) for i in range(n+1)]+[(n,j) for j in range(1,n+1)]+[(i,n) for i in range(n-1,-1,-1)]+[(0,j) for j in range(n-1,0,-1)]; v=[];f=[]; m_=len(E)
    for i,j in E: x=-rx+2*rx*i/n; y=-ry+2*ry*j/n; v+=[(x,y,0),(x,y,hh[i,j])]
    f=[(2*k,2*((k+1)%m_),2*((k+1)%m_)+1,2*k+1) for k in range(m_)]; me=bpy.data.meshes.new('s'); me.from_pydata(v,[],f); o=bpy.data.objects.new('s',me); C.objects.link(o); fin(o,mat((.22,.11,.05),.95,noise=.5,scale=5),0,False)
    v=[];f=[]
    for i in range(501):
        t=i/500; x,y=S0[i]; a,b=S0[max(0,i-1)],S0[min(500,i+1)]; dx,dy=b[0]-a[0],b[1]-a[1]; l=math.hypot(dx,dy) or 1; w=W(t); h=H(x,y)+.012; v+=[(x-dy/l*w,y+dx/l*w,h),(x+dy/l*w,y-dx/l*w,h)]
        if i<500: f.append((2*i,2*i+1,2*i+3,2*i+2))
    me=bpy.data.meshes.new('r'); me.from_pydata(v,[],f); o=bpy.data.objects.new('r',me); C.objects.link(o); fin(o,mat((.72,.52,.30),.9,noise=.22,scale=10))
    st=mat((.62,.58,.52),.9,noise=.25,scale=9); R=random.Random(8)
    for i in range(6,498,9):
        t=i/500; x,y=S0[i]; a,b=S0[i-1],S0[i+1]; dx,dy=b[0]-a[0],b[1]-a[1]; l=math.hypot(dx,dy) or 1
        for q in(-1,1): w=W(t)*1.08; ball(x-q*dy/l*w,y+q*dx/l*w,H(x,y)+.015,.034*(1-.35*t)*R.uniform(.8,1.25),st,1.2,1,.8)
    x,y=.28,.80; h=H(x,y); lathe([(.10,h),(.10,h+.05),(.05,h+.07)],st,(x,y,0),24,True); tube([(x,y,h),(x,y,h+.4),(x,y,h+.7),(x,y,h+1.0)],.020,.020,gold()); ball(x,y,h+1.02,.04,gold())
    v=[];f=[]
    for i in range(25):
        q=i/24; z0=.05*math.sin(q*7)*q; v+=[(x+.02+.62*q,y-z0,h+.97-.03*q),(x+.02+.62*q,y-z0,h+.60+.03*q)]
        if i<24: f.append((2*i,2*i+1,2*i+3,2*i+2))
    me=bpy.data.meshes.new('fl'); me.from_pydata(v,[],f); o=bpy.data.objects.new('fl',me); C.objects.link(o); fin(o,mat((.02,.30,.18),.6)); q=o.modifiers.new('s','SOLIDIFY'); q.thickness=.012
    for px,py,k in((-1.45,.95,1),(-1.1,1.35,1.15),(1.5,1.2,1.1),(1.55,.35,.8),(-1.5,-.35,.95),(-1.25,-1.2,.75),(.95,-1.35,.7),(1.25,1.5,.9)):
        z=H(px,py)-.02; tube([(px,py,z),(px,py,z+.1),(px,py,z+.2),(px,py,z+.3)],.035*k,.03*k,WOOD((.25,.13,.06)))
        for c in range(4): lathe([((.27-.055*c)*k,z+(.18+c*.17)*k),((.10)*k*(1-c*.2),z+(.36+c*.17)*k),(.005,z+(.50+c*.17)*k)],mat((.035,.20,.06) if c%2 else (.05,.27,.08),.85,noise=.35,scale=14),(px,py,0),22,True)
    grass(rx,ry,0,0,lambda x,y:False)
def page():  # today's task
    box(0,.12,1.62,2.5,.16,2.7,white(.7),.05); box(0,.03,2.72,2.5,.10,.52,mat((.02,.20,.13),.4),.04)
    for x in(-.7,0,.7): tor(x,.03,3.0,.13,.035,gold(),(0,math.pi/2,0))
    for r in range(4):
        for c in range(5): box(-.88+c*.44,.03,2.12-r*.42,.30,.03,.28,mat((.56,.56,.56),.6),.03)
    box(-.88+2*.44,.0,2.12-2*.42,.40,.06,.38,gold(),.04)
def tick(): prism([(-.95,1.05),(-.62,1.38),(-.18,.94),(.88,2.0),(1.2,1.68),(-.18,.30)],-.16,.16,mat(GR,.35),.05)
def book():  # an open book on a carved wooden stand
    c=mat((.012,.10,.065),.42,noise=.25,scale=22); au=gold(.25); pg=mat((.90,.82,.66),.85); ink=mat((.10,.07,.05),.7); w=WOOD((.36,.16,.06)); T=math.radians(24); Z=1.10
    P=lambda s,u,y,h:(s*(u*math.cos(T)-h*math.sin(T)),y,Z+u*math.sin(T)+h*math.cos(T))
    def slab(s,u0,u1,y0,y1,h0,h1,m,b=.02):
        v=[P(s,u,y,h) for h in(h0,h1) for u,y in((u0,y0),(u1,y0),(u1,y1),(u0,y1))]; me=bpy.data.meshes.new('s'); me.from_pydata(v,[],[(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]); me.update(); o=bpy.data.objects.new('s',me); C.objects.link(o); bpy.context.view_layer.objects.active=o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode='OBJECT'); o.select_set(False); return fin(o,m,b,False)
    top=lambda t:.10+.17*math.sin(math.pi*min(1,t*1.02)**.50)*(1-.25*t)+.02*(1-t)
    for s in(-1,1):
        slab(s,.0,1.68,-1.18,1.18,0,.06,c)
        for y in(-1.18,1.18): slab(s,1.40,1.70,y-.03 if y<0 else y-.25,y+.25 if y<0 else y+.03,-.012,.072,au,.01)
        n=36; v=[];f=[]
        for i in range(n+1):
            t=i/n; u=.02+1.56*t; h=top(t)
            for y,b in((-1.08,h),(1.08,h),(1.08,.062),(-1.08,.062)): v.append(P(s,u,y,b))
            if i<n: k=4*i; f+=[(k,k+1,k+5,k+4),(k+1,k+2,k+6,k+5),(k+3,k,k+4,k+7)]
        f.append((4*n,4*n+1,4*n+2,4*n+3)); me=bpy.data.meshes.new('p'); me.from_pydata(v,[],f); o=bpy.data.objects.new('p',me); C.objects.link(o); fin(o,pg,0,False)
        for k in range(1,6):  # page edges
            for y in(-1.083,): tube([P(s,.02+1.56*t,y,.062+(top(t)-.062)*k/6) for t in[i/14 for i in range(15)]],.004,.004,mat((.62,.52,.36),.9))
        fr=[(.10,-.95),(.93,-.95),(.93,.95),(.10,.95)]
        for (a0,b0),(a1,b1) in zip(fr,fr[1:]+fr[:1]): tube([P(s,.02+1.56*(a0+(a1-a0)*i/20),b0+(b1-b0)*i/20,top(a0+(a1-a0)*i/20)+.004) for i in range(21)],.009,.009,au)
        for r in range(9):
            y=.74-r*.185; e=.84 if r%4!=3 else .60; tube([P(s,.02+1.56*(.18+(e-.18)*i/16),y+.006*math.sin(i*2.3+r),top(.18+(e-.18)*i/16)+.004) for i in range(17)],.0135,.0135,ink)
    tube([P(1,.03,1.08,.14),P(1,.05,.4,.19),P(1,.05,-.6,.19),P(1,.05,-1.12,.16),(.10,-1.22,.85),(.13,-1.24,.55)],.022,.022,mat((.55,.02,.03),.6)); ball(.13,-1.24,.52,.05,au)
    for s in(-1,1):  # stand: two crossed carved boards
        for y0,y1 in((-.80,-.15),(.15,.80)):
            if s>0: y0,y1=y0+.05,y1+.0
            q=[(.25,-.03),(1.55,-.03),(1.55,-.11),(.25,-.11)]; slab(s,.0,1.45,y0,y1,-.11,-.015,w,.02)
    for y in(-.62,.62):
        for s in(-1,1): prism([(s*.02,1.14),(s*.14,1.05),(-s*.95,.0),(-s*1.15,.0)],y-.16,y+.16,w,.03)
    lathe([(.11,1.02),(.11,1.02)],w)
def bulb():
    g=mat((1,.50,.07),.12,em=.75); lathe([(.30,1.0),(.33,1.15),(.48,1.5),(.80,1.95),(.93,2.4),(.88,2.8),(.66,3.15),(.36,3.33),(.01,3.38)],g); n=mat((.55,.55,.56),.3,1)
    lathe([(.01,.38),(.16,.38),(.22,.48),(.22,.55)]+[(.30+(.03 if i%2 else 0),.55+i*.055) for i in range(9)]+[(.31,1.05),(.01,1.05)],n); cyl(0,0,.40,.13,.08,black(),.02); em=mat((1,.55,.16),.4,em=26)
    tube([(-.14,0,1.05),(-.18,0,1.6),(-.32,0,2.2)],.015,.012,n); tube([(.14,0,1.05),(.18,0,1.6),(.32,0,2.2)],.015,.012,n); tube([(-.32+.64*i/40,.05*math.cos(i*1.4),2.2+.10*math.sin(i*math.pi/40)+.05*math.sin(i*1.4)) for i in range(41)],.017,.017,em)
def stairs():
    for i in range(6): box(-1.55+i*.62,0,(.32*(i+1))/2,.62,1.7,.32*(i+1),mat((.74,.62,.44),.85,noise=.15,scale=6),.02); box(-1.55+i*.62,-.02,.32*(i+1)+.012,.63,1.74,.035,mat((.02,.20,.13),.6) if i<5 else gold(),.01)
    a=1.55; tube([(a,.2,1.9),(a,.2,2.4),(a,.2,2.9),(a,.2,3.45)],.035,.035,gold()); prism([(a,3.4),(a+.85,3.14),(a,2.86)],.19,.21,mat(GR,.5),0)
def shop():
    w=WOOD((.36,.19,.09)); box(0,0,.55,2.7,1.1,1.1,w,.03); box(0,-.05,1.13,2.95,1.3,.08,white(),.02)
    for x in(-1.35,1.35):
        for y in(-.5,.5): box(x,y,1.75,.08,.08,3.5,w,.01)
    for i in range(8):
        x=-1.58+i*.451; m=white(.8) if i%2 else mat((.045,.22,.155),.8); n=10; v=[];f=[]
        for j in range(n+1): t=j/n; y=.75-1.85*t; z=3.75-.62*t**1.6; v+=[(x-.2255,y,z),(x+.2255,y,z)]; f+=[(2*j,2*j+1,2*j+3,2*j+2)] if j<n else []
        k=len(v); v+=[(x-.2255,-1.1,3.13),(x+.2255,-1.1,3.13)]+[(x+.2255*math.cos(b),-1.1,2.95-.16*math.sin(b)) for b in[math.pi*q/10 for q in range(11)]]; f.append(tuple([k,k+1]+list(range(k+2,k+13)))); me=bpy.data.meshes.new('a'); me.from_pydata(v,[],f); o=bpy.data.objects.new('a',me); C.objects.link(o); fin(o,m); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.03
    R=random.Random(6)
    for b,cl in((-.92,(.62,.05,.04)),(0,(.85,.42,.05)),(.92,(.25,.45,.08))):
        o=box(b,-.12,1.27,.80,.90,.20,w,.02)
        for i in range(4):
            for j in range(4): ball(b-.28+i*.187+R.uniform(-.02,.02),-.42+j*.2,1.42+R.uniform(0,.03),.108,mat(cl,.35))
        for i in range(3):
            for j in range(3): ball(b-.19+i*.187,-.32+j*.2,1.56+R.uniform(0,.03),.105,mat(cl,.35))
def roots(full=True):
    soil=mat((.20,.085,.035),.95,noise=.5,scale=5); rm=mat((.86,.62,.34),.55,noise=.35,scale=12)
    box(0,.56,.42,2.93,1.1,.74,mat((.10,.045,.022),.95,noise=.5,scale=6),.10); box(0,.56,2.76,2.925,1.1,.55,mat((.11,.05,.022),.95,noise=.5,scale=7),.05)
    box(0,.55,1.55,2.9,1.1,3.0,soil,.10); box(0,.5,3.12,2.98,1.24,.22,mat((.17,.40,.10),.9,noise=.45,scale=16),.09)
    R=random.Random(11)
    def br(p,a,l,r,d):
        pts=[p]; x,z=p[0],p[2]
        for _ in range(5):
            a+=R.uniform(-.2,.2); x+=math.sin(a)*l/5; z-=math.cos(a)*l/5
            if abs(x)>1.36 or z<.14: break
            pts.append((x,-.015+R.uniform(-.018,.01),z))
        if len(pts)<4: return
        tube(pts,r,r*.55,rm)
        if d and len(pts)==6:
            for s in(-1,1): br(pts[-1],a+s*R.uniform(.25,.65),l*R.uniform(.66,.85),r*.55,d-1)
    for a,l in () if not full else ((-1.05,.75),(-.5,.8),(0,.9),(.5,.8),(1.05,.75)): br((0,0,3.02),a,l,.075 if a==0 else .058,4)
    tube([(0,-.02,3.0),(.02,-.03,3.35),(-.01,-.02,3.65),(.02,-.02,3.92)],.06,.04,mat(GR2,.5))
    for k,(q,l,h) in enumerate(((-.35,.80,3.88),(math.pi+.4,.72,3.90),(.9,.5,3.70),(math.pi-.7,.46,3.62))): leaf((.02,-.02,h),q,l,l*.6,mat((.13,.42,.06) if k%2 else (.22,.52,.08),.38),.95)
    grass(1.46,.60,3.22,0,lambda x,y:True)
    R2=random.Random(5); gm=[mat(c,.7) for c in((.09,.30,.05),(.16,.40,.07),(.24,.46,.09))]
    for _ in range(520): x=R2.uniform(-1.44,1.44); y=R2.uniform(-.08,1.06); a=R2.uniform(-.4,.4); h=R2.uniform(.08,.17); me=bpy.data.meshes.new('b'); me.from_pydata([(x-.013,y,3.21),(x+.013,y,3.21),(x+a*.12,y-.02,3.22+h)],[],[(0,1,2)]); o=bpy.data.objects.new('b',me); C.objects.link(o); fin(o,R2.choice(gm),0,False)
    for _ in range(26):
        x=random.uniform(-1.25,1.25); z=random.uniform(.25,1.1); bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=random.uniform(.03,.075),location=(x,.02,z)); fin(bpy.context.object,mat((.34,.26,.19),.85))
def soil(): roots(False)
def hourglass():  # time
    w=WOOD(); g=mat((1,1,1),.0,tr=1); sd=mat((.86,.40,.07),.85,noise=.3,scale=60)
    for z in(.14,4.06): cyl(0,0,z,1.12,.22,w,.06); cyl(0,0,z+(.15 if z<1 else -.15),.92,.10,w,.03)
    for i in range(3):
        a=2*math.pi*i/3+.5; lathe([(.07,.2),(.10,.35),(.065,.6),(.055,1.4),(.10,2.0),(.10,2.2),(.055,2.8),(.065,3.6),(.10,3.85),(.07,4.0)],w,(.95*math.cos(a),.95*math.sin(a),0),24)
    P=lambda z:max(.055,.74*abs(math.sin(min(1,abs(z-2.1)/1.78)*math.pi*.62))**1.15)*(1 if abs(z-2.1)<1.55 else math.sqrt(max(0,1-((abs(z-2.1)-1.55)/.28)**2*.75)))
    zs=[.30+3.6*i/90 for i in range(91)]; o=lathe([(P(z),z) for z in zs],g,n=96); m=o.modifiers.new('s','SOLIDIFY'); m.thickness=.03; m.offset=1
    lathe([(max(.01,P(z)-.035),z) for z in [2.12+.92*i/30 for i in range(31)]]+[(.3,2.97),(.02,2.90)],sd); lathe([(.01,.33)]+[(max(.02,P(z)-.035),z) for z in [.34+.5*i/12 for i in range(13)]]+[(.42,1.05),(.18,1.28),(.02,1.38)],sd); cyl(0,0,1.75,.014,.8,sd,0,12)
CAM={'mosque':((-3.4,-12,4.6),(0,0,1.42),62),'path':((-2.4,-12,6.8),(0,.1,.85),72),'book':((1.6,-10.8,6.4),(0,0,.95),74),'bread':((0,-9,6.2),(0,0,.12),88),'car':((-6.6,-10.6,3.6),(0,0,.82),66),'house':((-5.0,-10.6,4.6),(0,0,1.05),68),'stairs':((-3.6,-11.5,4.3),(0,0,1.65),66),
 'shop':((-3.6,-11.5,3.9),(0,0,1.85),64),'coins':((-1.5,-11,3.4),(0,0,1.15),78),'bed':((3.2,-10.6,4.6),(0,0,.85),66),'target':((-3.2,-11,2.6),(0,0,1.75),70),'tree':((0,-14,2.6),(0,0,2.25),62),'jug':((0,-11,3.6),(-.15,0,.9),98),
 'hourglass':((1.0,-11.5,3.0),(0,0,2.12),66),'roots':((1.4,-11.5,3.3),(0,.4,2.15),62),'soil':((1.4,-11.5,3.3),(0,.4,2.15),62),'page':((-2.6,-11,2.6),(0,0,1.62),78),'tick':((-2.6,-11,2.6),(0,0,1.62),78),'bulb':((0,-11,2.2),(0,0,1.9),72)}
def start():
    global S,C
    bpy.ops.wm.read_factory_settings(use_empty=True); S=bpy.context.scene; C=S.collection; random.seed(5)
def shoot(name,out,draft):
    start(); globals()[name]()
    S.render.engine='CYCLES'; S.cycles.samples=12 if draft else 24; S.cycles.use_denoising=True; S.cycles.max_bounces=8; S.cycles.caustics_refractive=False; S.cycles.caustics_reflective=False
    bpy.ops.mesh.primitive_plane_add(size=80,location=(0,0,-.002)); bpy.context.object.is_shadow_catcher=True; world((1,.98,.95),.42); area((-5,-4.5,6.5),1.8,1150,(1,.90,.76),(0,0,1.1)); area((5.5,-5,3.4),4,170,(.86,.93,1),(0,0,1.2)); area((2.5,6,5.5),2.5,620,(1,.95,.88),(0,0,1.3))
    l,t,f=CAM.get(name,((0,-11,3.2),(0,0,1.55),74)); cam(l,t,f); S.render.film_transparent=True; S.render.resolution_x=S.render.resolution_y=1000; S.render.resolution_percentage=32 if draft else 160  # 2026-12-29: 1600 px, things are no longer enlarged (sharp in the reel)
    S.view_settings.view_transform='AgX'; S.view_settings.look='AgX - Medium High Contrast'; S.view_settings.exposure=.15
    S.render.image_settings.file_format='PNG'; S.render.image_settings.color_mode='RGBA'; S.render.filepath=os.path.abspath(os.path.join(out,name+'.png')); bpy.ops.render.render(write_still=True)
if __name__=='__main__':
    a=[x for x in sys.argv[2:] if x!='draft']; os.makedirs(sys.argv[1],exist_ok=True)
    for n in a: shoot(n,sys.argv[1],'draft' in sys.argv); print('DONE',n,flush=True)
