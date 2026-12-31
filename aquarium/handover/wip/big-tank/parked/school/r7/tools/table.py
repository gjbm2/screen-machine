import re,sys
R='/tmp/claude-1000/s/509632751876/scratchpad/school/r7/out/'
for n in sys.argv[1:]:
    for l in open(R+n+'.log'):
        m=re.match(r"seed (\d+) (\w+): TEST (.*?) \(over 4 m ([\d.]+)%, most ([\d.]+); spread ([\d.]+) most ([\d.]+); pair ([\d.]+); animal ([\d.]+) (.*?) at ([\d.]+), under 10 cm (\d+)x.*?SKINS meet ([\d.]+)%.*?touching ([\d.]+)%.*?nearest ([\d.]+) \[.*?(\{.*?\})",l)
        if m: s,sp,t,a,am,_,sm,p,an,w,at,u,sk,to,nr,st=m.groups(); print(f"{n:8} {s} {sp:8} animal {float(an)*100:5.1f} cm ({w:14} {at:>5}) x{u}  spread {sm:>4}  pair {float(p)*100:4.1f} cm  alone {a:>4}%/{am:>4}  skins {sk:>5}%  touch {to:>5}%  near {nr}  {st}  {t}")
