"""MAIN's keys in one row, on a tablet lying down: six places that never change, four that fit the moment, the rest behind MORE.

The keys are the ones the deck had before, taken from the same list. Nothing is sent that the deck didn't send."""

ROW_MODEL_JS = r"""
/* The four keys of a moment, in this order. The one place to change them. Left out where a ship lacks one, the next in ROW_NEXT moves up */
const ROW_FOUR = {
  flight: ['press:qt', 'press:gear', 'press:ping', 'press:atc'],
  fight: ['cm:decoy', 'cm:noise', 'pg:p', 'press:coupled'],
  landed: ['press:doors', 'press:gear', 'press:locks', 'press:atc']
};
const ROW_NEXT = ['press:power', 'press:lights', 'press:doors', 'press:locks', 'press:coupled', 'pg:p', 'press:gear', 'press:ping', 'auto', 'press:wings', 'press:vtol', 'press:atc', 'press:hail'];
const ROW_LOCK = 600;
/* L: the keys [action, ...], as many as there are. n: places in the row. Returns {row: [key or null for an empty place], more: [key], four: [action]} */
function rowSplit(L, moment, n) {
  const at = a => L.find(q => q[0] === a), ops = L.filter(q => q[0].startsWith('op:')), scan = at('op:SCAN'), rest = ops.filter(q => q !== scan), mode = rest.find(q => q[6]) || rest[0];
  if (!at('press:mm-nav') && L.length <= n) return {row: L.slice(), more: [], four: []};
  const fix = [at('press:mm-nav'), at('press:mm-scm'), scan, mode], end = at('guard:eject'), room = n - 6, four = [];
  for (const a of [...ROW_FOUR[moment], ...ROW_NEXT]) { const q = at(a); if (q && four.length < room && !four.includes(q)) four.push(q); }
  const row = [...fix, ...four, ...Array(Math.max(0, room - four.length)).fill(null), end].map(q => q || null), more = L.filter(q => !row.includes(q));
  return {row, more, four: four.map(q => q[0])};
}
/* S: {m, want, up, free}. The keys keep their places while a finger is down and 0.6 s after. Changed ones answer 0.6 s later */
function rowMoment(S, want, down, t) {
  if (S.m == null) { S.m = want; S.free = 0; }
  if (down) S.up = t;
  if (want !== S.m && !down && t - (S.up || 0) >= ROW_LOCK) { S.m = want; S.free = t + ROW_LOCK; }
  return S.m;
}
/* w: MAIN's width in the page's own pixels, z: how far the page is scaled. A 1024 x 768 page is drawn 1180 wide and made smaller, so w alone says
   nothing about the glass. small: nine keys. mid: the full page with narrower keys, an iPad of 1080 to 1340 */
const rowFit = (w, z) => w * z < 960 ? 'small' : w < 1250 ? 'mid' : 'full';
/* MORE after a tap on one of its keys: open until the second tap for a key with a cover */
const rowStays = (a, open) => a === 'guard:destr' && open;
/* DECOY's and NOISE's second line. left: how many the ship has, n: per tap, null for noise */
const cmLine = (left, n) => (n == null ? '' : 'x' + n + ' \u00b7 ') + (left == null ? '\u2014' : left + ' left');
/* what a launch brought. r: the answer {ok, want, launched}, launched null: not counted */
const cmSays = r => r.launched == null ? 'launched' : !r.launched ? 'none launched' : r.launched === r.want ? r.launched + ' launched' : r.launched < r.want ? r.launched + ' of ' + r.want : r.launched + ', set ' + r.want;
if (typeof module !== 'undefined') Object.assign(module.exports, {rowFit, cmLine, cmSays, rowSplit, rowMoment, rowStays, ROW_FOUR, ROW_NEXT});
"""

