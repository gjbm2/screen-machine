# Shell helpers of the look work. From the repo root: export SM_DEPLOYMENT=<id>; . aquarium/handover/wip/look/helpers.sh
VPY="$HOME/.venvs/sm-aquarium/bin/python"
PY="nice -n 19 $VPY -m aquarium.tools.unreal_server"
U="$($VPY -c 'from aquarium.tools.common import renders; print(renders())')/unreal"

# Inside `$PY py "$ACT ..."`: the level's parts by name, to try a number in the open session before writing it in aq_level.py.
ACT="import unreal
A={str(a.get_actor_label()):a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors()}
sun=A['sun'].get_component_by_class(unreal.DirectionalLightComponent)
sky=A['ambient'].get_component_by_class(unreal.SkyLightComponent)
fog=A['fog'].get_component_by_class(unreal.ExponentialHeightFogComponent)
"
# try_shafts 3.4: the level's volumetric scattering, not saved. Then: $PY render --name s34 ...
try_shafts() { $PY py "$ACT
sun.set_editor_property('volumetric_scattering_intensity', $1)" | tail -1; }

# Grade numbers of the post-process volume, e.g. pp "{'bloom_intensity': .25}"
pp() { $PY py "import unreal
a=next(a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if isinstance(a,unreal.PostProcessVolume))
s=a.get_editor_property('settings')
for k,v in dict($1).items():
    s.set_editor_property('override_'+k,True); s.set_editor_property(k,v)
a.set_editor_property('settings',s)" | tail -1; }

# Linear colour of open water at four heights, and of the front sand, for stills by name: px f7,r3.4
px() { $VPY -c "
from PIL import Image; import numpy as np,sys
for n in sys.argv[1].split(','):
    a=np.asarray(Image.open(f'$U/{n}/0000.png').convert('RGB'),float)/255; a=np.where(a<.04045,a/12.92,((a+.055)/1.055)**2.4); h,w,_=a.shape
    f=lambda x,y:a[int(y*h)-4:int(y*h)+4,int(x*w)-8:int(x*w)+8].mean((0,1)).round(3).tolist()
    print(n,'top',f(.6,.03),'high',f(.6,.2),'mid',f(.6,.35),'reef line',f(.6,.52),'sand',f(.55,.98))" "$1"; }

# crop <name or file.png> x y w h out.png (fractions): a piece blown up to 1800 px, to look closely
crop() { $VPY -c "
from PIL import Image; import sys
n,x,y,w,h=sys.argv[1],*map(float,sys.argv[2:6])
a=Image.open(n if n.endswith('.png') else f'$U/{n}/0000.png').convert('RGB'); W,H=a.size
a=a.crop((int(x*W),int(y*H),int((x+w)*W),int((y+h)*H))); k=1800/a.width; a.resize((1800,int(a.height*k)),3).save(sys.argv[6])" "$@"; }

# look <materials list or -> <level or -> <name> [render args]: build what changed, take the standard still, print its water
look() { local m=$1 l=$2 n=$3; shift 3
  [ "$m" = - ] || $PY materials "$m" || return
  [ "$l" = - ] || $PY level || return
  $PY render --name "$n" --size 2560x1440 --percent 66 --t 60 "$@" | tail -4 && px "$n"; }
