"""Local, single-operator demo. Launch with python demo.py."""
import argparse
import json
import mimetypes
import os
import re
import subprocess
import sys
import tempfile
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,parse_qs
import radar_store as st
import radar_sources as src
import radar_service as svc
import radar_jobs as jobs
import radar_personal as personal
import radar_run as runs
import radar_covers as covers

WEB=src.ROOT/'desk'
ASSETS={'/':'edition.html','/index.html':'edition.html','/desk.css':'desk.css','/app.js':'edition.js',
        '/covers.css':'covers.css','/cover-art.js':'cover-art.js','/covers.js':'covers.js','/notice.js':'notice.js',
        '/threads.js':'threads.js','/assistant.js':'assistant.js','/assistant.css':'assistant.css','/daily.js':'daily.js','/daily.css':'daily.css',
        '/autumn.js':'autumn.js','/autumn.css':'autumn.css','/xingqing-autumn.png':'xingqing-autumn.png',
        '/welcome.js':'welcome.js','/welcome.css':'welcome.css',
        '/xingqing-walk.svg':'xingqing-walk.svg','/xingqing-tower.svg':'xingqing-tower.svg',
        '/art.svg':'art.svg','/logo.svg':'logo.svg','/icons.js':'icons.js','/app.webmanifest':'app.webmanifest'}
WRITES={'star','hidden','done','watch','pause','cancel','checklist','digest','profile','read','import','remove'}
def dispatch(path,uid,body):
    if path in ('interpret','ask','explain','recommend','detail','recognizeNotice'):
        import radar_ai as ai
        with st.db() as c:config=ai.settings(st.profile(c,uid).get('thinking'))
        with ai.scope(config) as meter:
            result=handle(path,uid,body)
            if meter and isinstance(result,dict):result['thinking']=meter
            return result
    return handle(path,uid,body)