ROW_CSS = r"""
.rwx #mn{grid-template-rows:minmax(0,1fr) 112px 104px}
:is(.rwx,.rwp) #deck,#rmt{gap:6px;padding:7px}:is(.rwx,.rwp) #deck{grid-auto-rows:minmax(0,1fr)}:is(.rwx,.rwp) #deck .k,#rmt .k{grid-template-columns:1fr;grid-template-rows:38px 19px 17px;justify-items:center;align-content:center;column-gap:0;padding:3px 2px 2px;text-align:center}
:is(.rwx,.rwp) #deck .k .wl,#rmt .k .wl{grid-row:1;width:37px;height:37px;margin:0}:is(.rwx,.rwp) #deck .k .wl .ic,#rmt .k .wl .ic{width:26px;height:26px}:is(.rwx,.rwp) #deck .k>span,#rmt .k>span{font-size:16px;line-height:18px;align-self:center;white-space:nowrap;max-width:100%}:is(.rwx,.rwp) #deck .k small,#rmt .k small{font-size:14px;line-height:16px;align-self:center;max-width:100%;overflow:hidden;text-overflow:ellipsis}:is(.rwx,.rwp) #deck .k .lp,#rmt .k .lp{right:8px;top:7px;width:16px;height:5px}
:is(.rwx,.rwp) #deck .ml{background:linear-gradient(180deg,#b5c0cb,#dfe7ee 30%,#eef3f7);box-shadow:inset 0 2px 3px #5b6570,0 0 10px #cfdce870}:is(.rwx,.rwp) #deck .ml>span{color:#0b0d10}:is(.rwx,.rwp) #deck .ml small{color:#39424b!important}:is(.rwx,.rwp) #deck .ml .wl{color:#fff;background:radial-gradient(circle at 50% 40%,#39424b,#12161a 72%)}:is(.rwx,.rwp) #deck .ml .lp{background:#f4f8fc;box-shadow:0 0 6px 2px #fff}
:is(.rwx,.rwp) #deck .gd,#rmt .gd{padding-top:10px;grid-template-rows:32px 19px 16px}:is(.rwx,.rwp) #deck .gd .wl,#rmt .gd .wl{width:31px;height:31px}:is(.rwx,.rwp) #deck .gd .wl .ic,#rmt .gd .wl .ic{width:22px;height:22px}#rmt .gd>span{font-size:14px;letter-spacing:0}:is(.rwx,.rwp) #deck .kh.none{border-radius:6px;background:#0a0c0e;box-shadow:var(--well)}
#rmt{position:absolute;right:321px;bottom:109px;z-index:20;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,112px);max-width:calc(100% - 321px);height:104px;border-radius:8px;background:linear-gradient(180deg,#0b0e11,#12161a);box-shadow:0 0 0 1px #000,0 0 0 2px #56616c,0 10px 34px 8px #000c}#rmt[hidden]{display:none}
#cmp{position:absolute;z-index:22;width:268px;padding:12px;border-radius:9px;background:linear-gradient(180deg,#1a2026,#12161a);box-shadow:0 0 0 1px #000,0 0 0 2px #56616c,0 12px 28px #000c}#cmp .h{display:block;font-size:12px;letter-spacing:.08em;color:var(--lb);text-align:center;margin-bottom:9px}#cmp .nm{display:grid;grid-template-columns:72px 1fr 72px;align-items:center;text-align:center}#cmp .nm>b{color:var(--tx);font-size:42px;line-height:56px;font-variant-numeric:tabular-nums}#cmp button{height:56px;border-radius:6px;font-size:24px;font-weight:700;color:var(--tx);background:var(--cap);box-shadow:var(--caps)}#cmp button:active{filter:brightness(.8)}#cmp .no{opacity:.35}#cmp .q{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:6px;margin-top:10px}#cmp .q button{height:50px;font-size:19px}#cmp .on{color:#0b0d10;background:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb)}
.rwm #deck{gap:5px;padding:7px 6px}.rwm #deck .k>span{font-size:14px;letter-spacing:-.01em}.rwm #deck .k small{font-size:12.5px;letter-spacing:-.01em}
.rws #mn{grid-template-columns:340px minmax(0,1fr) 300px}.rws #rmt{right:305px;max-width:calc(100% - 305px);grid-auto-columns:minmax(0,72px)}.rws #deck .k>span{font-size:13px;letter-spacing:0}.rws #deck .k small{font-size:12px}.rws #rmt .k>span{font-size:12px}.rws #rmt .k small{font-size:12px}.rws #rmt .gd>span{font-size:10px}
"""

