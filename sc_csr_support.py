"""The window for the support file (sc_support.py), on the dashboard, the loading page and the first page, and the few lines
that tell CSR about errors of a page. The player sees every part before it is saved and can leave parts out."""

# first script of the dashboard and of Kestrel. An error is told once, twenty at most, no page contents
ERRORS_JS = r"""(function(){var seen={},n=0,P='__PAGE__';
function tell(m,f,l){try{m=String(m||'').slice(0,300);if(!m||seen[m]||n>19)return;seen[m]=1;n++;var u='/api/support/error';try{if(typeof api==='function')u=api(u)}catch(e){}
fetch(u,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({page:P,m:m,f:String(f||'').split(/[?#]/)[0].split('/').pop().slice(0,80),l:l|0})}).catch(function(){})}catch(e){}}
function of(x){var s=String(x&&x.stack||''),m=s.match(/([^\/\s(]*?)(?:\?[^\s:]*)?:(\d+):\d+/);tell(x&&x.message?(x.name||'Error')+': '+x.message:x,m&&m[1],m&&m[2])}
addEventListener('error',function(e){if(e.message)tell(e.message,e.filename,e.lineno)});
addEventListener('unhandledrejection',function(e){of(e.reason)});
var A=window.SLATE_ERRORS=[];A.push=function(x){tell(String(x).split('\n')[0]);return Array.prototype.push.call(A,x)};})();"""


def errors(page):
    return "<script>" + ERRORS_JS.replace("__PAGE__", page) + "</script>"


