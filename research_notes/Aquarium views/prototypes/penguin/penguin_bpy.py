"""Quick proof: a Humboldt penguin from curves only (no scan, no photo texture). CPU Cycles, 4 threads."""
import sys,math,numpy as np,bpy
sys.path.insert(0,str(__import__("pathlib").Path(__file__).resolve().parents[4]))
from aquarium.tools import noise as N
from scipy.interpolate import PchipInterpolator as P
from mathutils import Vector
out=sys.argv[1]; view=sys.argv[2] if len(sys.argv)>2 else "side"
L=.65
def C(*p): p=np.array(p,float); return P(p[:,0],p[:,1],extrapolate=True)
sm=lambda a,b,x: np.clip((x-a)/(b-a),0,1)**2*(3-2*np.clip((x-a)/(b-a),0,1))
# stations: x 0 bill tip .. 1 rump end. height above/below axis, half width (body lengths)
top=C((0,-.014),(.012,.000),(.03,.007),(.06,.013),(.088,.022),(.105,.036),(.13,.052),(.16,.062),(.20,.069),(.25,.080),(.32,.095),(.42,.108),(.52,.118),(.64,.115),(.76,.094),(.87,.064),(.95,.040),(1,.022))
bot=C((0,-.020),(.008,-.022),(.02,-.017),(.05,-.021),(.088,-.027),(.105,-.036),(.13,-.050),(.16,-.062),(.20,-.074),(.25,-.092),(.32,-.114),(.42,-.128),(.52,-.136),(.64,-.128),(.76,-.098),(.87,-.055),(.95,-.012),(1,.006))
wid=C((0,.002),(.01,.006),(.05,.0095),(.088,.015),(.105,.027),(.13,.043),(.16,.053),(.20,.061),(.25,.077),(.32,.100),(.42,.119),(.52,.128),(.64,.122),(.76,.097),(.87,.060),(.95,.032),(1,.012))
nu,nv=1700,1000
u=np.linspace(0,1,nu)**1.15; v=np.linspace(0,2*np.pi,nv,endpoint=False)
U,V=np.meshgrid(u,v,indexing="ij")
phi=np.where(V>np.pi,2*np.pi-V,V); deg=np.degrees(phi)          # 0 back, 180 belly
c=(top(U)+bot(U))/2; h=(top(U)-bot(U))/2; w=wid(U)
X=U; Y=np.sin(V)*w; Z=c+np.cos(V)*h
p=np.stack([X,Y,Z],-1)
q=p.reshape(-1,3)
n1=N.fbm(q*38,4,seed=3).reshape(U.shape); n2=N.fbm(q*150,3,seed=5).reshape(U.shape); n3=N.fbm(q*9,3,seed=8).reshape(U.shape)
Ux=U+n1*.010+n2*.006; D=deg+n1*9+n2*6
def band(x,d,cx,cd,half,soft): return None
# --- colour
black=np.array([.012,.012,.014]); white=np.array([.80,.80,.76]); brown=np.array([.055,.043,.034])
feath=sm(.10,.115,U)
dorsal=C((.10,180),(.2,60),(.24,50),(.32,62),(.45,72),(.6,82),(.8,92),(.92,105),(1,130))
blk=1-sm(dorsal(U)-3,dorsal(U)+3,D)
# flank white stripe cuts the black; black band under it
st=C((.40,62),(.47,64),(.6,76),(.75,86),(.88,94)); sth=C((.40,0),(.44,7),(.6,6.5),(.8,5),(.9,3))
stripe=(1-sm(sth(U)-2,sth(U)+2,np.abs(D-st(U))))*sm(.40,.42,Ux)*(1-sm(.88,.92,Ux))
bc=C((.268,178),(.275,140),(.30,112),(.38,98),(.5,97),(.65,106),(.8,114),(.9,112)); bh=C((.26,12),(.30,14),(.4,15),(.55,10),(.75,6.5),(.9,8))
bandm=(1-sm(bh(U)-2.5,bh(U)+2.5,np.abs(D-bc(np.clip(U,.268,.95)))))*sm(.262,.272,Ux)
bx=.272; chest=(1-sm(.010,.016,np.abs(Ux-bx)))*sm(128,140,D)
fill=sm(-3,3,D-st(U)-sth(U)+n1*12)*(D<bc(np.clip(U,.268,1)))*sm(.350,.366,Ux+n1*.03+.0006*(D-70))
blk=np.maximum(blk,fill); blk=blk*(1-stripe); blk=np.maximum(blk,np.maximum(bandm,chest))
# head: dark mask bounded by the white arc
arcx=C((0,.10),(20,.118),(40,.140),(58,.170),(80,.196),(110,.205),(180,.198))
a=arcx(np.clip(D,0,180)); aw=C((0,.0),(18,.004),(35,.0075),(60,.010),(100,.012),(180,.016))(np.clip(D,0,180))
head=(1-sm(a-.004,a+.001,Ux)); blk=np.where(Ux<a+aw,head,blk)
crown=(Ux>a+aw)&(U<.24)&(D<48); blk=np.where(crown,1,blk)
rump=sm(.93,.97,Ux)*(1-sm(120,140,D)); blk=np.maximum(blk,rump)
col=white*(1-blk[...,None])+(black*(1-.35*np.clip(n3+.4,0,1))[...,None]+brown*(.35*np.clip(n3+.4,0,1))[...,None])*blk[...,None]
# belly spots
rng=np.random.default_rng(4)
for _ in range(34):
    sx=rng.uniform(.33,.72); sd=rng.uniform(118,180); s=rng.choice([-1,1]); r=rng.uniform(.0016,.0045)
    sy=np.sin(np.radians(sd))*wid(sx)*s; sz=(top(sx)+bot(sx))/2+np.cos(np.radians(sd))*(top(sx)-bot(sx))/2
    m=1-sm(r*.75,r*1.25,np.sqrt((X-sx)**2+(Y-sy)**2+(Z-sz)**2)+n2*.0040+n1*.001)
    col=col*(1-m[...,None])+black*m[...,None]
