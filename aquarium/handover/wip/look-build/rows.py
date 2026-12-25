"""rows.py OUT hour:sky:water ... : the held-back day.yaml with those rows' sky and water times these."""
import sys,re
P='/home/gjbm2/dev/screen-machine/aquarium/handover/wip/look-build/publish/day.yaml'; src=open('/home/gjbm2/dev/screen-machine/aquarium/scene/day.yaml').read(); src=re.sub(r'  sky\.intensity: 0\.65\n',"  sky.intensity: 0.30                     # = aq_level.FILL (was 0.65; platform/look/light.md)\n",src)
f=lambda v:('%.4f'%v).rstrip('0').rstrip('.')
for a in sys.argv[2:]:
    h,sk,wa,ex=(a.split(':')+['0'])[:4]; n=[l for l in src.split('\n') if l.startswith('  - {hour: %s,'%h)]; assert len(n)==1,h; l=n[0]
    m=re.sub(r' sky: ([\d.]+)',lambda q:' sky: '+f(float(q[1])*float(sk)),l); m=re.sub(r'water: \[([^\]]+)\]',lambda q:'water: ['+', '.join(f(float(v)*float(wa)) for v in q[1].split(','))+']',m); m=re.sub(r'exposure: (-?[\d.]+)',lambda q:'exposure: '+(f(float(q[1])+float(ex)) if float(ex) else q[1]),m); src=src.replace(l,m)
open(sys.argv[1],'w').write(src)
