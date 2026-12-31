"""MAIN's keys in one row, on a tablet lying down: six places that never change, four that fit the moment, the rest behind MORE.

The keys are the ones the deck had before, taken from the same list. Nothing is sent that the deck didn't send."""

ROW_MODEL_JS = r"""
/* The four keys of a moment, in this order. The one place to change them. Left out where a ship lacks one, the next in ROW_NEXT moves up */
const ROW_FOUR = {
  flight: ['press:qt', 'press:gear', 'press:ping', 'press:atc'],
  fight: ['press:qt', 'press:coupled', 'pg:p', 'press:ping'],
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
/* MORE after a tap on one of its keys: open until the second tap for a key with a cover */
const rowStays = (a, open) => a === 'guard:destr' && open;
if (typeof module !== 'undefined') Object.assign(module.exports, {rowSplit, rowMoment, rowStays, ROW_FOUR, ROW_NEXT});
"""

ROW_CSS = r"""
.rwx #mn{grid-template-rows:minmax(0,1fr) 112px 104px}
.rwx #deck,#rmt{gap:6px;padding:7px}.rwx #deck{grid-auto-rows:minmax(0,1fr)}.rwx #deck .k,#rmt .k{grid-template-columns:1fr;grid-template-rows:38px 19px 17px;justify-items:center;align-content:center;column-gap:0;padding:3px 2px 2px;text-align:center}
.rwx #deck .k .wl,#rmt .k .wl{grid-row:1;width:37px;height:37px;margin:0}.rwx #deck .k .wl .ic,#rmt .k .wl .ic{width:26px;height:26px}.rwx #deck .k>span,#rmt .k>span{font-size:16px;line-height:18px;align-self:center;white-space:nowrap;max-width:100%}.rwx #deck .k small,#rmt .k small{font-size:14px;line-height:16px;align-self:center;max-width:100%;overflow:hidden;text-overflow:ellipsis}.rwx #deck .k .lp,#rmt .k .lp{right:8px;top:7px;width:16px;height:5px}
.rwx #deck .ml{background:linear-gradient(180deg,#b5c0cb,#dfe7ee 30%,#eef3f7);box-shadow:inset 0 2px 3px #5b6570,0 0 10px #cfdce870}.rwx #deck .ml>span{color:#0b0d10}.rwx #deck .ml small{color:#39424b!important}.rwx #deck .ml .wl{color:#fff;background:radial-gradient(circle at 50% 40%,#39424b,#12161a 72%)}.rwx #deck .ml .lp{background:#f4f8fc;box-shadow:0 0 6px 2px #fff}
.rwx #deck .gd,#rmt .gd{padding-top:10px;grid-template-rows:32px 19px 16px}.rwx #deck .gd .wl,#rmt .gd .wl{width:31px;height:31px}.rwx #deck .gd .wl .ic,#rmt .gd .wl .ic{width:22px;height:22px}#rmt .gd>span{font-size:14px;letter-spacing:0}.rwx #deck .kh.none{border-radius:6px;background:#0a0c0e;box-shadow:var(--well)}
#rmt{position:absolute;right:321px;bottom:109px;z-index:20;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,112px);max-width:calc(100% - 321px);height:104px;border-radius:8px;background:linear-gradient(180deg,#0b0e11,#12161a);box-shadow:0 0 0 1px #000,0 0 0 2px #56616c,0 10px 34px 8px #000c}#rmt[hidden]{display:none}
.rws #mn{grid-template-columns:340px minmax(0,1fr) 300px}.rws #rmt{right:305px;max-width:calc(100% - 305px);grid-auto-columns:minmax(0,72px)}.rws #deck .k>span{font-size:13px;letter-spacing:0}.rws #deck .k small{font-size:12px}.rws #rmt .k>span{font-size:12px}.rws #rmt .k small{font-size:12px}.rws #rmt .gd>span{font-size:10px}
"""

def key_css(main_css):
    """The deck's key styles once more for the keys behind MORE."""
    return "\n".join(x.replace("#deck", "#rmt") for x in main_css.splitlines() if x.startswith("#deck .k")) + "\n"


ROW_JS = r"""
/* ---------- the keys in one row ---------- */
const RWS={m:null,up:0,free:0},RWM=document.createElement('div');let RWO=0,RWT=null,RWK='',RWF=[];RWM.id='rmt';RWM.hidden=true;Q('#mn').append(RWM);
const rowOn=()=>!phone&&!S.port&&!RTC.contains('edge')&&!RTC.contains('tall')&&seat==='pilot'&&!foot,/* the page is scaled down on a small tablet: 1024 wide counts 1079 */rowSmall=()=>{const m=Q('#mn');return m.clientWidth<1150},rowN=()=>rowSmall()?9:10;
/* halves of a pair become keys of their own */
const rowFlat=L=>L.flatMap(q=>q.sg?q.sg.map(b=>{const lit=/^press:mm-|^op:/.test(b[0])&&b[4];return[b[0],b[1],b[0]==='pick:more'?'OTHER':b[2],b[3],(lit?'ml':b[4]?'on':'')+(b[5]?' w':''),'',b[4]]}):q.html!=null?[]:[[q[1],q[2],q[3],q[4],q[5],q[6],/\bon\b/.test(q[5]||''),q[7],q[8],q[0]]]);
const rowKey=q=>[q[9]||q[0],...q.slice(0,6),q[7],q[8]];
function rowDeck(L){const F=rowFlat(L),n=rowN(),M=rowMoment(RWS,MODEL.flight.landed?'landed':CV.on?'fight':'flight',!!dn,performance.now()),X=rowSplit(F,M,n-0),o=X.more.length;RWF=X.four;
 keys([...X.row.map(q=>q?rowKey(q):{html:'',c:'none'}),...(o?[rowKey(['row:more','x-more','MORE',RWO?'close':'more keys',RWO?'on':'','',!!RWO])]:[])],X.row.length+(o?1:0));rowTray(X.more)}
function rowTray(L){if(RWO&&(performance.now()-RWO>8000&&!SD||!L.length))RWO=0;hide(RWM,!RWO);if(!RWO){RWK='';return}const k=L.map(q=>q[0]).join();if(k!==RWK){RWK=k;RWM.innerHTML=L.map(q=>`<button class="k" data-a="${q[0]}"><i class="wl">${ic(q[1])}</i><span></span><small></small><i class="lp"></i></button>`).join('')}
 L.forEach((q,i)=>{const e=RWM.children[i],c='k '+(q[4]||'');if(e._c!==c){e._c=c;e.className=c}put(e.children[1],q[2].replace('<wbr>',''));put(e.children[2],q[3]);cls(e.lastChild,'gn',q[5]==='g');cls(e.lastChild,'am',q[5]==='a')})}
/* true: the tap goes no further */
function rowAct(a){if(!rowOn())return false;const t=performance.now();if(a==='row:more'){RWO=RWO?0:t;L4=VT=0;soon();return true}if(t<RWS.free&&RWF.includes(a))return true;
 if(RWO){const inside=RWK.split(',').includes(a);if(!inside){RWO=0;return false}clearTimeout(RWT);if(rowStays(a,COVER.id!=='destr'&&!SD)){RWO=t;return false}RWT=setTimeout(()=>{RWO=0;VT=0},180)}return false}
function rowStep(){const on=rowOn()&&!(S.life!=='ok');RTC.toggle('rwx',on);RTC.toggle('rws',on&&rowSmall());if(!on&&RWO){RWO=0;hide(RWM,true)}return on}
"""