# bare pink skin at the bill base and round the eye; bill
pink=np.array([.62,.27,.24]); bill=np.array([.030,.027,.026]); grey=np.array([.28,.24,.22])
sk=(1-sm(.108,.120,Ux+ (np.abs(D-95)/95)*.012))*sm(.080,.090,U)*sm(35,60,D)
col=col*(1-sk[...,None])+pink*sk[...,None]
bm=1-sm(.082,.096,U+n1*.004-.010*np.cos(phi)); gb=(1-sm(.004,.007,np.abs(U-.036+.006*np.cos(phi))))
bcol=bill*(1-gb[...,None]*.8)+grey*gb[...,None]*.8
col=col*(1-bm[...,None])+bcol*bm[...,None]
# --- relief: overlapping feather tips in rows, bill plates
s=U*L/.0052; t=V*np.maximum(w,.02)*L/.0056
row=np.floor(s); f1,f2=N.cells(s+n1*.6,V*60+n1*.4,seed=2,jitter=.7)
fr=(s+.35*np.sin(np.pi*2*(V*57+.5*(row%2))/1)+n1*1.3)%1
ruff=(fr**2.2-.35)+n2*.9
relief=feath*(ruff*.00055+n1*.0010+n3*.0018)+ (1-feath)*(n2*.0004-.0011*(1-sm(.0,.0022,np.abs(Z-(c-.004)))) )
gx=np.gradient(p,axis=0); gv=np.gradient(p,axis=1); nn=np.cross(gv,gx); nn/=np.linalg.norm(nn,axis=-1,keepdims=True)+1e-12
if (nn[nu//2,0]*np.array([0,0,1])).sum()<0: nn=-nn
p=p+nn*relief[...,None]
col=col*(1+feath*np.clip(ruff,-.5,.7)*.22)[...,None]
def mesh(name,P3,cols,close,mat):
    a,b=P3.shape[:2]; me=bpy.data.meshes.new(name)
    i=np.arange(a*b).reshape(a,b); j=np.roll(i,-1,1) if close else i[:,1:]
    k=i if close else i[:,:-1]
    F=np.stack([k[:-1],j[:-1],j[1:],k[1:]],-1).reshape(-1,4)
    me.vertices.add(a*b); me.vertices.foreach_set("co",(P3*L).reshape(-1).astype("f4"))
    me.loops.add(F.size); me.loops.foreach_set("vertex_index",F.reshape(-1).astype("i4"))
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start",(np.arange(len(F))*4).astype("i4"))
    me.update(); at=me.color_attributes.new("Col","FLOAT_COLOR","POINT")
    at.data.foreach_set("color",np.concatenate([np.clip(cols,0,1),np.ones(cols.shape[:2]+(1,))],-1).reshape(-1).astype("f4"))
    me.shade_smooth(); o=bpy.data.objects.new(name,me); bpy.context.collection.objects.link(o); me.materials.append(mat); return o
bpy.ops.wm.read_factory_settings(use_empty=True)
def material(name,rough,film=0,spec=.5):
    m=bpy.data.materials.new(name); m.use_nodes=True; nt=m.node_tree; b=nt.nodes["Principled BSDF"]
    a=nt.nodes.new("ShaderNodeAttribute"); a.attribute_name="Col"; nt.links.new(a.outputs["Color"],b.inputs["Base Color"])
    b.inputs["Roughness"].default_value=rough; b.inputs["Specular IOR Level"].default_value=spec
    if film:      # trapped air under water: total reflection past 48.8 degrees, broken up by the feathers
        g=nt.nodes.new("ShaderNodeBsdfGlossy"); g.inputs["Roughness"].default_value=.38; g.inputs["Color"].default_value=(.85,.95,1,1)
        lw=nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value=.5
        r=nt.nodes.new("ShaderNodeMapRange"); r.inputs["From Min"].default_value=.34; r.inputs["From Max"].default_value=.75; r.inputs["To Max"].default_value=film
        mx=nt.nodes.new("ShaderNodeMixShader"); nt.links.new(lw.outputs["Facing"],r.inputs["Value"]); nt.links.new(r.outputs["Result"],mx.inputs[0])
        nt.links.new(b.outputs[0],mx.inputs[1]); nt.links.new(g.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],nt.nodes["Material Output"].inputs[0])
    return m
skin=material("skin",.55,film=.45); hard=material("hard",.4,film=.12)
mesh("body",p,col,True,skin)
# flippers
def flipper(side,flap,sweep):
    a,b=260,160; uu=np.linspace(0,1,a); vv=np.linspace(0,2*np.pi,b,endpoint=False); A,B=np.meshgrid(uu,vv,indexing="ij")
    lead=C((0,.012),(.06,.024),(.15,.037),(.35,.045),(.6,.036),(.85,.018),(.96,.002),(1,-.018)); trail=C((0,-.020),(.06,-.030),(.15,-.037),(.35,-.045),(.6,-.044),(.85,-.036),(.96,-.030),(1,-.022))
    lc=(lead(A)+trail(A))/2; hw=(lead(A)-trail(A))/2; th=C((0,.017),(.12,.011),(.35,.0075),(.7,.005),(1,.0015))(A)
    cs=np.cos(B); y0=np.sin(B)*th*(0.55+.45*cs)*1.2
    S=.335*A; q3=np.stack([S,lc+cs*hw,y0],-1); nz=N.fbm(q3.reshape(-1,3)*70,4,seed=11).reshape(A.shape); nz2=N.fbm(q3.reshape(-1,3)*260,2,seed=12).reshape(A.shape)
    up=np.sin(B)>0
    cc=np.where(up[...,None],black*1.3,white*.55+np.array([.05,.02,.02]))
    mott=sm(.0,.18,nz+.02-.25*np.abs(cs)**4)[...,None]; cc=np.where(up[...,None],cc,black*2+ (cc-black*2)*mott)
    te=sm(.90,.97,-cs+nz*.05)[...,None]*(A>.1)[...,None]; cc=cc*(1-te)+white*.8*te; cc=cc*(1+nz2[...,None]*.5)
    q3[...,2]+=nz2*.0006
    be=math.radians(-14)*A**1.5; z=q3[...,2]+np.sin(be)*S*.6
    # local: x along the span, y to the leading edge, z up -> body: span sideways, leading edge forward (-X)
    sp,le,zz=S,q3[...,1],z; cf,sf=math.cos(flap),math.sin(flap); cw,sw=math.cos(sweep),math.sin(sweep)
    tw=np.radians(-14)*A; le2=le*np.cos(tw)-zz*np.sin(tw); zz2=le*np.sin(tw)+zz*np.cos(tw)
    xx=sp*sw-le2*cw; oy=sp*cw+le2*sw; yy=oy*cf-zz2*sf; zf=oy*sf+zz2*cf
    return mesh("fl",np.stack([.375+xx,side*(.088+yy),.012+zf],-1),cc,True,hard)
fa=math.radians(float(sys.argv[3]) if len(sys.argv)>3 else -28)
flipper(1,fa,math.radians(38)); flipper(-1,fa,math.radians(38))
# tail quills and feet
def blade(base,tip,w0,th,colr,bend=0,rnd=.6):
    a,b=60,24; uu=np.linspace(0,1,a); vv=np.linspace(0,2*np.pi,b,endpoint=False); A,B=np.meshgrid(uu,vv,indexing="ij")
    base,tip=np.array(base),np.array(tip); d=tip-base; ln=np.linalg.norm(d); d/=ln; sd=np.cross(d,[0,0,1]); sd/=np.linalg.norm(sd); upv=np.cross(sd,d)
    ww=w0*(1-A**3)**rnd*(.75+.25*np.sin(np.pi*A)); 
    q3=base+d*(A*ln)[...,None]+sd*(np.cos(B)*ww)[...,None]+upv*(np.sin(B)*th*(1-.7*A)+bend*A**2)[...,None]
    return mesh("bl",q3,np.broadcast_to(np.array(colr),q3.shape).copy(),True,hard)
for i in range(-5,6): blade((.955,i*.0035,.016-abs(i)*.001),(1.065-abs(i)*.006,i*.0075,.022-abs(i)*.002),.0055,.0018,black*1.2)
for s in (-1,1):
    blade((.90,s*.030,-.030),(.985,s*.034,-.022),.013,.011,black*1.6)
    for t in (-1,0,1): blade((.972,s*.034+t*.004,-.022),(1.075-abs(t)*.012,s*.036+t*.024,-.028),.0065,.0055,black*1.7)
    blade((.975,s*.034,-.024),(1.055,s*.036,-.028),.025,.0016,black*2.2)
# eyes
def ball(c,r,colr,rough):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48,ring_count=24,radius=r*L,location=Vector(c)*L); o=bpy.context.object; bpy.ops.object.shade_smooth()
    m=bpy.data.materials.new("e"); m.use_nodes=True; b=m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value=(*colr,1); b.inputs["Roughness"].default_value=rough; o.data.materials.append(m)
