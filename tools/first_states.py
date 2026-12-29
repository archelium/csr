"""Every state of CSR's first page from made-up answers, what doesn't fit and what the keys do. One headless Edge, pictures in %TEMP%/fst."""
import sys,os,json,time,subprocess,urllib.request,tempfile,base64,shutil,threading,http.server,socket
sys.dont_write_bytecode=True;R=os.path.dirname(os.path.dirname(os.path.abspath(__file__)));sys.path[:0]=[R,R+r'\tools'];D=tempfile.gettempdir()
import sc_stats as s
from shoot import WS,EDGE
def busy(): return subprocess.run(['powershell','-NoProfile','-Command',"(Get-CimInstance Win32_Process | Where-Object {$_.Name -eq 'StarCitizen.exe' -or ($_.Name -eq 'msedge.exe' -and $_.CommandLine -like '*--headless*')} | Measure-Object).Count"],capture_output=True,text=True).stdout.strip()!='0'
HTML=s.FIRST_HTML();NOW={};POST=[]
M=[["Sable",312],["Sable_Hauls",64],["Morrow",29],["Quill",11],["Halden-Vance",8],["Osei",4],["TheLongestHandleAllowed",2],["Marlowe",1]]
base=lambda **k:dict({"finished":False,"work":True,"busy":False,"error":None,"ready":False,"progress":{"frac":0,"phase":"idle"},"logs":1180,"sessions":431,"who":{"channel":"LIVE","accounts":M[:1]},"label":"LIVE","main":None},**k)
ST={'read':base(busy=True,progress={"frac":.52,"phase":"parsing flight telemetry","done":649,"total":1180}),'folder':base(work=False),'fail':base(error="No logs in this folder. Start the game once, or pick another folder."),'who':base(ready=True,who={"channel":"LIVE","accounts":M}),'two':base(ready=True,who={"channel":"TP","accounts":M[:2]},label="Tech Preview"),'ready':base(ready=True)}
class H(http.server.BaseHTTPRequestHandler):
    def out(self,b,t): self.send_response(200);self.send_header('Content-Type',t);self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_GET(self): self.out(json.dumps(NOW).encode(),'application/json') if self.path.startswith('/api') else self.out(HTML.encode(),'text/html; charset=utf-8')
    def do_POST(self): POST.append((self.path,self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode()));self.out(b'{"ok":true}','application/json')
    def log_message(self,*a): pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=srv.serve_forever,daemon=True).start();U=f'http://127.0.0.1:{srv.server_port}/'
t=time.time()
while busy():
    if time.time()-t>40: raise SystemExit('BUSY')
    time.sleep(2)
with socket.socket() as q: q.bind(('127.0.0.1',0));P=q.getsockname()[1]
tmp=tempfile.mkdtemp(prefix='fs-');e=subprocess.Popen([EDGE,'--headless=new','--hide-scrollbars','--use-angle=d3d11','--mute-audio',f'--remote-debugging-port={P}',f'--user-data-dir={tmp}','about:blank'],stdout=-3,stderr=-3,creationflags=0x40)
try:
    for _ in range(100):
        try: pg=next(x for x in json.load(urllib.request.urlopen(f'http://127.0.0.1:{P}/json')) if x['type']=='page');break
        except Exception: time.sleep(.1)
    ws=WS(pg['webSocketDebuggerUrl']);ws.call('Page.enable');ws.call('Runtime.enable');os.makedirs(D+'/fst',exist_ok=True)
    def ev(js): r=ws.call('Runtime.evaluate',expression=js,returnByValue=True,awaitPromise=True);return r['result'].get('value') if 'exceptionDetails' not in r else 'ERR '+str(r['exceptionDetails'])[:300]
    FIT="""(()=>{const o=[];for(const e of document.querySelectorAll('.tx h1,.tx .st span,.tx .st b,.tx button,.tx li b,.tx li span,.tx input,.lnk')){const r=e.getBoundingClientRect();if(r.width&&!e.closest('.ac')&&(r.left<0||r.right>innerWidth+1||r.top<0||r.bottom>innerHeight+1))o.push(e.textContent.slice(0,20)+' '+[r.left,r.top,r.right,r.bottom].map(Math.round))}return o})()"""
    for name,st,w,h,light,calm,js in(('read','read',1920,1080,0,0,''),('folder','folder',1366,700,0,0,"document.querySelector('#paste').click()"),('fail','fail',1366,700,1,0,''),('who','who',1366,700,0,0,''),('two','two',1920,1080,1,0,''),('ready','ready',3440,1440,0,0,''),('calm','read',1366,700,0,1,''),('flat','ready',1366,700,1,2,''),('narrow','who',720,900,0,0,''),('narrow2','folder',720,900,0,0,'')):
        NOW.clear();NOW.update(ST[st]);ws.call('Emulation.setDeviceMetricsOverride',width=w,height=h,deviceScaleFactor=1,mobile=False);ws.call('Emulation.setEmulatedMedia',features=[{'name':'prefers-reduced-motion','value':'reduce' if calm==1 else 'no-preference'}])
        pre="localStorage.setItem('sc_theme','%s');"%('light' if light else 'dark')+("HTMLCanvasElement.prototype.getContext=()=>null;" if calm==2 else '');i=ws.call('Page.addScriptToEvaluateOnNewDocument',source=pre)['identifier']
        ws.call('Page.navigate',url=U);time.sleep(3.6 if st in('who','two','ready') and calm!=2 else 1.9)
        if js: ev(js);time.sleep(.3)
        print(name,ev("document.querySelector('#v').innerText.replace(/\\s*\\n\\s*/g,'|').slice(0,90)"),ev(FIT),ev('CSRFIRST.frames'),ev("document.activeElement.id||document.activeElement.className"),flush=True)
        open(f'{D}/fst/{name}.png','wb').write(base64.b64decode(ws.call('Page.captureScreenshot',format='png')['data']));ws.call('Page.removeScriptToEvaluateOnNewDocument',identifier=i)
        if name=='who':
            for k in('ArrowDown','ArrowDown','Enter'): ws.call('Input.dispatchKeyEvent',type='keyDown',key=k,code=k);ws.call('Input.dispatchKeyEvent',type='keyUp',key=k,code=k)
            time.sleep(.6);print('  keys ->',POST[-1:],ev("document.querySelector('#v').innerText.replace(/\\s*\\n\\s*/g,'|')"));ev("document.querySelector('#tour').click()");time.sleep(.3);print('  tour ->',POST[-1:])
finally: e.kill();e.wait();time.sleep(.3);shutil.rmtree(tmp,ignore_errors=True)
