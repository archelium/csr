"""About, the last page of the settings window: the turning mark, version, links and the notices.

The mark is the first page's (sc_csr_first.MARK_JS). It closes up once when the page opens and then turns.
Nothing runs while the page, the window or the browser tab is out of sight. Reduced motion gets one still
picture, without WebGL2 the flat logo stands there.
"""
import sc_csr_first
import sc_csr_steel

ABOUT_CSS = r"""
.set-r:has(>#set-about:not([hidden])){padding:0;overflow:hidden;scrollbar-gutter:auto}
#set-about:not([hidden]){display:grid;grid-template-columns:17rem minmax(0,1fr);height:100%}
.ab-s{display:grid;grid-template-rows:minmax(0,1fr) auto;padding:1.2rem 0 1.6rem 1.6rem;min-height:0}
.ab-m{position:relative;min-width:0;min-height:0}.ab-m::before{content:"";position:absolute;inset:0;background:radial-gradient(closest-side,rgba(221,148,104,.10),rgba(221,148,104,.035) 55%,transparent)}
.ab-m canvas{position:absolute;inset:0;width:100%;height:100%}.ab-m .gl{mix-blend-mode:screen;opacity:.5}[data-theme=light] .ab-m .gl{mix-blend-mode:normal;opacity:.35}
.ab-m svg{display:none;position:absolute;left:0;top:14%;width:100%;height:72%}.ab-m.flat svg{display:block}.ab-m.flat canvas{display:none}
.ab-s h3{margin:0;font-size:1.75rem;line-height:1.12;font-weight:400;letter-spacing:-.01em}.ab-v{color:var(--lb);margin-top:.45rem;font-size:.92rem}
.ab-l{display:flex;flex-direction:column;align-items:flex-start;gap:.3rem;margin:1.1rem 0;font-size:.92rem}#set-about a{color:var(--accent-text);text-decoration:none}#set-about a:hover{text-decoration:underline;text-underline-offset:.2rem}
.ab-b{display:flex;flex-direction:column;gap:.6rem;width:12.5rem}.ab-b .mbtn{white-space:nowrap}
.ab-t{overflow-y:auto;scrollbar-width:thin;padding:26px 54px 14px 32px}.ab-t h4{margin:0 0 2px;font-size:14px;font-weight:var(--w-strong);color:var(--tx)}.ab-t p{margin:0 0 15px;color:var(--lb);font-size:13.2px;line-height:1.52}.ab-t b{color:var(--tx);font-weight:var(--w-strong)}
@media(max-width:760px){
.set-r:has(>#set-about:not([hidden])){overflow-y:auto}#set-about:not([hidden]){display:block;height:auto}
.ab-s{grid-template-columns:8rem minmax(0,1fr);grid-template-rows:auto;gap:1rem;align-items:center;padding:1rem 1.2rem}.ab-m{height:10rem}.ab-s h3{font-size:1.4rem}.ab-l{flex-flow:row wrap;gap:.3rem 1.3rem;margin:.8rem 0}.ab-b{flex-flow:row wrap;width:auto}.ab-t{padding:0 1.2rem 1.2rem}}
@media(max-width:560px){.set-tabs button{font-size:0}.set-tabs button[aria-selected="true"]{font-size:11px}}
"""

ABOUT_HTML = r"""<section class="set-p" id="set-about" role="tabpanel" aria-labelledby="setTab-about" hidden>
    <div class="ab-s">
      <div class="ab-m" id="abMark" aria-hidden="true"><canvas></canvas><canvas class="gl"></canvas>""" + sc_csr_steel.LOGO + r"""</div>
      <div><h3>Citizen<br>Service Record</h3><div class="ab-v">Version __VERSION__</div>
        <div class="ab-l"><a href="https://archelium.com" target="_blank" rel="noopener">archelium.com</a><a href="https://github.com/archelium/csr" target="_blank" rel="noopener">GitHub</a><a href="https://github.com/archelium/csr/blob/main/KNOWN_ISSUES.md" target="_blank" rel="noopener">Known Issues</a><a href="mailto:__CSR_CONTACT__">__CSR_CONTACT__</a></div>
        <div class="ab-b"><button class="mbtn" id="bugBtn" type="button">Report a Bug</button><button class="mbtn" id="supBtn" type="button">Save Support File</button><button class="mbtn" id="abTour" type="button">Take the Tour</button></div></div>
    </div>
    <div class="ab-t">
      <h4>Disclaimer</h4>
      <p>CSR is an <b>unofficial, fan-made tool</b>. It is <b>not affiliated with, endorsed, sponsored, or approved by
         Cloud Imperium Games (CIG) or Roberts Space Industries (RSI)</b>. “Star Citizen”, “Squadron 42”, and related
         names, logos and imagery are trademarks of Cloud Imperium Rights LLC. All ship names, artwork and game data
         belong to their respective owners and are shown here for informational, non-commercial use.</p>
      <h4>Privacy</h4>
      <p>CSR runs <b>on your computer</b>. It reads your Star Citizen logs and your public RSI profile.
         <b>No analytics, no tracking</b>. Your profile, pictures, 3D models and new versions are downloaded.
         None of your data is sent anywhere, with one exception you turn on yourself: a squad shares your position and
         status with its members, encrypted.</p>
      <h4>Data Sources</h4>
      <p>Ships, places, contracts and blueprints: the game files. Pictures: the game files and the Star
         Citizen Wiki. Profile and orgs: your public RSI pages.</p>
      <h4>Licenses</h4>
      <p>CSR: &copy; 2026 archelium, <a href="https://github.com/archelium/csr/blob/main/LICENSE" target="_blank" rel="noopener">MIT License</a>.<br>
         Typeface: Hanken Grotesk, &copy; 2021 The Hanken Grotesk Project Authors,
         <a href="https://openfontlicense.org" target="_blank" rel="noopener">SIL Open Font License 1.1</a>.</p>
      <h4>Bugs and Feedback</h4>
      <p>Report a Bug opens your email app with a short template. Save Support File makes a file for your report: versions,
         settings, CSR's log, Kestrel keys and page errors. You see the contents first. Nothing is sent by itself.</p>
      <h4>Warranty</h4>
      <p>Provided “as is”, without warranty of any kind. Some figures are read from log text and
         may be approximate.</p>
    </div>
  </section>"""

