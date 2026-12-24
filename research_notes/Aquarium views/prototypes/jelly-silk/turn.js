// does a lopsided squeeze turn it the right way? node turn.js FILE SECONDS STEER SPIN WHO
const fs=require('fs');const h=fs.readFileSync(process.argv[2],'utf8');const s=h.split('<script id="sim">')[1].split('</script>')[0];
new Function('A',s+`;const i=+A[6];TANK.x=TANK.z=TANK.far=1e4;TANK.near=-1e4;STEER=+A[4];if(+A[5])SWIM.steer=+A[5];const k={power:1,rest:0,water:0,limp:1},E=eddies(Rng(5));let T=0;const j=new Jelly(50+i,[0,7,0],[0,0,1],.85,E,k);j.aim=[1,0,0];j.aimT=1e9;const out=[];let b=j.t0,lo=9,hi=0;
for(let n=0;n<+A[3]*60;n++){j.step(1/60,T);T+=1/60;lo=Math.min(lo,...j.act);if(j.t0!==b){b=j.t0;out.push((90-Math.asin(Math.max(-1,Math.min(1,j.ax[0])))*57.3).toFixed(0)+'')}}
console.log('steer',STEER,"rim",SWIM.steer,'| angle left to the heading, beat by beat:',out.join(' '),'| at',j.c.map(x=>x.toFixed(1)).join('/'),j.X.every(isFinite))`)(process.argv);
