// does a rim thread lie along the path its root has just taken? node track.js PAGE SECONDS WHO [water]
// distance from each thread point to the root's past path, as a share of the thread's length (0 = lies on its track)
const fs=require('fs');const h=fs.readFileSync(process.argv[2],'utf8');const s=h.split('<script id="sim">')[1].split('</script>')[0];
new Function('A',s+`;const hz=typeof HZ==='undefined'?60:HZ,i=+A[4],k={power:1,rest:1,water:+(A[5]||0),limp:1},E=eddies(Rng(5));let T=0;TANK.x=TANK.z=TANK.far=1e4;TANK.near=-1e4;const j=new Jelly(50+i,[0,7,0],[.2,0,1],.85,E,k);
const MS=[0,8,16,24],path=MS.map(()=>[]),acc=[...Array(NT)].map(()=>[0,0]),ph=[...Array(8)].map(()=>[0,0,0,0]);let len=0,ln=0;
for(let n=0;n<+A[3]*hz;n++){j.step(1/hz,T,typeof SUBS==='undefined'?4:SUBS);T+=1/hz;MS.forEach((m,c)=>{const o=bid(m,NR-1)*3;path[c].push([j.X[o],j.X[o+1],j.X[o+2]]);if(path[c].length>hz*8)path[c].shift()});
 if(n<hz*8||n%3)continue;const f=clip((j.t-j.t0)/(j.up+j.dn+.3),0,.999),pb=ph[Math.floor(f*8)];
 MS.forEach((m,c)=>{const P=path[c];let L=0,prev=P[P.length-1];for(let q=0;q<NT;q++){const o=fid(m,q)*3,x=[j.X[o],j.X[o+1],j.X[o+2]];L+=Math.hypot(x[0]-prev[0],x[1]-prev[1],x[2]-prev[2]);prev=x}len+=L;ln++;
  for(let q=0;q<NT;q++){const o=fid(m,q)*3;let best=1e9;for(let u=P.length-1;u>=0;u-=2){const d=Math.hypot(j.X[o]-P[u][0],j.X[o+1]-P[u][1],j.X[o+2]-P[u][2]);if(d<best)best=d}acc[q][0]+=best/L;acc[q][1]++;if(q===NT-1){pb[0]+=best/L;pb[1]++}if(q===(NT>>1)){pb[2]+=best/L;pb[3]++}}})}
console.log(A[2],'animal',i,'water',k.water,'| thread length',(len/ln).toFixed(2),'radii\\n  off its track, % of length, root to tip:',acc.map(a=>(100*a[0]/a[1]).toFixed(0).padStart(4)).join(''),'\\n  through a beat, middle:',ph.map(p=>(100*p[2]/Math.max(1,p[3])).toFixed(0).padStart(4)).join(''),'\\n  through a beat, tip:   ',ph.map(p=>(100*p[0]/Math.max(1,p[1])).toFixed(0).padStart(4)).join(''))`)(process.argv);
