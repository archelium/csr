"""The Catalog: every ship, ship gun, part, weapon, attachment and piece of armor with its technical specs, a list and a page each.
Desktop only. Opened from the menu and from every place in CSR that names one, with data-item="class" (ships too).

The numbers are sc_specs.json's (see sc_specs.py). answer() is what /api/specs sends, fetched when the first page needs it.
ITEMS_MODEL_JS is plain and tested with node. Peak damage stands only where it is a plain product: bursts, charged shots and
several pellets show their parts instead. Sums over a ship leave out what depends on how its power is set."""
import gzip
import hashlib
import json
import os
import threading

import sc_specs

SPECS = sc_specs.Specs(lambda: sc_specs.default_path(os.path.dirname(os.path.abspath(__file__))))
# another version of the game to test builds on, when CSR comes with one
OTHER = sc_specs.Specs(lambda: os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_specs_ptu.json"))
_LOCK, _GZ = threading.Lock(), {}


def facets(d, shown):
    """{"facets", "facet", "about"} of sc_facets.json: the words to filter by (tools/build_facets.py). shown: the ships on the page."""
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_facets.json"), encoding="utf-8") as fh:
            f = json.load(fh)
        return {"facets": f["facets"], "facet": {c: n for c, n in f["of"].items() if c in d["of"]}, "about": {c: s for c, s in f["ships"].items() if c in shown}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"facets": [], "facet": {}, "about": {}}


def concepts(path=None, ships=()):
    """{"fetched", "ships"} of sc_concepts.json: announced, not in the game (tools/build_concepts.py). Without the ones in ships."""
    try:
        with open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_concepts.json"), encoding="utf-8") as fh:
            d = json.load(fh)
        return {"fetched": str(d["fetched"]), "ships": {k: v for k, v in d["ships"].items() if k not in ships and v["name"]}}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {"fetched": "", "ships": {}}


def payload(ships, SPECS=SPECS, other=""):
    """ships: {class: [name, maker]}. Classes with the same name and numbers share a row, editions of a ship stay for its page's choice. Old variants of a ship with modules
    have no row, "was" says which ship they are now."""
    d, seen, out = SPECS.d, {}, {}
    was = {c: w for c, w in d.get("was", {}).items() if w[0] in d["ships"] and ships.get(w[0])}
    chosen = {e[0] for L in d.get("editions", {}).values() for e in L}
    for cls in sorted(d["ships"], key=lambda c: (len(c), c)):
        name, maker = ships.get(cls) or ("", "")
        k = json.dumps([name, {a: b for a, b in d["ships"][cls].items() if a != "load"}], sort_keys=True)
        if name and cls not in was and (k not in seen or cls in chosen):
            seen.setdefault(k, cls)
            out[cls] = [name, maker, d["ships"][cls]]
    eds = {b: [e for e in L if e[0] in out] for b, L in d.get("editions", {}).items() if b in out}
    eds = {b: L for b, L in eds.items() if len(L) > 1}
    brings = d.get("brings", {})
    mods = {c for s in out.values() for m in s[2].get("mods", ()) for c in [m[1], *m[2]]}
    rows = sc_specs.catalog(SPECS)
    named = {c: d["of"][c] for c in dict.fromkeys([p[1] for s in out.values() for p in s[2]["load"]] + [c for s in out.values() for p in s[2]["load"] if len(p) > 6 for c in p[6]] + sorted(mods | {b[1] for c in mods for b in brings.get(c, ())}) + [s[0] for r in rows for s in r[6] if d["of"][s[0]][0] != r[5]]) if c in d["of"]}
    return {"version": d.get("version", ""), "specs": d["specs"], "makers": d.get("makers", []), "rows": rows, "ships": out, "of": named, "with": d.get("with", {}), "racks": d.get("racks", {}), "brings": brings, "also": d.get("also", {}), "was": was, "eds": eds, "edOf": {e[0]: b for b, L in eds.items() for e in L}, "model": d.get("model", {}), **facets(d, out), "soon": concepts(ships=d["ships"]), "other": other}


def answer(ships, etag=None, which=""):
    """(code, body, content type, headers) for /api/specs. ships() gives payload()'s argument."""
    S = OTHER if which else SPECS
    if not S.d["specs"]:
        return 404, "{}", "application/json", None
    with _LOCK:
        if which not in _GZ:
            b = json.dumps(payload(ships(), S, "" if which or not OTHER.d["specs"] else OTHER.d.get("version", "")), ensure_ascii=False, separators=(",", ":")).encode()
            _GZ[which] = {"rev": hashlib.sha256(b).hexdigest()[:16], "gz": gzip.compress(b, 6)}
        g = _GZ[which]
    head = {"ETag": f'"{g["rev"]}"', "Cache-Control": "no-cache"}
    if etag and g["rev"] in etag:
        return 304, b"", "application/json", head
    return 200, g["gz"], "application/json; charset=utf-8", dict(head, **{"Content-Encoding": "gzip"})


ITEMS_CSS = r"""
.s-page.it-list,.s-page.it-one{height:100vh;min-height:44rem;box-sizing:border-box}
.it-g{display:grid;grid-template-columns:13rem minmax(0,1fr);gap:2.2rem;flex:1;min-height:0}.it-k{overflow:auto;scrollbar-width:thin}.it-k h2{font-size:.84rem;font-weight:var(--w-text);color:var(--lb);margin:.9rem 0 .2rem}.it-k h2:first-child{margin-top:0}
.it-k button{all:unset;box-sizing:border-box;cursor:pointer;display:flex;justify-content:space-between;width:100%;padding:.22rem .6rem;color:var(--lb)}.it-k button:hover{color:var(--tx)}.it-k button.s-sel{color:var(--tx)}.it-k button:focus-visible,.it-t tr:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-1px}.it-k small{color:var(--dm);font-size:max(12.5px,.84rem)}
.it-w{overflow:auto;min-height:0;scrollbar-width:thin}.s-page .it-w>.s-none{height:100%;min-height:16rem;box-sizing:border-box;background:none;box-shadow:none}.s-page .it-w>.s-none::before{display:none}.it-t{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}.it-t th{position:sticky;top:0;z-index:1;background:var(--bg);padding:0;font-weight:var(--w-text);text-align:left;border-bottom:1px solid var(--l3)}
.it-t th button{all:unset;cursor:pointer;display:block;box-sizing:border-box;width:100%;padding:.3rem .5rem;color:var(--lb);font-size:max(12.5px,.86rem);white-space:nowrap}.it-t th.r button{text-align:right}.it-t th button:hover,.it-t th.on button{color:var(--tx)}.it-t th.on{box-shadow:inset 0 -2px 0 var(--accent-hi)}.it-t th button:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-1px}
.it-t td{padding:.12rem .5rem;border-bottom:1px solid var(--l2);white-space:nowrap}.it-t td.r{text-align:right}.it-t td.p{width:4.4rem;padding-left:0}.it-t td.p .s-slot{width:4.2rem;height:2.1rem}.it-t td small{color:var(--lb);font-size:max(12.5px,.86rem)}.it-t tbody tr{cursor:pointer}.it-t tbody tr:hover{background:var(--hover-tint)}
.it-n{max-width:19rem;overflow:hidden;text-overflow:ellipsis}
.it-3{display:grid;grid-template-columns:21rem minmax(0,1fr) 23rem;gap:2.2rem;flex:1;min-height:0}.it-3>div{min-height:0;display:flex;flex-direction:column;gap:1.1rem;overflow:auto;scrollbar-width:thin}.it-3 .s-sec{flex:none}.it-3 .s-sec.fill{flex:1 1 12rem;min-height:12rem;display:flex;flex-direction:column}.it-3 .fill .s-bd{flex:1;min-height:0;overflow:auto;scrollbar-width:thin}
.it-pic{position:relative;flex:1 1 20rem;min-height:14rem;background:var(--one)}.it-pic .s-pic{position:absolute;inset:1rem 2rem}.it-pic .s-pic>img{width:100%;height:100%;object-fit:contain;max-width:100%;max-height:100%}
.it-f{display:grid;grid-template-columns:minmax(0,1fr) auto}.it-f>*{padding:.26rem 0;border-top:1px solid var(--l2)}.it-f>:nth-child(-n+2){border:0}.it-f span{color:var(--lb)}.it-f b{padding-left:.8rem;text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.it-f small{color:var(--dm);font-weight:var(--w-text)}.it-f .it-mv{color:var(--accent-text)}
.it-r{all:unset;box-sizing:border-box;cursor:pointer;display:grid;grid-template-columns:3.6rem minmax(0,1fr) auto;gap:.7rem;align-items:center;width:100%;min-height:2.2rem;padding:.12rem .3rem .12rem 0;border-top:1px solid var(--l2)}.it-r:first-child{border:0}.it-r:hover{background:var(--hover-tint)}.it-r:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-1px}.it-r .s-slot{width:3.6rem;height:1.9rem}
.it-r small{color:var(--lb);font-size:.84rem;display:block}.it-r .v{color:var(--lb);font-variant-numeric:tabular-nums;white-space:nowrap}.it-r .s-scale{height:.3rem;margin-top:.15rem}.it-r.s-sel{padding-left:.5rem}.it-head h1 small{font-size:1rem;font-weight:var(--w-text);color:var(--lb);margin-left:.9rem}
@media(max-width:1700px){.it-t td{padding:.12rem .3rem}.it-t th button{padding:.3rem .3rem}.it-n{max-width:13rem}.it-t td small{display:inline-block;max-width:8.5rem;overflow:hidden;text-overflow:ellipsis;vertical-align:bottom}}
@media(max-width:1500px){.it-g{gap:1.4rem}.it-3{grid-template-columns:18rem minmax(0,1fr) 20rem;gap:1.6rem}}@media(max-width:1150px){.s-page.it-list,.s-page.it-one{height:auto}.it-g,.it-3{grid-template-columns:minmax(0,1fr)}.it-3>div,.it-k,.it-w{overflow:visible}.it-w{overflow-x:auto}}
"""

ITEMS_MODEL_JS = r"""
const IT_DMG={p:'Physical',e:'Energy',d:'Distortion',t:'Thermal',b:'Biochemical',s:'Stun'}, itSum=o=>Object.values(o||{}).reduce((a,b)=>a+b,0);
// the kinds of the list: [key, title, group]
const IT_KINDS=[['ship','Ships','Vehicles'],['soon','Unreleased Ships','Vehicles'],['gun','Ship Guns','Vehicles'],['util','Mining & Utility','Vehicles'],['missile','Missiles & Bombs','Vehicles'],['rack','Missile Racks','Vehicles'],['shield','Shields','Components'],['power','Power Plants','Components'],['cooler','Coolers','Components'],['quantum','Quantum Drives','Components'],['radar','Radars','Components'],['life','Life Support','Components'],['module','Ship Modules','Components'],
  ['weapon','Weapons','Personal'],['tool','Tools & Melee','Personal'],['attachment','Attachments','Personal'],['magazine','Magazines','Personal'],['armor','All Armor','Armor'],['helmet','Helmets','Armor'],['core','Cores','Armor'],['arms','Arms','Armor'],['legs','Legs','Armor'],['undersuit','Undersuits','Armor'],['backpack','Backpacks','Armor']];
const itFires=x=>(x.modes||[]).some(m=>['single','auto','burst','charge'].includes(m.m)||m.m==='beam'&&itSum(m.dps))&&(itSum(x.dmg)||itSum(x.boom)||(x.modes||[]).some(m=>itSum(m.dps)));
// the armor of one set: pieces with the same name apart from the word for the piece. {name: {slot: class}}
const itSetName=n=>String(n||'').replace(/\\n/g,' ').replace(/\b(Armor|Core|Arms|Legs|Pants|Helmet|Backpack|Undersuit|Suit|Flight|Racing|Exploration|Base)\b/g,' ').replace(/\s+/g,' ').trim(), IT_WORN=['undersuit','legs','arms','core','helmet','backpack'];
function itSets(list){ const S={}, all=new Map(); Object.defineProperty(S,'_',{value:all}); for(const r of list) if(r.x.k==='armor') for(const [c,n] of [[r.c,r.n],...r.sk]){ const q=S[itSetName(n)]=S[itSetName(n)]||{}; all.set(c,n); if(!q[r.x.slot]) q[r.x.slot]=c; } return S; }
// what a figure wears to show one piece: the piece, the rest of its set and always an undersuit
// the parts to a piece. By its name first, then the game's own numbering: qrt_combat_medium_core_01_02_10 and ..._helmet_01_02_10 belong together,
// whatever their names are. What a color doesn't have comes from the plain set
function itSetOf(sets,slot,cls,name){ const q={...sets[itSetName(name)]}, all=sets._, m=all&&String(cls).match(new RegExp('^(.+)_'+slot+'_(\\d\\d)(.*)$')), w=itSetName(name).split(' ');
  const num=ends=>{ if(m) for(const s of ['legs','arms','core','helmet']) if(s!==slot&&!q[s]) for(const e of ends){ const c=m[1]+'_'+s+'_'+e; if(all.has(c)){ q[s]=c; break; } } };
  if(m) num([m[2]+m[3]]); for(let k=w.length-1;k>0;k--){ const s=sets[w.slice(0,k).join(' ')]; for(const p in s) if(p!=='undersuit'&&p!=='backpack'&&!q[p]) q[p]=s[p]; } if(m) num([m[2]+'_01_01','01_01_01']); return q; }
// what the menu calls the set: of the four parts of an armor, how many there are and whether all look like the piece. '' when nothing belongs to it
function itSetWord(sets,slot,cls,name){ const q={...itSetOf(sets,slot,cls,name),[slot]:cls}, P=['legs','arms','core','helmet'].filter(s=>q[s]), num=(c,s)=>c.replace('_'+s+'_','_');
  if(!P.some(s=>s!==slot)&&(slot==='backpack'||!q.backpack)) return ''; if(P.length<4) return `Set, ${P.length} of 4 Parts`;
  return P.every(s=>itSetName(sets._.get(q[s]))===itSetName(name)||num(q[s],s)===num(cls,slot))?'Full Set':'Full Set, Mixed Looks'; }
function itWear(sets,slot,cls,name){ if(slot==='undersuit') return [cls]; const q={undersuit:'cds_undersuit_01_01_01',...itSetOf(sets,slot,cls,name),[slot]:cls}; return IT_WORN.map(s=>q[s]).filter(Boolean); }
// the game's own words for a thing: {t type, d what it fires, m [smallest, largest] magnification}, of a ship {size, role, career, ground}. {} when it says nothing
const itFacet=(D,c)=>(D.about||{})[c]||(D.facets||[])[(D.facet||{})[c]]||{};
/* a rifle without damage in the files is a weapon all the same. c: its class */
const itArm=c=>/_(rifle|smg|lmg|hmg|shotgun|sniper|pistol|crossbow|special)_/.test(c||'');
const itKind=(x,c)=>x.k==='armor'?x.slot:x.k==='utility'||x.k==='gun'&&!(x.modes||[]).length&&x.t!=='Rocket'?'util':x.k==='weapon'?(itArm(c)||itFires(x)&&!/extinguisher/.test(c||'')?'weapon':'tool'):x.k;
// peak damage a second, only where it is a plain product. The same rule as sc_specs.py
function itDps(x){ const m=(x.modes||[])[0]||{}; return m.m==='beam'?itSum(m.dps)||null:!['single','auto'].includes(m.m)||(m.x||1)!==1||!itSum(x.dmg)?null:itSum(x.dmg)*m.rpm/60; }
const itShot=x=>(itSum(x.dmg)||itSum(x.boom))*(((x.modes||[])[0]||{}).x||1)||null;
const itN=(v,d=0)=>v==null?'':(+v).toLocaleString('en-US',{maximumFractionDigits:d}), itNum=v=>itN(v,Math.abs(v)<10?2:Math.abs(v)<100?1:0);
// the columns of a kind: [title, value of (specs, ship), text]. The first one is what a kind is compared by
const IT_COLS={
  ship:[['SCM, m/s',s=>s.scm],['Boost, m/s',s=>s.boost],['Top Speed, m/s',s=>s.max],['Pitch, \u00b0/s',s=>(s.turn||[])[0]],['Roll, \u00b0/s',s=>(s.turn||[])[2]],['Armor, HP',s=>s.armor],['Mass, t',s=>s.kg&&s.kg/1000]],
  soon:[['Length, m',x=>(x.dim||[])[0]],['Crew',x=>(x.crew||[]).slice(-1)[0]],['Cargo, SCU',x=>x.scu]],
  gun:[['Peak Damage, /s',itDps],['Per Shot',itShot],['Shots, /min',x=>((x.modes||[])[0]||{}).rpm],['Range, m',x=>x.range],['Shot Speed, m/s',x=>x.v]],
  missile:[['Damage',x=>itSum(x.boom)||null],['Speed, m/s',x=>x.v],['Lock Range, m',x=>(x.lock||[])[1]],['Lock Time, s',x=>x.locktime]],
  shield:[['Shield, HP',x=>x.shield],['Recharge, HP/s',x=>x.regen],['Back After Break, s',x=>x.down],['Power, Segments',x=>x.use],['EM',x=>x.em]],
  power:[['Power, Segments',x=>x.make],['EM',x=>x.em],['Health, HP',x=>x.hp]],cooler:[['Coolant, /s',x=>x.cool],['Power, Segments',x=>x.use],['IR',x=>x.ir],['EM',x=>x.em]],
  quantum:[['Speed, Mm/s',x=>x.speed&&x.speed/1e6],['Cooldown, s',x=>x.wait],['EM',x=>x.em]],radar:[['Aim Assist, m',x=>x.aim],['Power, Segments',x=>x.use],['EM',x=>x.em]],life:[['Power, Segments',x=>x.use],['Health, HP',x=>x.hp]],
  weapon:[['Peak Damage, /s',itDps],['Per Shot',itShot],['Shots, /min',x=>((x.modes||[])[0]||{}).rpm],['Magazine',x=>x.mag],['Shot Speed, m/s',x=>x.v],['Weight, kg',x=>x.kg]],
  magazine:[['Rounds',x=>x.mag]],attachment:[['Damage, x',x=>(x.mod||{}).damage],['Sound, x',x=>(x.mod||{}).soundRadius],['Recoil, x',x=>(x.mod||{}).recoil],['Zoom, x',x=>(x.mod||{}).zoomScale||(x.mod||{}).secondZoomScale]],
  module:[['Cargo, SCU',x=>x.scu],['Medical Beds',x=>(x.beds||[])[0]],['Mass, kg',x=>x.kg],['Health, HP',x=>x.hp]],util:[['Health, HP',x=>x.hp],['Mass, kg',x=>x.kg]],rack:[['Health, HP',x=>x.hp]],tool:[['Weight, kg',x=>x.kg]],
  suit:[['Damage Reduction, %',x=>(x.cut||{}).p],['Coldest, \u00b0C',x=>(x.temp||[])[0]],['Hottest, \u00b0C',x=>(x.temp||[])[1]],['Radiation, REM',x=>x.rad],['Weight, kg',x=>x.kg]]};
const itCols=k=>IT_COLS[k]||IT_COLS.suit;
const IT_LOW=new Set(['Back After Break, s','EM','IR','Lock Time, s','Cooldown, s','Mass, t','Mass, kg','Weight, kg','Price, aUEC','Coldest, \u00b0C','Sound, x','Recoil, x']), itLow=(k,t)=>IT_LOW.has(t)||t==='Power, Segments'&&k!=='power';     // here less is better, sorted that way first
// the sections of an item's page: [[title, [[label, value, unit]]]]
function itFacts(x){
  const m=(x.modes||[])[0]||{}, A=[], add=(t,L)=>{ L=L.filter(r=>r[1]!==''&&r[1]!=null); if(L.length) A.push([t,L]); }, mix=o=>Object.entries(o||{}).map(([k,v])=>[IT_DMG[k],itNum(v)]), dps=itDps(x);
  if(itFires(x)&&x.k!=='utility'){
    const D=mix(x.dmg), other=(x.modes||[]).slice(1).filter(q=>q.dmg||q.hot&&q.dps), hot=q=>q.hot?`, From ${q.hot}% Heat`:'';
    add('Damage',[['Peak Damage per Second',dps&&itN(dps)],[(m.x||1)>1?'Per Pellet':'Per Shot',itSum(x.dmg)?itNum(itSum(x.dmg)):''],['Pellets',(m.x||1)>1?m.x:''],['Type',D.length===1?D[0][0]:''],...(D.length>1?D:[]),['Explosion',itSum(x.boom)?itNum(itSum(x.boom)):''],['Explosion Type',Object.keys(x.boom||{}).length===1?mix(x.boom)[0][0]:''],['Fully Charged',m.full&&'x '+itNum(m.full)],...other.map(q=>[(q.dps?'Beam':(q.x||1)>1?`${q.x} Pellets, Each`:q.hot?'Per Shot':'Second Mode')+hot(q),itNum(itSum(q.dmg||q.dps)),q.dps?'/s':''])]);
    add('Firing',[...(x.modes||[]).filter(q=>q.m!=='heal').map((q,i,a)=>[{single:a.length>1?'Single':'Rate of Fire',auto:a.length>1?'Automatic':'Rate of Fire',burst:`Burst of ${q.n}`,charge:'Charge Time',beam:'Beam Reach'}[q.m]+(q.hot?hot(q):a.filter(z=>z.m===q.m&&!z.hot).length>1&&q.m!=='burst'?` ${i+1}`:''),q.m==='charge'?itNum(q.charge):q.m==='beam'?[...new Set(q.range||[])].map(itNum).join(' to '):q.rpm?itN(q.rpm):'One Pull',q.m==='charge'?'s':q.m==='beam'?'m':q.rpm?'shots/min':'']),['Pause Between Bursts',m.m==='burst'?itNum(m.wait):'','s']]);
    add('Reach',[['Range',itN(x.range),'m'],['Shot Speed',itN(x.v),'m/s'],['Full Damage Up To',x.drop&&itN(x.drop[0]),'m'],['Loss After That',x.drop&&itN(x.drop[1],3),'per m'],['Lowest Damage',x.drop&&itNum(x.drop[2])]]);
    add(x.cap?'Capacitor':'Ammo',x.cap?[['Shots Held',itN(x.cap)],['Recharge',itNum(x.regen),'shots/s'],['Recharge Delay',itNum(x.wait),'s']]:[['Rounds',x.mag&&itN(x.mag)]]);
  }
  if(x.k==='missile'){ add('Damage',[['Explosion',itN(itSum(x.boom))],...(mix(x.boom).length>1?mix(x.boom):[['Type',(mix(x.boom)[0]||[])[0]]])]); add('Guidance',[['Seeker',{CrossSection:'Cross Section',Infrared:'Infrared',Electromagnetic:'Electromagnetic'}[x.seek]||''],['Lock Range',x.lock&&x.lock[1]?`${itN(x.lock[0]||0)} to ${itN(x.lock[1])}`:'','m'],['Lock Time',itNum(x.locktime||null)||'','s']]); add('Flight',[['Speed',itN(x.v),'m/s'],['Arms After',x.arm&&itNum(x.arm),'s']]); }
  if(x.k==='shield') add('Shield',[['Strength',itN(x.shield),'HP'],['Recharge',itN(x.regen),'HP/s'],['Pause After Damage',itNum(x.hurt),'s'],['Back After Break',itNum(x.down),'s']]);
  if(x.k==='quantum') add('Quantum Travel',[['Speed',itN(x.speed/1e6),'Mm/s'],['Cooldown',itNum(x.wait),'s']]);
  if(x.k==='radar') add('Radar',[['Aim Assist Up To',itN(x.aim),'m']]);
  if(x.k==='module') add('Module',[['Cargo',itN(x.scu),'SCU'],[`Medical Beds, Tier ${(x.beds||[])[1]}`,itN((x.beds||[])[0])]]);
  if(x.mod) add('Changes',Object.entries(x.mod).map(([k,v])=>[{damage:'Damage',soundRadius:'Sound',recoil:'Recoil',fireRate:'Fire Rate',projectileSpeed:'Shot Speed',min:'Smallest Spread',max:'Largest Spread',firstAttack:'First Shot Spread',attack:'Spread per Shot',decay:'Spread Recovery',zoomScale:'Zoom',secondZoomScale:'Second Zoom',zoomTimeScale:'Time to Aim',ammoCost:'Ammo per Shot',heatGeneration:'Heat'}[k]||'', 'x '+itNum(v)]).filter(r=>r[0]));
  if(x.k==='magazine') add('Magazine',[['Rounds',itN(x.mag)]]);
  if(x.k==='armor'){ const c=x.cut||{}, v=Object.values(c), one=v.length>4&&['p','e','d','t','b'].every(k=>c[k]===c.p);
    add('Protection',one?[['Damage Reduction',itNum(c.p),'%'],['Stun',c.s!==c.p?itNum(c.s||0):'','%']]:Object.entries(c).map(([k,q])=>[IT_DMG[k],itNum(q),'%']));
    add('Climate',[['Temperature',x.temp?`${itN(x.temp[0]||0)} to ${itN(x.temp[1]||0)}`:'','\u00b0C'],['Radiation',itN(x.rad),'REM'],['Scrub Rate',itNum(x.scrub),'REM/s']]);
    add('Fit',[['Class',{L:'Light',M:'Medium',H:'Heavy'}[x.w]||''],['Fits Cores',x.cores?[...x.cores].map(q=>({L:'Light',M:'Medium',H:'Heavy'}[q])).join(', '):'']]); }
  add('Power & Signature',[['Power Made',x.make&&itN(x.make),'segments'],['Coolant Made',x.cool&&itN(x.cool),'/s'],['Power Use',x.use&&itN(x.use),'segments'],['EM',x.em&&itN(x.em)],['IR',x.ir&&itN(x.ir)]]);
  const own=!['module','armor','weapon','attachment','magazine'].includes(x.k); add('Body',[['Size',own&&x.s!=null?'S'+x.s:''],['Health',x.hp&&itN(x.hp),'HP'],[own?'Mass':'Weight',x.kg&&itNum(x.kg),'kg']]);
  return A;
}
// what an edition has other than the standard ship: [[part of the standard, part of the edition, slots]], "" for an empty slot. Mounts are left out,
// parts that only sit in a slot with another name are no difference
function itEdParts(a,b,specOf){ const A=new Map(a.load.map(p=>[p[0],p[1]])), B=new Map(b.load.map(p=>[p[0],p[1]])), M=new Map(); for(const m of a.mods||[]) A.set(m[0],m[1]); for(const m of b.mods||[]) B.set(m[0],m[1]); const k=c=>(specOf(c)||{}).k, only=(X,Y)=>[...X].filter(([s,c])=>c&&!Y.has(s)), lone=only(B,A);
  only(A,B).forEach(([s,c])=>{ const same=lone.findIndex(q=>q[1]===c), i=same<0?lone.findIndex(q=>k(q[1])===k(c)):same; if(i>=0){ B.set(s,lone[i][1]); B.delete(lone[i][0]); lone.splice(i,1); } });
  for(const s of new Set([...A.keys(),...B.keys()])){ const x=A.get(s)||'', y=B.get(s)||''; if(x===y||(k(y)||k(x))==='mount') continue; const e=M.get(x+'|'+y)||[x,y,0]; e[2]++; M.set(x+'|'+y,e); } return [...M.values()]; }
// the values of a ship's page that differ from the standard one's: {"section|label": the standard's value, "" when it has none}
function itEdMoved(A,B){ const W=new Map(A.flatMap(([t,L])=>L.map(r=>[t+'|'+r[0],r[1]]))), M={}; for(const [t,L] of B) for(const r of L){ const k=t+'|'+r[0]; if(W.get(k)!==r[1]) M[k]=W.has(k)?W.get(k):''; } return M; }
// the edition a search means: the first one that has all words when the ship itself hasn't. null: the ship
// what a search shows of a row. "warden backpack" means all of it: the row. "first legion" means some of its looks: each of them, as a row of its own
const itFound=(r,q,more='')=>{ const has=n=>q.every(w=>(n+' '+r.m+' '+r.cl+' '+(r.old||'')+' '+more).toLowerCase().includes(w)); if(!q.length) return [r]; const own=has(r.n), L=r.sk.filter(s=>has(s[1])); return own&&2*L.length>=r.sk.length?[r]:(own?[r]:[]).concat(L.map(([c,n])=>({...r,c,n:n.replace(/\\n/g,' ').trim(),sk:[],of:r}))); };
const itEdHit=(r,q)=>{ const has=t=>q.every(w=>t.toLowerCase().includes(w)); return !r.ed||!q.length||has(r.n+' '+r.m)?null:(r.ed.find(e=>has(r.n+' '+r.m+' '+e[1]+' '+e[2]+' '+(e[3]||'')))||[null])[0]; };
// what is announced about a ship that isn't in the game
function itSoonFacts(x){ const d=x.dim||[], c=x.crew||[]; return [['Status',x.state],['Role',x.role],['Size',x.size],['Length',itN(d[0]),'m'],['Width',itN(d[1]),'m'],['Height',itN(d[2]),'m'],['Crew',c.length?c.map(n=>itN(n)).join(' to '):''],['Cargo',itN(x.scu),'SCU']].filter(r=>r[1]); }
// a ship's page: its own numbers and the plain sums over its stock parts
function itShipFacts(s,specOf){
  const L=s.load.map(p=>specOf(p[1])).filter(Boolean), sum=k=>L.reduce((a,x)=>a+(x[k]||0),0), A=[], add=(t,R)=>{ R=R.filter(r=>r[1]!==''&&r[1]!=null); if(R.length) A.push([t,R]); }, G=L.filter(x=>x.k==='gun'&&itFires(x)), open=G.filter(x=>itDps(x)==null).length, dps=G.reduce((a,x)=>a+(itDps(x)||0),0);
  const bub=L.filter(x=>x.k==='shield');
  add('Flight',[['SCM Speed',s.scm&&itN(s.scm),'m/s'],['Boost',s.boost&&itN(s.boost),'m/s'],['Top Speed',s.max&&itN(s.max),'m/s'],['Pitch',s.turn&&itNum(s.turn[0]),'\u00b0/s'],['Yaw',s.turn&&itNum(s.turn[1]),'\u00b0/s'],['Roll',s.turn&&itNum(s.turn[2]),'\u00b0/s'],['Mass',s.kg&&itN(s.kg/1000,1),'t']]); if(s.walk) add('On Foot',[['Walking',itNum(s.walk[0]),'m/s'],['Running',itNum(s.walk[1]),'m/s']]);
  add('Defense',[['Shield',bub.length?itN(sum('shield')):'','HP'],['Armor',s.armor&&itN(s.armor),'HP'],['Hull, '+itPart((s.hull||[])[0]),s.hull&&itN(s.hull[1]),'HP']]);
  add('Firepower, All Guns',[['Peak Damage per Second',dps?itN(dps):''],['Guns Not Counted',open||'']]);
  add('Power',[['Power Made',itN(sum('make')||null),'segments'],['Parts at Full Use',itN(sum('use')||null),'segments'],['Coolant Made',itN(sum('cool')||null),'/s']]);
  add('Fuel',[['Hydrogen',s.fuel&&s.fuel[0]?itNum(s.fuel[0]):'','SCU'],['Quantum',s.fuel&&s.fuel[1]?itNum(s.fuel[1]):'','SCU']]);
  return A;
}
const itPart=n=>String(n||'').replace(/^hardpoint_/i,'').replace(/_/g,' ').replace(/([a-z])([A-Z])/g,'$1 $2').replace(/\b[a-z]/g,c=>c.toUpperCase());
// the stock parts of a ship, the same ones of a kind together: [[class, count, spec]]
function itStock(s,specOf){ const M=new Map(), ord=['gun','utility','missile','rack','shield','power','cooler','quantum','radar','life']; for(const p of s.load){ const x=specOf(p[1]); if(x&&ord.includes(x.k)){ const e=M.get(p[1])||[p[1],0,x]; e[1]++; M.set(p[1],e); } } return [...M.values()].sort((a,b)=>ord.indexOf(a[2].k)-ord.indexOf(b[2].k)||b[2].s-a[2].s); }
// ships with an open slot for something of this kind and size: [[ship class, slots]]
function itFits(ships,x,specOf,cls){ const R=[]; if(x.k==='module'){ for(const c in ships){ const n=(ships[c][2].mods||[]).filter(m=>m[2].includes(cls)).length; if(n) R.push([c,n]); } return R; } if(x.own||x.s==null) return R; for(const c in ships){ const n=ships[c][2].load.filter(p=>!p[4]&&p[2]<=x.s&&x.s<=p[3]&&(specOf(p[1])||{}).k===x.k).length; if(n) R.push([c,n]); } return R; }
function itSort(rows,col,up){ const v=r=>col?col[1](r.x,r):r.n; return rows.slice().sort((a,b)=>{ const p=v(a), q=v(b); if(p==null||p==='') return q==null||q===''?a.n.localeCompare(b.n):1; if(q==null||q==='') return -1; return (typeof p==='string'?p.localeCompare(q):p-q)*(up?1:-1)||a.n.localeCompare(b.n); }); }
if(typeof module!=='undefined') module.exports={itFacet,itKind,itDps,itShot,itFacts,itShipFacts,itStock,itFits,itSort,itCols,itSum,itSoonFacts,itEdParts,itEdMoved,itEdHit,IT_KINDS};
"""

ITEMS_JS = r"""
// ==== catalog ====
const IT={d:null,err:'',wait:null,kind:'ship',q:'',sort:null,up:false,sel:null,back:null};
const itRead=d=>{ const by=d.by={}, of=d.of; d.list=[];
    d.rows=d.rows.filter(r=>!/^kegr_fire_extinguisher_01_(igniter|mag)$/.test(r[0]));      // a second one with the same name and model, and a canister the game's files give a battery's model. Neither is sold
    const pick=new Set(Object.values(d.ships||{}).flatMap(s=>s[2].load.flatMap(p=>p[6]||[])));      // made for one ship, but there you choose it
    for(const [c,n,m,cl,g,i,sk] of d.rows){ const r={c,n,m:(d.makers[m]||'').replace(/^Unknown$/i,''),cl,g,x:d.specs[i],sk,k:itKind(d.specs[i],c)}; d.list.push(r); by[c]=r; sk.forEach(s=>{ by[s[0]]=r; }); if(r.x.own&&!pick.has(c)) d.list.pop(); }
    for(const c in of) if(!by[c]&&of[c][1]) by[c]={c,n:of[c][1],m:d.makers[of[c][2]]||'',cl:of[c][3]||'',g:of[c][4]||'',x:d.specs[of[c][0]],sk:[],k:itKind(d.specs[of[c][0]]),off:1};
    for(const c in d.ships){ const [n,m,x]=d.ships[c], r={c,n,m,cl:'',g:'',x,sk:[],k:'ship'}; if(!(d.edOf||{})[c]||d.edOf[c]===c) d.list.push(r); by[c]=r; }
    for(const c in d.was||{}){ const [b,,n]=d.was[c]; if(by[b]) by[b].old=(by[b].old||'')+' '+n; }      // the names it had before, for the search
    for(const b in d.eds||{}) by[b].ed=d.eds[b].map(e=>[...e,by[e[0]].n]);
    for(const c in (d.soon||{}).ships||{}) if(!by[c]){ const x=d.soon.ships[c], r={c,n:x.name,m:x.maker||'',cl:'',g:'',x,sk:[],k:'soon'}; d.list.push(r); by[c]=r; }
    d.spec=c=>of[c]?d.specs[of[c][0]]:by[c]&&by[c].x; return d; };
const itLoad=()=>IT.wait=IT.wait||fetch('/api/specs').then(r=>r.ok?r.json():Promise.reject()).then(d=>IT.d=itRead(d)).catch(()=>{ IT.wait=null; IT.err='Specs could not be loaded.'; });
const itCls=c=>{ c=String(c||'').toLowerCase(); const d=IT.d, now=q=>((d.was||{})[q]||[q])[0]; c=now(d.also[c]||c); if(d.by[c]) return c; for(let q=c;q.includes('_');){ q=now(q.slice(0,q.lastIndexOf('_'))); if(d.ships[q]) return q; } return null; };
const itOpen=(c,back)=>{ IT.sel=String(c||'').toLowerCase()||null; IT.back=back===undefined?(section==='items'?IT.back:section):back; gotoSec('items'); };
const itPic=(r,o={})=>r.k==='soon'?picHtml('concept',r.c,{sil:'ship',...o}):r.k==='ship'?picHtml('ship',r.c,{sil:'ship',...o}):picHtml('item',r.c,{sil:IT_SIL[r.k]||'item',...o});
const IT_SIL={gun:'shipgun',util:'mining',missile:'shipgun',rack:'shipgun',shield:'shield',power:'power',cooler:'cooler',quantum:'drive',weapon:'rifle',tool:'item',attachment:'optic',magazine:'mag',helmet:'helmet',core:'core',arms:'arms',legs:'legs',undersuit:'suit',backpack:'backpack'};
const itSlot=r=>`<span class="s-slot">${itPic(r)}</span>`, itBp=r=>{ const C=new Set([r.c,...r.sk.map(s=>s[0])]); return bpAll().filter(b=>C.has((b[2]||'').toLowerCase())); };
const itSub=r=>[r.m,r.x.s!=null&&!['ship','module','weapon','tool','attachment','magazine'].includes(r.k)&&r.x.k!=='armor'?'Size '+r.x.s:'',r.cl,r.g?'Grade '+r.g:'',r.x.own?'Made for One Ship':''].filter(Boolean).join(', ');
// your record of a ship. One that was several ships before has the hours of all of them, all: each with its own
const itFlown=c=>{ const mine=s=>{ const k=String(s.c||'').toLowerCase(); return k===c||k&&itCls(k)===c; }, L=shipsOf().list; if(!(IT.d.by[c]||{}).old) return L.find(mine); const A=L.filter(mine); return A.length>1?{...A[0],h:A.reduce((a,s)=>a+s.h,0),all:A}:A[0]; };
function secItems(){
  wgNeed();
  if(!IT.d){ $('#content').innerHTML=`<div class="s-page">${headBox('Catalog')}<div class="s-empty">${IT.err||'Loading'}</div></div>`; if(!IT.err) itLoad().then(()=>{ if(section==='items') redraw(); }); IT.err=''; return; }
  const c=IT.sel&&itCls(IT.sel); if(c) itPage(IT.d.by[c],c); else { IT.sel=null; itList(); }
}
// a kind's title counts for its things: "quantum" finds the drives
const itTitle=k=>(IT_KINDS.find(q=>q[0]===k)||[0,''])[1];
const itWords=()=>IT.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
// a search goes through everything, with a filter set it stays in the kind
const itOf=k=>k==='armor'?r=>!!FL_PIECE[r.k]:r=>r.k===k, itAll=()=>!!itWords().length&&!flAny('items '+IT.kind);
function itRows(){ const q=itWords(), L=itAll()?IT.d.list:IT.d.list.filter(itOf(IT.kind)); return q.length?L.flatMap(r=>itEdHit(r,q)?[r]:itFound(r,q,itTitle(r.k))):L; }
function itList(){
  const D=IT.d, num={}; D.list.forEach(r=>{ num[r.k]=(num[r.k]||0)+1; if(FL_PIECE[r.k]) num.armor=(num.armor||0)+1; }); let g='';
  const side=IT_KINDS.filter(k=>num[k[0]]).map(([k,t,h])=>`${h!==g?(g=h,`<h2>${h}</h2>`):''}<button type="button" data-itk="${k}" class="${k===IT.kind&&!itAll()?'s-sel':''}" aria-pressed="${k===IT.kind&&!itAll()}"><span>${t}</span><small>${fmt(num[k])}</small></button>`).join('');
  $('#content').innerHTML=`<div class="s-page it-list">${pageHead({h:'Catalog',st:'<span class="it-sv" id="itS"></span>',find:findBox('itFind','Search in Catalog',IT.q)})}<div class="it-g"><div class="it-k">${side}</div><div class="fl-c"><div id="itF"></div><div class="it-w" id="itT"></div></div></div></div>`;
  $('#itFind').oninput=e=>{ IT.q=e.target.value; itTable(); }; itTable(); const k=$('.it-k'), n=k&&k.querySelector('.s-sel'); if(n&&k.scrollWidth>k.clientWidth) k.scrollLeft=n.offsetLeft-k.offsetLeft-k.clientWidth/2+n.offsetWidth/2;
}
function itTable(){
  const D=IT.d, box=$('#itT'); if(!box) return; let R=itRows(); const all=itAll(), mixed=all&&new Set(R.map(r=>r.k)).size!==1, kind=mixed?null:all?R[0].k:IT.kind, pl='items '+kind;
  const S=[...new Set(R.map(r=>r.x.s))].filter(s=>s!=null).sort((a,b)=>a-b), sized=!mixed&&['gun','util','missile','rack','shield','power','cooler','quantum','radar'].includes(kind)&&S.length>1;
  if(kind) R=flShow($('#itF'),pl,kind,R,()=>{ if(IT.kind!==kind){ IT.kind=kind; IT.sort=null; } itTable(); }); else $('#itF').innerHTML='';
  const one=((FL.s[pl]||{}).size||[]).length, f=$('#itFind'), here=!itAll(); if(f) f.placeholder=flAny('items '+IT.kind)?'Search in '+IT_KINDS.find(k=>k[0]===IT.kind)[1]:'Search in Catalog'; document.querySelectorAll('[data-itk]').forEach(b=>{ const on=here&&b.dataset.itk===IT.kind; b.classList.toggle('s-sel',on); b.setAttribute('aria-pressed',on); });
  const C=IT.cols=(mixed||!kind?[]:itCols(kind)).concat(R.some(shopHas)?[IT_PRICE]:[]), w=IT.sort==null||IT.sort>=C.length?cdFirst(kind,sized&&one===1):IT.sort
  , up=IT.sort==null||IT.sort>=C.length?w<0||itLow(kind,(C[w]||[])[0]):IT.up; R=itSort(R,w<0?null:C[w],up);
  const arrow=i=>i===w?` aria-sort="${up?'ascending':'descending'}"`:'', word=IT_KINDS.reduce((o,k)=>(o[k[0]]=k[1],o),{}), sizes=!mixed&&sized&&one!==1, kinds=mixed||kind==='armor', made=R.some(r=>r.m), cls=!mixed&&R.some(r=>r.g), soon=!mixed&&kind==='soon';
  const W=itWords(), hit=r=>{ const c=W.length&&itEdHit(r,W); return c?{c,n:r.ed.find(e=>e[0]===c)[1]}:null; };
  // everything of a kind, a search through all kinds stops at 400
  const max=kind?1e4:400, more=r=>r.sk.length?` <small>+${r.sk.length}</small>`:'', cards=cdOn(kind); box.dataset.kind=kind||'all'; cdTools(kind,C,w,up,R.length||!!kind); box.classList.toggle('cd',cards&&!!R.length);
  if(cards&&R.length){ box.innerHTML=cdHtml(R.slice(0,max),{c:C[w]||null,kind,word:r=>mixed?word[r.k]:kind==='armor'?FL_PIECE[r.k]:'',name:r=>{ const e=hit(r); return [e?e.c:r.c,e?D.by[e.c]:r,esc(r.n)+(e?` <small>${esc(e.n)}</small>`:r.ed?` <small>+${r.ed.length-1}</small>`:'')+more(r)]; }}); box.scrollTop=0; cdNear(box); return; }
  box.innerHTML=!R.length?`${noneBox('Nothing Found',IT.q.trim()?`“${esc(IT.q.trim())}”`:'','<button type="button" class="s-btn p" data-itclr>Clear Filters</button>'+(IT.q.trim()?fsBtn(IT.q.trim()):''))}`:`<table class="it-t"><thead><tr><th></th><th class="${w<0?'on':''}"${arrow(-1)}><button type="button" data-itc="-1">Name</button></th>${kinds?`<th><button type="button" disabled>${mixed?'Kind':'Piece'}</button></th>`:''}${sizes?'<th><button type="button" disabled>Size</button></th>':''}${made?'<th><button type="button" disabled>Maker</button></th>':''}${cls?'<th><button type="button" disabled>Class</button></th>':''}${soon?'<th><button type="button" disabled>Role</button></th><th><button type="button" disabled>Status</button></th>':''}${C.map((c,i)=>`<th class="r ${i===w?'on':''}"${arrow(i)}><button type="button" data-itc="${i}">${c[0]}</button></th>`).join('')}</tr></thead><tbody>`+
    R.slice(0,max).map(r=>{ const e=hit(r); return `<tr data-item="${attrEsc(e?e.c:r.c)}" tabindex="0"><td class="p">${itSlot(e?D.by[e.c]:r)}</td><td class="it-n" title="${attrEsc(r.n)}">${esc(r.n)}${e?` <small>${esc(e.n)}</small>`:r.ed?` <small>+${r.ed.length-1}</small>`:''}${r.sk.length?` <small>+${r.sk.length}</small>`:''}</td>${kinds?`<td><small>${mixed?word[r.k]:FL_PIECE[r.k]}</small></td>`:''}${sizes?`<td><small>S${r.x.s}</small></td>`:''}${made?`<td><small>${esc(r.m)}</small></td>`:''}${cls?`<td><small>${esc([r.cl,r.g].filter(Boolean).join(' '))}</small></td>`:''}${soon?`<td><small>${esc(r.x.role||'')}</small></td><td><small>${esc(r.x.state)}</small></td>`:''}${C.map(c=>{ const v=c[1](r.x,r); return `<td class="r">${v==null||v===0||Number.isNaN(v)?'<small>\u2013</small>':itNum(v)}</td>`; }).join('')}</tr>`; }).join('')+'</tbody></table>'; box.scrollTop=0;
}
// was: values of the standard ship where this edition has others
const itUnit=(v,u)=>u==='segments'&&+v===1?'segment':u;
const itBox=(t,L,was={})=>secBox(t,'',`<div class="it-f">${L.map(([k,v,u])=>{ const w=was[t+'|'+k]; return `<span>${k}</span><b ${w!=null?'class="it-mv"':''}>${w?`<small>${esc(String(w))} \u2192</small> `:''}${esc(String(v))}${u?` <small>${itUnit(v,u)}</small>`:''}</b>`; }).join('')}</div>`);
const itEdBox=P=>{ const n=c=>c?esc((IT.d.by[c]||{}).n||'Built In'):'Empty'; return secBox('Other Than Standard',P.length?fmt(P.reduce((a,p)=>a+p[2],0)):'',P.length?P.map(([a,b,k])=>`<button type="button" class="it-r" ${IT.d.by[b]?`data-item="${attrEsc(b)}"`:'disabled'}>${itSlot(IT.d.by[b]||{c:'',k:'item'})}<span style="min-width:0"><span class="s-cutoff" style="display:block">${n(b)}</span><small class="s-cutoff">${n(a)}</small></span><span class="v">${k>1?k+'x':''}</span></button>`).join(''):'<div class="s-empty">Same Parts</div>','','fill'); };
// do two looks of a weapon or a piece of armor have the same model?
const itSameModel=(D,a,b)=>((D.model||{})[a]||0)===((D.model||{})[b]||0);
// what can be put on a weapon: {own, list: [[slot, name, [[class, name]]]]}, null when nothing can
function itFit(D,x,cls){ const L=[['o','Optic'],['b','Barrel'],['u','Underbarrel']].filter(([k])=>(x.fit||{})[k]).map(([k,n])=>{ const [lo,hi,ammo]=x.fit[k], own=((D.with||{})[cls]||{})[k]; return [k,n,D.list.filter(r=>r.x.k==='attachment'&&(r.c===own||r.x.at===k&&!r.x.own&&lo<=r.x.s&&r.x.s<=hi&&(!ammo||(r.x.ammo||'').includes(ammo)))).flatMap(r=>[[r.c,r.n],...r.sk]).sort((a,b)=>a[1].localeCompare(b[1]))]; }).filter(q=>q[2].length); return L.length?{own:(D.with||{})[cls]||{},list:L}:null; }
const itRow=(r,sub,v,bar,on)=>`<button type="button" class="it-r ${on?'s-sel':''}" data-item="${attrEsc(r.c)}" ${on?'aria-current="true"':''}>${itSlot(r)}<span style="min-width:0"><span class="s-cutoff" style="display:block">${esc(r.n)}</span>${sub?`<small>${sub}</small>`:''}${bar||''}</span><span class="v">${v||''}</span></button>`;
// a ship that is only announced: what RSI says, no combat numbers and no loadout
// where an item was opened from
const itBackTo=n=>IT.back&&IT.back!=='items'&&SECTIONS[IT.back]?[IT.back,backName(IT.back,n)]:['items','Catalog'];
function itSoon(r){ const D=IT.d, x=r.x, L=(x.loaner||[]).map(c=>D.by[c]).filter(Boolean), url=/^https:\/\/robertsspaceindustries\.com\//.test(x.url||'')?x.url:'', back=itBackTo(r.n);
  $('#content').innerHTML=`<div class="s-page it-one">${pageHead({cls:'it-head',back:backLink(back[1],`data-itback="${back[0]}"`),h:esc(r.n),small:esc([r.m,x.state].filter(Boolean).join(', ')),rt:`<a class="s-btn" href="${wikiURL(r.n)}" target="_blank" rel="noopener">Wiki</a>${url?`<a class="s-btn" href="${attrEsc(url)}" target="_blank" rel="noopener">RSI Page</a>`:''}`})}<div class="it-3"><div>${secBox('Announced',`RSI, ${esc(D.soon.fetched)}`,`<div class="it-f">${itSoonFacts(x).map(([k,v,u])=>`<span>${k}</span><b>${esc(String(v))}${u?` <small>${u}</small>`:''}</b>`).join('')}</div>`)}</div><div><div class="it-pic">${itPic(r,{now:1,s:1600})}</div></div><div>${L.length?secBox('Loaner',fmt(L.length),L.map(q=>itRow(q,esc(q.m),itFlown(q.c)?'Flown':'')).join('')):''}</div></div></div>`; }
function itPage(r,cls){
  if(r.k==='soon'){ itSoon(r); return; }
  const D=IT.d, x=r.x.k==='armor'&&D.spec(cls)||r.x, ship=r.k==='ship', F=ship?itShipFacts(x,D.spec):itFacts(x), one=r.sk.find(s=>s[0]===cls), top=ship&&D.edOf[r.c]?D.by[D.edOf[r.c]]:null, ed=top&&top.ed.find(e=>e[0]===r.c), other=ed&&top!==r?top:null, was=other?itEdMoved(itShipFacts(other.x,D.spec),F):{}, name=one?one[1]:top?top.n:r.n, back=itBackTo(name);
  let right='';
  if(ship){
    const L=itStock(x,D.spec).filter(([c])=>D.by[c]&&D.by[c].n), f=itFlown(r.c);
    right=wgCard(r.c,[],ed&&['Executive Hangar',"Teach's Ship Shop",'Wikelo'].includes(ed[2])?ed[2]:'')+(f?secBox('Your Record',`${hrs(f.h)} h`,(f.all||[f]).map(s=>`<button type="button" class="s-btn" data-ship="${attrEsc(s.n)}">${f.all?`${esc(s.n)}, ${hrs(s.h)} h`:'Your Flights'}</button>`).join('')):'')+(other?itEdBox(itEdParts(other.x,x,D.spec)):'')+secBox('Stock Parts',plural(L.reduce((a,p)=>a+p[1],0),'Part'),L.map(([c,n,q])=>itRow(D.by[c],`${(IT_KINDS.find(k=>k[0]===itKind(q,c))||[])[1]||''}${q.s!=null?`, Size ${q.s}`:''}`,n>1?n+'x':'')).join('')||'<div class="s-empty">None</div>','','fill');
  }else{
    const C=itCols(r.k), col=C[0], val=q=>col[1](q.x), P=(D.list.includes(r)?[]:[r]).concat(D.list).filter(q=>q.k===r.k&&(q.x.s===x.s||['module','weapon','tool','attachment','magazine'].includes(r.k)||x.k==='armor')&&val(q)), max=Math.max(...P.map(val),0), low=itLow(r.k,col[0]), S=itSort(P,col,low), bps=itBp(r), fits=itFits(D.ships,x,D.spec,cls).filter(([c])=>!D.edOf[c]||D.edOf[c]===c).map(([c,n])=>[D.by[c],n,itFlown(c)]).sort((a,b)=>!!b[2]-!!a[2]||a[0].n.localeCompare(b[0].n));
    const sized=x.k!=='armor'&&!['module','weapon','tool','attachment','magazine'].includes(r.k), title=(IT_KINDS.find(k=>k[0]===r.k)||[])[1];
    right=wgCard(cls,bps,'',r.x.own)+
      (S.length>1&&val(r)?secBox(sized?`Size ${x.s} ${title}`:title,col[0],S.map((q,i)=>itRow(q,'',itNum(val(q)),`<span class="s-scale"><i style="width:${(100*val(q)/max).toFixed(1)}%"></i></span>`,q===r)).join(''),'','fill'):'')+
      (fits.length?secBox(x.k==='module'?'Fits':`Ships With a Size ${x.s} Slot`,fmt(fits.length),fits.map(([q,n,f])=>itRow(q,'',[f?'Flown':'',n>1?n+' Slots':''].filter(Boolean).join(', '))).join(''),'','fill'):'')+
      [[false,'Other Model'],[true,'Other Look']].map(([m,t])=>[t,[[r.c,r.n],...r.sk].filter(s=>s[0]!==cls&&itSameModel(D,s[0],cls)===m)]).filter(q=>q[1].length).map(([t,L])=>secBox((L.every(s=>D.spec(s[0])===x)?'Same Specs, ':'')+t,fmt(L.length),L.slice(0,60).map(([c,n])=>`<button type="button" class="it-r" data-item="${attrEsc(c)}"><span class="s-slot">${picHtml('item',c,{sil:IT_SIL[r.k]||'item'})}</span><span class="s-cutoff">${esc(n)}</span><span class="v s-ok">${bps.some(b=>(b[2]||'').toLowerCase()===c&&bpHas(b))?'Blueprint Unlocked':''}</span></button>`).join(''),'','fill')).join('');
  }
  $('#content').innerHTML=`<div class="s-page it-one">${pageHead({cls:'it-head',back:backLink(back[1],`data-itback="${back[0]}"`),h:esc(name),small:esc(ed&&ed[2]?itSub(r)+', '+ed[2]:itSub(r)),rt:`${ed?`<span class="selwrap"><select id="itEd" aria-label="Edition">${top.ed.map(e=>`<option value="${attrEsc(e[0])}" ${e===ed?'selected':''}>${esc(e[1])}</option>`).join('')}</select></span>`:''}<a class="s-btn" href="${wikiURL(name)}" target="_blank" rel="noopener">Wiki</a>${ship&&(x.mods||x.load.some(p=>!p[4]))?`<button type="button" class="s-btn p" data-lonew="${attrEsc(r.c)}">Build Loadout</button>`:''}`})}<div class="it-3"><div>${F.map(([t,L])=>itBox(t,L,was)).join('')}</div><div><div class="it-pic">${itPic(one?{...r,c:cls}:r,{now:1,s:ship?1600:960})}</div></div><div>${right}</div></div></div>`;
  const pick=$('#itEd'); if(pick) pick.onchange=()=>{ itOpen(pick.value); const n=$('#itEd'); if(n) n.focus({preventScroll:true}); };
  if(ship) shPlace($('.it-pic'),r.c,r.n,shGuns(x.load));
  else if(x.k!=='armor') shPlace($('.it-pic'),cls,r.n,{},{tag:cls,fit:itFit(D,x,cls),skins:[[r.c,r.n],...r.sk],change:c=>{ itOpen(c); const s=$('#shPaint'); if(s) s.focus(); }});
  else{ D.sets=D.sets||itSets(D.list); shPlace($('.it-pic'),r.c,r.n,{},{tag:cls,skins:[[r.c,r.n],...r.sk],whole:x.slot==='undersuit',set:itSetWord(D.sets,x.slot,cls,name),wear:solo=>solo?[cls]:itWear(D.sets,x.slot,cls,name),change:c=>{ itOpen(c); const s=$('#shPaint'); if(s) s.focus(); }}); }
  const on=$('.it-r.s-sel'); if(on) on.closest('.s-bd').scrollTop=on.offsetTop-on.closest('.s-bd').offsetTop-90;
}
document.addEventListener('click',e=>{ const t=k=>e.target.closest(`[data-${k}]`); let b;
  if(b=t('itk')){ Object.assign(IT,{kind:b.dataset.itk,q:'',sort:null}); FL.open=''; itList(); const n=$(`[data-itk="${IT.kind}"]`); if(n) n.focus({preventScroll:true}); }
  else if(b=t('itc')){ const i=+b.dataset.itc, k=itAll()?null:IT.kind, first=i<0||itLow(k,(IT.cols[i]||[])[0]), was=b.closest('th').getAttribute('aria-sort'); IT.up=was?was!=='ascending':first; IT.sort=i; itTable(); const n=$(`[data-itc="${i}"]`); if(n) n.focus({preventScroll:true}); }
  else if(t('itclr')){ delete FL.s['items '+IT.kind]; IT.q=''; itList(); $('#itFind').focus(); }
  else if(b=t('itback')){ e.preventDefault(); IT.sel=null; const s=b.dataset.itback; IT.back=null; gotoSec(s); }
  else if(b=t('item')){ e.preventDefault(); e.stopPropagation(); itOpen(b.dataset.item); }
});
document.addEventListener('keydown',e=>{ if((e.key==='Enter'||e.key===' ')&&e.target.matches&&e.target.matches('tr[data-item]')){ e.preventDefault(); itOpen(e.target.dataset.item); } });
"""


def script():
    return ITEMS_MODEL_JS + ITEMS_JS