WINDOW_HTML = r"""
<style>
#sup{position:fixed;inset:0;z-index:12000;display:none;place-items:center;padding:1rem;background:rgba(4,6,8,.72);color:var(--tx);font-family:var(--font-display);font-size:1rem}:root[data-theme="light"] #sup{background:rgba(40,50,60,.45)}#sup.on{display:grid}
#sup *{box-sizing:border-box}
#sup .su{display:grid;grid-template-rows:auto auto minmax(0,1fr) auto;gap:.9rem;width:min(58rem,100%);height:min(42rem,100%);padding:1.2rem 1.4rem;border-radius:.35rem;background:var(--plate);box-shadow:var(--edge),var(--menu-shadow)}
#sup h2{margin:0;font-size:1.3rem;font-weight:var(--w-title);line-height:1.2}
#sup label.wh{display:grid;gap:.35rem;font-weight:var(--w-strong)}#sup textarea{width:100%;height:4.6rem;resize:none;padding:.5rem .7rem;border:0;border-radius:.3rem;background:var(--wellbg);box-shadow:var(--well);color:var(--tx);font:inherit;font-weight:400}
#sup .sb{display:grid;grid-template-columns:13.5rem minmax(0,1fr);gap:.9rem;min-height:0}
#sup .sl{display:flex;flex-direction:column;min-height:0;overflow-y:auto}#sup .sl>div{display:flex;align-items:center;gap:.6rem;min-height:2.2rem;padding:0 .6rem;border-radius:2px}#sup .sl>div.on{background:var(--sel)}
#sup .sl input{width:1rem;height:1rem;margin:0;flex:none;accent-color:var(--accent)}#sup .sl button{all:unset;flex:1;min-width:0;line-height:2.2rem;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#sup .sl input:not(:checked)+button{color:var(--dm)}
#sup :is(.sl button,textarea,.sl input):focus-visible{outline:2px solid var(--tx);outline-offset:-2px}
#sup pre{margin:0;min-width:0;overflow:auto;padding:.7rem .9rem;border-radius:.3rem;background:var(--wellbg);box-shadow:var(--well);color:var(--tx);font:.82rem/1.5 Consolas,ui-monospace,monospace;white-space:pre-wrap;overflow-wrap:anywhere;scrollbar-width:thin}
#sup .sf{display:flex;align-items:center;gap:.6rem}#sup .sf p{flex:1;margin:0;color:var(--lb);font-size:.92rem;line-height:1.35}#sup .sf p.bad{color:var(--bad)}#sup .sf p.ok{color:var(--good,var(--tx))}#sup .s-btn{height:2.2rem;padding:0 1.1rem;white-space:nowrap}
@media(max-width:720px){#sup .su{height:100%;padding:1rem}#sup .sb{grid-template-columns:minmax(0,1fr);grid-template-rows:9rem minmax(0,1fr)}#sup .sf{flex-wrap:wrap}#sup .sf p{flex:1 0 100%}}
</style>
<div id="sup" role="dialog" aria-modal="true" aria-labelledby="supT"><div class="su">
  <h2 id="supT">Support File</h2>
  <label class="wh">What Happened?<textarea id="supN" maxlength="4000"></textarea></label>
  <div class="sb"><div class="sl" id="supL"></div><pre id="supX" tabindex="0" aria-live="off"></pre></div>
  <div class="sf"><p id="supS" role="status"></p><button class="s-btn" id="supC" type="button">Cancel</button><button class="s-btn p" id="supG" type="button">Save File</button></div>
</div></div>
<script>
window.CSRSupport=(function(){
  var $=function(i){return document.getElementById(i);},now=null,cur='',back=null,INFO='CSR sends nothing. You save the file and send it yourself.';
  function say(t,c){$('supS').textContent=t;$('supS').className=c||'';}
  function post(u,b){return fetch('/api/support/'+u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});}
  function show(id){cur=id;var p=now.parts.filter(function(q){return q.id===id;})[0];$('supX').textContent=p?p.x:'';$('supX').scrollTop=0;
    [].forEach.call($('supL').children,function(d){d.classList.toggle('on',d.dataset.i===id);});}
  function list(){var L=$('supL');L.textContent='';now.parts.forEach(function(p){var d=document.createElement('div'),i=document.createElement('input'),b=document.createElement('button');
    d.dataset.i=p.id;i.type='checkbox';i.checked=true;i.setAttribute('aria-label',p.t);b.type='button';b.textContent=p.t;b.onclick=function(){show(p.id);};d.append(i,b);L.append(d);});show(now.parts[0].id);}
  function open(){back=document.activeElement;now=null;$('supL').textContent='';$('supX').textContent='';$('supC').textContent='Cancel';$('supG').disabled=true;say('Collecting');$('sup').classList.add('on');$('supN').focus();
    post('preview',{ua:navigator.userAgent,sw:screen.width,sh:screen.height,dpr:Math.round((window.devicePixelRatio||1)*100)/100,w:innerWidth,h:innerHeight}).then(function(r){return r.json();}).then(function(j){if(!j.parts)throw 0;now=j;list();$('supG').disabled=false;say(INFO);})
      .catch(function(){say('CSR is not running. Start it again.','bad');});}
  function close(){$('sup').classList.remove('on');if(back&&back.focus)back.focus();}
  function save(){if(!now)return;$('supG').disabled=true;var on=[].filter.call($('supL').children,function(d){return d.firstChild.checked;}).map(function(d){return d.dataset.i;});
    post('save',{id:now.id,parts:on,note:$('supN').value}).then(function(r){if(!r.ok)throw 0;return r.blob();}).then(function(b){var a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=now.name;document.body.append(a);a.click();a.remove();
      setTimeout(function(){URL.revokeObjectURL(a.href);},60000);say('Saved as '+now.name+'. Send it to __CSR_CONTACT__.','ok');$('supC').textContent='Close';$('supG').disabled=false;}).catch(function(){say('Not saved. Close this window and try again.','bad');});}
  $('supC').onclick=close;$('supG').onclick=save;
  $('sup').addEventListener('keydown',function(e){if(e.key==='Escape')close();else if(e.key==='Tab'){var f=[].filter.call($('sup').querySelectorAll('textarea,input,button,pre'),function(x){return !x.disabled;}),a=f[0],z=f[f.length-1];if(e.shiftKey&&document.activeElement===a){z.focus();e.preventDefault();}else if(!e.shiftKey&&document.activeElement===z){a.focus();e.preventDefault();}}e.stopPropagation();});
  return {open:open,close:close};
})();
</script>
"""
