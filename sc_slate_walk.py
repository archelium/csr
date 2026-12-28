"""Where a marker is between two readings of a position: yours on foot, and the squad's.

A reading comes every three seconds, about a second old. K7WALK moves the marker on with the speed and direction between the last two,
from the moment the reading was taken, and glides to a new one in 0.4 s. Pure functions, no page and no clock in here: feed(M, r) takes
a reading and gives the new state, at(M, now) the place at any moment, ring(M, now) how far off it may be.

Measured on a real run (tests/walk_l2eo13.json): 14.3 m off while running before, 4.8 m with it, in the median. The heart rate rises with
running and falls with standing. It made no difference there and isn't used."""

WALK_JS = r"""
/* ---------- a marker between two readings ---------- */
const K7WALK=(()=>{
/* AHEAD: s it moves on after a reading came in, MOST: s after it was taken. GLIDE: s to a new place. TOP: m/s on foot, faster only when
   two readings in a row say so. FIRST: more than this out of standing is a wrong reading. JUMP: m, a longer way isn't walked */
const AHEAD=3,MOST=4.5,GLIDE=.4,GLIDE_SHIP=.3,STILL=.4,TOP=9,ODD=12,FIRST=7.5,CAR=40,JUMP=60,GAP=8,hyp=Math.hypot,mid=(v,a,b)=>Math.max(a,Math.min(b,v));
const lead=(M,now)=>mid(now-M.t,0,M.T);
function at(M,now){const L=lead(M,now),e=1-mid((now-M.a)/M.g,0,1),s=e*e*(3-2*e);return{x:M.px+M.vx*L+M.ex*s,y:M.py+M.vy*L+M.ey*s}}
/* how much of the speed between two readings to trust, less for the first steps. c: 1 the same direction as before, -1 back. b: the speed before, 0: you stood */
function trust(s,b,c){if(s>TOP&&!(b&&c>.9&&s<b*1.6&&s<CAR))return s>ODD?0:trust(TOP,b,c)*TOP/s;return!b?(s>FIRST?0:.3):c<-.5?0:1}
/* r: {x, y: metres on the plan, t: when it was taken, now, same(x, y): still the same building and floor, pred: worked out from a ship's
   speed and heading, those come every quarter second and need nothing added}. M: the last state or null */
function feed(M,r){
 if(M&&!r.pred&&!M.pred&&r.t<=M.t)return M;
 const was=M?at(M,r.now):null,far=!was||hyp(was.x-r.x,was.y-r.y)>JUMP,N={t:r.t,a:r.now,px:r.x,py:r.y,vx:0,vy:0,rx:0,ry:0,ex:0,ey:0,T:0,g:r.pred?GLIDE_SHIP:GLIDE,pred:!!r.pred};
 if(far)return N;
 const dt=r.t-M.t;
 if(!r.pred&&!M.pred&&dt<GAP){
  if(dt<=.5){N.rx=M.rx;N.ry=M.ry;N.vx=M.vx;N.vy=M.vy}
  else{const x=(r.x-M.px)/dt,y=(r.y-M.py)/dt,s=hyp(x,y);if(s>=STILL){const b=hyp(M.rx,M.ry),q=trust(s,b,b?(x*M.rx+y*M.ry)/s/b:0);N.rx=x;N.ry=y;N.vx=x*q;N.vy=y*q}}
  const s=hyp(N.vx,N.vy);if(s){N.T=mid(r.now-r.t+AHEAD,0,MOST);
   /* only as far as you are in the same room of the plan: never through a building's wall or onto another floor */
   if(r.same){let d=0;while(d<s*N.T&&r.same(r.x+N.vx/s*(d+1),r.y+N.vy/s*(d+1)))d++;N.T=Math.min(N.T,d/s)}}}
 const L=lead(N,r.now);N.ex=was.x-r.x-N.vx*L;N.ey=was.y-r.y-N.vy*L;return N}
/* metres round the marker: from when it stopped moving on, for one that stood from eight seconds on */
function ring(M,now){const run=hyp(M.rx,M.ry)>0,a=now-M.t-(run?MOST:GAP);return a<=0?0:Math.min(20,run?a*6:12+a*2)}
/* somebody whose age comes rounded with every look: the same reading again changes nothing. S: a Map of states */
function take(S,k,r){const M=S.get(k);if(M&&M.px===r.x&&M.py===r.y&&Math.abs(r.t-M.t)<.7)return M;const N=feed(M||null,r);S.set(k,N);return N}
return{feed,at,ring,take}})();
window.K7WALK=K7WALK;
"""