ABOUT_JS = sc_csr_first.MARK_JS + r"""
// ---- About: the mark closes up once, then turns. Thirty pictures a second at most, none out of sight
const ABM={gl:null,g2:null,y:-.5,p:0,last:0,on:false,frames:0};
const abSeen=()=>!document.hidden&&$('#dataModal').classList.contains('on')&&!$('#set-about').hidden;
const abFlat=()=>{ ABM.gl=null; $('#abMark').classList.add('flat'); };
function abDraw(){ const L=ABM.gl, box=$('#abMark'), [cv,bl]=box.querySelectorAll('canvas'), d=Math.min(devicePixelRatio||1,1.5), w=Math.max(4,box.clientWidth*d|0), h=Math.max(4,box.clientHeight*d|0), day=document.documentElement.dataset.theme==='light'?1:0; if(!L) return;
  if(cv.width!==w||cv.height!==h){ cv.width=w; cv.height=h; bl.width=w>>2; bl.height=h>>2; }
  const far=w/h<.86?.86*h/w:1, q=1-ABM.p, o={y:ABM.y,tilt:.10,fill:1,lit:.45+.55*ABM.p,open:q*q*(3-2*q),eye:[0,.25,5.5*far],tg:[0,-.03,0],fov:.445,day,sw:9,pul:1};
  try{ L.draw(o,true); ABM.g2.globalCompositeOperation='copy'; ABM.g2.filter='blur(5px)'; ABM.g2.drawImage(cv,0,h-bl.height,bl.width,bl.height,0,0,bl.width,bl.height); L.draw(o,false); ABM.frames++; }catch(e){ abFlat(); } }
function abGo(fresh){ if(!abSeen()) return; const box=$('#abMark'), calm=matchMedia('(prefers-reduced-motion:reduce)').matches;
  if(!ABM.gl&&!box.classList.contains('flat')) try{ const [cv,bl]=box.querySelectorAll('canvas'); ABM.gl=LG.make(cv); ABM.g2=bl.getContext('2d'); if(!ABM.gl) throw 0; cv.addEventListener('webglcontextlost',abFlat); }catch(e){ abFlat(); }
  if(!ABM.gl) return; if(fresh){ ABM.p=calm?1:0; ABM.y=calm?-.5:-1.05; } if(calm){ ABM.p=1; ABM.y=-.5; abDraw(); return; } if(ABM.on) return; ABM.on=true; ABM.last=0;
  requestAnimationFrame(function step(t){ if(!abSeen()||!ABM.gl){ ABM.on=false; return; } requestAnimationFrame(step); if(t-ABM.last<32) return; const dt=ABM.last?Math.min(.1,(t-ABM.last)/1000):.033; ABM.last=t; ABM.p=Math.min(1,ABM.p+dt/1.1); ABM.y+=dt*6.2832/14; abDraw(); }); }
document.addEventListener('visibilitychange',()=>abGo());
addEventListener('resize',()=>{ if(!ABM.on&&ABM.gl&&abSeen()) abDraw(); });
$('#supBtn').onclick=()=>CSRSupport.open();
$('#abTour').onclick=()=>{ setClose(); tourOpen(); };
"""


def html(version):
    return ABOUT_HTML.replace("__VERSION__", version + (", Beta" if "beta" in version else ""))
