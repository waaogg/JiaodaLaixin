"""Run browser checks without touching existing users or enabling network requests."""
import os,subprocess,tempfile,threading
from pathlib import Path
import demo
import radar_store as st
import radar_jobs as jobs

def main():
    with tempfile.TemporaryDirectory(dir=st.src.ROOT,prefix='.radar-qa-') as name:
        st.HOME=Path(name)
        st.use_snapshot_clock()
        os.environ['CAMPUS_OFFLINE']='1'
        st.init()
        jobs.notify()
        with demo.ThreadingHTTPServer(('127.0.0.1',0),demo.Handler) as server:
            t=threading.Thread(target=server.serve_forever,daemon=True)
            t.start()
            try:
                env={k:v for k,v in os.environ.items() if 'KEY' not in k and 'TOKEN' not in k}
                env['CAMPUS_URL']=f'http://127.0.0.1:{server.server_port}'
                subprocess.run(['node','qa_daily.cjs'],env=env,check=True,timeout=100)
            finally:
                server.shutdown()
                t.join()

if __name__=='__main__': main()