def handle(path,uid,body):
    if path=='trackNotice':
        import radar_actions
        with st.db(True) as c:
            return radar_actions.quick_track(c,uid,svc.txt(body.get('id'),40),svc.txt(body.get('rev'),64))
    if path=='setCover':
        if os.getenv('CAMPUS_PUBLIC_HOST'):raise ValueError('公共站点不允许修改配图')
        with st.db(True) as c:
            return covers.manual(c,body['id'],body['theme'],int(body.get('variant',0)))
    if os.environ.get('CAMPUS_OFFLINE')=='1' and path in ('more','preview','enable','scan','core','new','expand','reduce','adopt','searchSettings'):
        raise ValueError('离线演示已停用外部请求，请使用普通启动方式')
    if path in ('undoPlan','retryPlan'):
        import radar_actions
        if path=='retryPlan':return radar_actions.retry(uid,body.get('token'))
        with st.db(True) as c:return radar_actions.execute_undo(c,uid,body.get('token'))
    if os.getenv('CAMPUS_PUBLIC_HOST') and path in ('enable','new','expand','reduce','searchSettings','adopt'):
        raise ValueError('共享体验版仅允许查看渠道与查公开通知，来源配置由维护者管理')
    if path=='agent': return runs.start(uid,body)
    if path=='progress': return runs.check(uid,body.get('run'))
    if path=='adopt': return runs.adopt(uid,body)
    if path=='searchSettings':return runs.configure_search(body)
    if path=='ocr':return runs.ocr(body)
    if path=='recognizeNotice':
        import radar_import
        return radar_import.recognize(body)
    if path=='fileText':
        import radar_files
        return radar_files.import_text(body)
    if path=='attachment':
        import radar_files
        return radar_files.read(uid,body)
    if path=='interpret':return personal.interpret(body.get('text'),bool(body.get('online')))
    if path=='compare':
        with st.db() as c:return personal.compare(c,uid,body.get('title'),body.get('body'))
    if path in ('visit','less','restore','dismiss','undoDismiss','handle','learnReset'):
        with st.db(True) as c:return personal.feedback(c,uid,path,body)
    if path=='ask': return svc.ask(uid,svc.txt(body.get('q'),250),bool(body.get('online')))
    if path=='explain': return svc.explain(uid,body['id'])
    if path=='recommend': return svc.recommend(uid)
    if path=='more': return svc.load_more(uid,body['id'])
    if path=='preview':
        if body.get('url'): source=svc.custom(body)
        else:
            with st.db() as c: source=next((x for x in st.get_sites(c) if x['id']==body['id']),{})
        return svc.preflight(source)
    if path in ('enable','scan','core','new','expand','reduce'):
        with st.db(True) as c: return svc.sources_action(c,path,body)
    if path in WRITES:
        with st.db(True) as c:
            svc.mutate(c,uid,path,body)
            st.set_state(c,'changed',st.now())
            watch_id=st.profile(c,uid)['watches'][0]['id'] if path=='watch' else ''
        if path in ('watch','profile'):
            import radar_feed
            radar_feed.WAKE.set()
        if watch_id: return {'ok':True,'id':watch_id}
        return {'ok':True}
    with st.db() as c:
        if path=='dashboard': return dict(svc.dashboard(c,uid),rehearsal=bool(st.REHEARSAL),
            offline=os.environ.get('CAMPUS_OFFLINE')=='1',
            paidSearch=bool(os.environ.get('DEEPSEEK_API_KEY') and os.environ.get('CAMPUS_PAID_SEARCH')=='1'))
        if path=='status': return {**jobs.heartbeat(c),'changed':st.state(c,'changed')}
        if path=='detail': return svc.detail(c,uid,body['id'])
        if path=='catalog': return svc.catalog(c,uid,body)
        if path=='sources': return dict(sources=st.get_sites(c),checks=[dict(r) for r in c.execute('select * from checks order by rowid desc limit 60')],worker=jobs.heartbeat(c))
        if path=='replay':
            rows=svc.rules.feed(c,uid)
            return [dict(id=a['id'],title=a['title'],date=a['date'],url=a['url'],slots=a['slots']) for a in rows
                if '腾飞杯' in a['title'] and '举办西安交通大学' in a['title'] and a['slots'] and not a['owner']][:2][::-1]
    raise ValueError('找不到请求的内容')

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_): pass
    def send(self,code,data,mime='application/json'):
        b=data if isinstance(data,bytes) else st.dump(data).encode('utf8')
        self.send_response(code)
        cache={'image/png':'public, max-age=86400','image/jpeg':'public, max-age=3600'}.get(mime,'no-store')
        for k,v in [('Content-Type',mime if mime.startswith('image/') else mime+'; charset=utf-8'),('Content-Length',str(len(b))),('Cache-Control',cache),
                    ('X-Content-Type-Options','nosniff'),('Referrer-Policy','no-referrer'),('X-Frame-Options','DENY'),
                    ('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")]:
            self.send_header(k,v)
        self.end_headers()
        self.wfile.write(b)
    def allowed(self):
        host=self.headers.get('Host')
        return host in {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'} and self.headers.get('Origin') in (None,'http://'+host)
    def do_GET(self):
        if not self.allowed(): return self.send(403,{'error':'仅限本地使用'})
        media=re.fullmatch(r'/covers/([a-f0-9]{64})/(thumb|full)\.jpg',self.path)
        if media:
            with st.db() as c:raw=covers.image(c,media[1],media[2]=='full')
            if not raw:return self.send(404,{'error':'图片已更新'})
            return self.send(200,raw,'image/jpeg')
        f=ASSETS.get(urlsplit(self.path).path)
        if not f or not (WEB/f).is_file(): return self.send(404,{'error':'未找到页面'})
        mime='image/png' if f.endswith('.png') else 'text/javascript' if f.endswith('js') else 'application/manifest+json' if f.endswith('webmanifest') else mimetypes.guess_type(f)[0] or 'text/plain'
        self.send(200,(WEB/f).read_bytes(),mime)
    def do_POST(self):
        if (not self.allowed() or self.headers.get('X-Campus')!='1' or not self.path.startswith('/api/')
                or self.headers.get_content_type()!='application/json'):
            return self.send(403,{'error':'请从本机应用发起请求'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 1<=n<=(8500000 if self.path in ('/api/ocr','/api/fileText','/api/recognizeNotice') else 70000): raise ValueError('输入数据为空或过长')
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict): raise ValueError('需要 JSON 参数')
            uid=data.pop('uid','lin')
            if uid not in ('lin','yu','me'): raise ValueError('请选择演示档案')
            self.send(200,dispatch(self.path[5:],uid,data))
        except (BrokenPipeError,ConnectionResetError): return
        except (ValueError,KeyError,TypeError) as e: self.send(400,dict(error=str(e)[:130]))
        except OSError as e: self.send(502,dict(error=src.issue(e)))
        except Exception:
            traceback.print_exc()
            self.send(500,dict(error='暂时无法完成，请重试'))

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int,default=8787)
    p.add_argument('--no-browser',action='store_true')
    p.add_argument('--offline',action='store_true')
    p.add_argument('--rehearse',action='store_true',help='Offline rehearsal with a fresh temporary database and the snapshot date')
    args=p.parse_args()
    if args.rehearse:
        args.offline=True
        with tempfile.TemporaryDirectory(dir=src.ROOT,prefix='.radar-rehearsal-') as folder:
            st.HOME=src.ROOT/folder
            st.use_snapshot_clock()
            return serve(args)
    serve(args)

def serve(args, *, address='127.0.0.1', handler=Handler):
    url='http://'+address+':'+str(args.port)
    try: server=ThreadingHTTPServer((address,args.port),handler)
    except OSError:
        if not args.no_browser: webbrowser.open(url)
        print('Port already in use:',url)
        return
    st.init()
    if args.offline:
        os.environ['CAMPUS_OFFLINE']='1'
        with st.db(True) as c: st.set_state(c,'beat','')
    jobs.notify()
    worker=None
    if not args.offline and os.getenv('CAMPUS_SKIP_POLLER')!='1':
        def start():
            return subprocess.Popen([sys.executable,'-X','utf8',str(src.ROOT/'radar_jobs.py')],cwd=src.ROOT,
                  stdin=subprocess.PIPE,env={**{k:v for k,v in os.environ.items() if 'KEY' not in k and 'TOKEN' not in k},'CAMPUS_PARENT_PIPE':'1'},
                  creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        worker=start()
        import radar_feed
        threading.Thread(target=radar_feed.loop,daemon=True).start()
    print('交大来信',url,flush=True)
    if not args.no_browser: threading.Timer(.45,webbrowser.open,args=(url,)).start()
    server.timeout=2
    try:
        with server:
            while True:
                server.handle_request()
                if worker and worker.poll() is not None: worker=start()
    except KeyboardInterrupt: pass
    finally:
        if worker and worker.poll() is None: worker.terminate();worker.wait()

if __name__=='__main__': main()
