#!/bin/bash
# the committed tree under my own files
S=/tmp/claude-1000/s/275215689325/scratchpad/schools; cd /home/gjbm2/dev/screen-machine
git archive HEAD aquarium/__init__.py aquarium/service aquarium/scene aquarium/tools | tar x -C $S/tree --exclude='aquarium/service/world/__pycache__'
W=$S/tree/aquarium/service/world; for f in $S/work/*.py; do b=$(basename $f); case $b in head_*|test_*) ;; *) rm -f $W/$b; ln -s $f $W/$b;; esac; done
rm -f $S/tree/aquarium/service/tests/test_world.py; ln -s $S/work/test_world.py $S/tree/aquarium/service/tests/test_world.py
python3 - <<'P'
import json,re
S='/tmp/claude-1000/s/275215689325/scratchpad/schools/tree/aquarium/'
p=S+'service/world/animals.py'; s=open(p).read()
if 'self.flown' not in s:
    s=s.replace("        self.active = np.zeros(n, bool)\n","        self.active, self.flown = np.zeros(n, bool), np.zeros(n, bool)\n",1).replace("        self.active[i] = self.teleported[i] = True\n","        self.active[i] = self.teleported[i] = True\n        self.flown[i] = False\n",1); open(p,'w').write(s)
p=S+'scene/species.json'; s=open(p).read()
s=re.sub(r'("name": "fusilier".*?"capacity": )\d+(, "count": )\d+',r'\g<1>1000\g<2>1000',s); s=re.sub(r'("name": "trevally".*?"capacity": )\d+(, "count": )\d+',r'\g<1>80\g<2>80',s); open(p,'w').write(s)
p=S+'service/world/compiled.py'; s=open(p).read()
if 'shoal_core.py' not in s: s=s.replace('"company.py"','"company.py", "shoal_core.py"',1); open(p,'w').write(s)
P

cp $S/school_film.py $S/school_numbers.py $S/tree/aquarium/tools/

# the reef that goes live next
python3 - <<'P'
p='/tmp/claude-1000/s/275215689325/scratchpad/schools/tree/aquarium/service/config.py'; s=open(p).read()
s=s.replace('    ws = smconfig.deployment().host_path("aquarium_workspace")\n    if ws is None:','    return Path("/tmp/claude-1000/s/275215689325/scratchpad/schools/next")\n    if 0:',1); open(p,'w').write(s)
P

sed -i 's#^def workspace()#def workspace(): return Path("/tmp/claude-1000/s/275215689325/scratchpad/schools/nextws")\n\n\ndef _workspace()#' $S/tree/aquarium/tools/common.py
