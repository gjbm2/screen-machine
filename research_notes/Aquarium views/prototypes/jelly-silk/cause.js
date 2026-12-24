// is the squeeze the cause? node cause.js FILE SECONDS POWER WHO [push]
const fs=require('fs');const h=fs.readFileSync(process.argv[2],'utf8');const s=h.split('<script id="sim">')[1].split('</script>')[0];
new Function('A',s+`;const SEC=+A[3],k={power:+A[4],rest:1,water:A[7]?+A[7]:0,limp:1},i=+A[5];if(A[6])SWIM.push=+A[6];if(A[8])SWIM.cd=+A[8];if(A[9])SWIM.water=+A[9];const E=eddies(Rng(5));let T=0;const j=new Jelly(50+i,...START[i],E,k);
const bins=[...Array(12)].map(()=>[0,0,0,0,0]);let path=0,b0=null,per=[],turn=0,ax0=null,pc=null,mx=0;for(let n=0;n<SEC*60;n++){j.step(1/60,T);T+=1/60;if(n<300){pc=j.c.slice();continue}
 const v=j.c.map((x,q)=>(x-pc[q])*60);pc=j.c.slice();const al=v[0]*j.ax[0]+v[1]*j.ax[1]+v[2]*j.ax[2];path+=Math.hypot(...v)/60;mx=Math.max(mx,al);const len=j.up+j.dn+.3,f=(j.t-j.t0)/len;if(f>=0&&f<1){const b=bins[Math.floor(f*12)];b[0]++;b[1]+=al;b[2]+=j.open;b[3]+=j.vol;b[4]+=j.Q}
 if(j.t0!==b0){if(b0!==null)per.push(path);path=0;b0=j.t0;if(ax0)turn=Math.max(turn,Math.acos(Math.min(1,ax0[0]*j.ax[0]+ax0[1]*j.ax[1]+ax0[2]*j.ax[2]))*57.3);ax0=j.ax.slice()}}
const R=(q,d=100)=>bins.map(b=>(b[q]/Math.max(1,b[0])*d).toFixed(0).padStart(4)).join('');
console.log('animal',i,'power',k.power,'push',SWIM.push,'| way a beat',per.map(x=>x.toFixed(2)).join(' '),'| most turn in a beat',turn.toFixed(0),'| finite',j.X.every(isFinite));console.log('  through a beat: width %',R(2));console.log('  water held   %',R(3));console.log('  speed, radii/s %',R(1))`)(process.argv);