def key_css(main_css):
    """The deck's key styles once more for the keys behind MORE."""
    return "\n".join(x.replace("#deck", "#rmt") for x in main_css.splitlines() if x.startswith("#deck .k")) + "\n"


ROW_JS = r"""
/* ---------- the keys in one row ---------- */
const RWS={m:null,up:0,free:0},RWM=document.createElement('div');let RWO=0,RWT=null,RWK='',RWF=[];RWM.id='rmt';RWM.hidden=true;Q('#mn').append(RWM);
const rowOn=()=>phOn()||!phone&&!S.port&&!RTC.contains('edge')&&!RTC.contains('tall')&&seat==='pilot'&&!foot,rowSize=()=>rowFit(Q('#mn').clientWidth,SCALE_||1),rowSmall=()=>rowSize()==='small',rowN=()=>rowSmall()?9:10;
/* halves of a pair become keys of their own */
const rowFlat=L=>L.flatMap(q=>q.sg?q.sg.map(b=>{const lit=/^press:mm-|^op:/.test(b[0])&&b[4];return[b[0],b[1],b[0]==='pick:more'?'OTHER':b[2],b[3],(lit?'ml':b[4]?'on':'')+(b[5]?' w':''),'',b[4]]}):q.html!=null?[]:[[q[1],q[2],q[3],q[4],q[5],q[6],/\bon\b/.test(q[5]||''),q[7],q[8],q[0]]]);
const rowKey=q=>[q[9]||q[0],...q.slice(0,6),q[7],q[8]];
function rowDeck(L){const F=rowFlat(L),n=rowN(),M=rowMoment(RWS,MODEL.flight.landed?'landed':CV.on?'fight':'flight',!!dn,performance.now()),X=phone?rowPhone(F,M):rowSplit(F,M,n-0),o=X.more.length;RWF=X.four;
 keys([...X.row.map(q=>q?rowKey(q):{html:'',c:'none'}),...(o?[rowKey(['row:more','x-more','MORE',RWO?'close':'more keys',RWO?'on':'','',!!RWO])]:[])],phone?4:X.row.length+(o?1:0));rowTray(X.more)}
function rowTray(L){if(RWO&&(performance.now()-RWO>8000&&!SD||!L.length))RWO=0;hide(RWM,!RWO);if(!RWO){RWK='';return}const k=L.map(q=>q[0]).join();if(k!==RWK){RWK=k;RWM.innerHTML=L.map(q=>`<button class="k" data-a="${q[0]}"><i class="wl">${ic(q[1])}</i><span></span><small></small><i class="lp"></i></button>`).join('')}
 L.forEach((q,i)=>{const e=RWM.children[i],c='k '+(q[4]||'');if(e._c!==c){e._c=c;e.className=c}put(e.children[1],q[2].replace('<wbr>',''));put(e.children[2],q[3]);cls(e.lastChild,'gn',q[5]==='g');cls(e.lastChild,'am',q[5]==='a')})}
/* true: the tap goes no further */
function rowAct(a){if(!rowOn())return false;const t=performance.now();if(a==='row:more'){RWO=RWO?0:t;L4=VT=0;soon();return true}if(t<RWS.free&&RWF.includes(a))return true;
 if(RWO){const inside=RWK.split(',').includes(a);if(!inside){RWO=0;return false}clearTimeout(RWT);if(rowStays(a,COVER.id!=='destr'&&!SD)){RWO=t;return false}RWT=setTimeout(()=>{RWO=0;VT=0},180)}return false}
/* ---------- DECOY and NOISE: a tap launches, DECOY held opens the number ---------- */
const CMR={decoy:{},noise:{}},CMP={el:null,n:null,t:0};
const cmSet=()=>CMP.n!=null?CMP.n:(MODEL.decoys||{}).n||1;
function cmPost(b){return fetch(api('/api/telemetry/decoys'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(r=>r.json()).catch(()=>({ok:false,status:'OFFLINE'}))}
function cmSay(k,m,bad,ms){const R=CMR[k],id=R.id=(R.id||0)+1;R.m=m;R.bad=bad;if(ms)setTimeout(()=>{if(R.id===id){R.m=null;soon();VT=0}},ms);VT=0;soon()}
function cmTap(k){if(GH0.x){GH0.x=0;return}if(CMP.el)return cmClose();if(!CMR[k])return;HITK[k]=performance.now()+900;cmSay(k,'launching',false,0);const q=CMR[k].id;
 cmPost({[k]:1}).then(r=>{/* a later tap has the line */if(CMR[k].id===q)cmSay(k,r.ok?cmSays(r):pipMsg(r.status).toLowerCase(),!r.ok||r.launched!=null&&r.launched!==r.want,3000)})}
/* the keys for the row, only for launchers the ship has */
function cmKeys(){const c=MODEL.cm||{},key=(k,l,n)=>c[k]==null?[]:[[k,'cm:'+k,'x-'+k,l,CMR[k].m||cmLine(c[k],n),(CMR[k].bad||!c[k]?'w':'')+(k==='decoy'&&CMP.el?' on':''),'']];return[...key('decoy','DECOY',cmSet()),...key('noise','NOISE',null)]}
function cmSend(){clearTimeout(CMP.t);CMP.t=0;const n=CMP.n;if(n==null)return;cmPost({set:n}).then(r=>{if(!r.ok)cmSay('decoy',pipMsg(r.status).toLowerCase(),true,3000);else if(MODEL.decoys)MODEL.decoys.n=n;if(CMP.n===n)CMP.n=null})}
function cmClose(){if(!CMP.el)return;CMP.el.remove();CMP.el=null;if(CMP.t)cmSend();VT=0;soon()}
function cmDraw(){const n=cmSet(),M=(MODEL.decoys||{}).most||10,b=(v,t,c)=>`<button type="button" data-a="cn:${v}" class="${c||''}">${t}</button>`;CMP.el.innerHTML=`<b class="h">DECOYS PER TAP</b><div class="nm">${b('-','\u2212',n<=1?'no':'')}<b>${n}</b>${b('+','+',n>=M?'no':'')}</div><div class="q">${[1,2,3,5,M].map(v=>b(v,v,v===n?'on':'')).join('')}</div>`}
function cmOpen(){const k=[...RT.querySelectorAll('[data-a="cm:decoy"]')].find(e=>e.getClientRects().length);if(!k)return;CMP.el=document.createElement('div');CMP.el.id='cmp';const m=Q('#mn'),a=m.getBoundingClientRect(),r=k.getBoundingClientRect(),z=a.width/m.clientWidth||1;m.append(CMP.el);cmDraw();
 const w=CMP.el.offsetWidth,x=(r.left+r.width/2-a.left)/z-w/2;CMP.el.style.left=Math.max(6,Math.min(m.clientWidth-w-6,x))+'px';CMP.el.style.bottom=(a.bottom-r.top)/z+8+'px';VT=0;soon()}
/* minus and plus stay open, a quick pick closes. Sent when you stop */
function cmPick(v){if(!CMP.el)return;const M=(MODEL.decoys||{}).most||10,n=v==='-'?cmSet()-1:v==='+'?cmSet()+1:+v;CMP.n=Math.max(1,Math.min(M,n));clearTimeout(CMP.t);if(v==='-'||v==='+'){CMP.t=setTimeout(cmSend,900);cmDraw();VT=0;soon()}else{CMP.t=1;cmClose()}}
addEventListener('pointerdown',e=>{if(CMP.el&&!e.composedPath().some(x=>x===CMP.el||x.dataset&&x.dataset.a==='cm:decoy'))cmClose()},true);
function rowStep(){if(CMP.el&&(!rowOn()||!MODEL.live))cmClose();const on=rowOn()&&!(S.life!=='ok');RTC.toggle('rwx',on&&!phone);RTC.toggle('rwp',on&&phone);if(!phone){const z=rowSize();RTC.toggle('rws',on&&z==='small');RTC.toggle('rwm',on&&z==='mid')}if(!on&&RWO){RWO=0;hide(RWM,true)}return on}
"""