ex=.137; ed=math.radians(62)
for s in (-1,1):
    cz=float((top(ex)+bot(ex))/2+math.cos(ed)*(top(ex)-bot(ex))/2); cy=float(math.sin(ed)*wid(ex))
    n=np.array([-.12,s*.93,.33]); n/=np.linalg.norm(n); cc=np.array([ex,s*cy,cz])
    ball(cc-n*.0082,.0104,(.34,.17,.15),.5); ball(cc-n*.0062,.0091,(.17,.060,.035),.08); ball(cc-n*.0008,.0045,(.002,.002,.002),.03)
# water light: bright surface above, turquoise below, sun with the reef-like net left out
sc=bpy.context.scene; wd=bpy.data.worlds.new("w"); sc.world=wd; wd.use_nodes=True; nt=wd.node_tree
tc=nt.nodes.new("ShaderNodeTexCoord"); sx=nt.nodes.new("ShaderNodeSeparateXYZ"); ra=nt.nodes.new("ShaderNodeValToRGB"); mr=nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value=-1
nt.links.new(tc.outputs["Generated"],sx.inputs[0]); nt.links.new(sx.outputs["Z"],mr.inputs["Value"]); nt.links.new(mr.outputs[0],ra.inputs[0]); nt.links.new(ra.outputs[0],nt.nodes["Background"].inputs[0])
e=ra.color_ramp.elements; e[0].position=0; e[0].color=(.10,.42,.40,1); e[1].position=1; e[1].color=(.85,1.0,.98,1); m1=e.new(.48); m1.color=(.045,.36,.40,1); m2=e.new(.60); m2.color=(.16,.62,.66,1)
nt.nodes["Background"].inputs[1].default_value=.75
su=bpy.data.lights.new("s","SUN"); su.energy=2.6; su.color=(.85,1,.95); su.angle=.05; so=bpy.data.objects.new("s",su); so.rotation_euler=(math.radians(28),math.radians(-18),0); bpy.context.collection.objects.link(so)
cam=bpy.data.cameras.new("c"); co=bpy.data.objects.new("c",cam); bpy.context.collection.objects.link(co); sc.camera=co
tgt,pos,fov={"side":((.52,0,-.01),(.30,-2.9,.05),24),"front":((.40,0,0),(-1.7,-1.9,-.15),24),"head":((.17,0,0),(-.35,-1.25,.12),20),"below":((.5,0,0),(.1,-1.9,-1.9),25)}[view]
co.location=Vector(pos)*L; co.rotation_euler=((Vector(tgt)-Vector(pos)).to_track_quat("-Z","Y").to_euler()); cam.angle=math.radians(fov); cam.clip_start=.01
sc.render.engine="CYCLES"; sc.cycles.device="CPU"; sc.cycles.samples=48; sc.cycles.use_denoising=False; sc.render.threads_mode="FIXED"; sc.render.threads=4
sc.render.resolution_x,sc.render.resolution_y=1100,620; sc.view_settings.view_transform="AgX"; sc.render.filepath=out; bpy.ops.render.render(write_still=True)
