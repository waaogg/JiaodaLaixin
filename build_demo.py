"""Package a portable demo from public fixtures, static assets and source files only."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
FOLDER='JiaodaLaixin'
FILES=('README.md','server.py','demo.py','collector.py','channels.json','requirements.txt','demo_public.json',
       'radar_covers.py','radar_cover_media.py','desk/cover-art.js','desk/covers.js','desk/covers.css','test_covers.py','radar_facts.py','test_facts.py','radar_import.py','desk/notice.js','test_recognize.py',
       'radar_ai.py','radar_jobs.py','radar_rules.py','radar_service.py','radar_sources.py','radar_store.py',
       'radar_actions.py','radar_research.py','radar_dates.py','radar_changes.py','radar_files.py','radar_library.py','radar_cards.py','radar_match.py','radar_feed.py','radar_personal.py','radar_run.py','radar_agent.py','radar_web.py','radar_ocr.py','local_ocr.ps1',
       'guides_public.json','demo_analysis.json',
       'desk/autumn.js','desk/autumn.css','desk/xingqing-autumn.png',
       'desk/welcome.js','desk/welcome.css','desk/xingqing-walk.svg','desk/xingqing-tower.svg',
       'desk/threads.js','desk/assistant.js','desk/assistant.css','desk/edition.js','desk/edition.html','desk/daily.css','desk/daily.js','desk/icons.js','desk/app.webmanifest','desk/desk.css','desk/logo.svg','desk/art.svg',
       '启动交大来信.cmd','启动离线演示.cmd','停止交大来信.ps1','Demo使用说明.md',
       'test_upgrade.py','test_demo.py','test_agent.py','test_web.py','test_matrix.py','test_feed.py','test_personal.py',
       'qa_daily.py','qa_daily.cjs','build_demo.py')

def pack(output,previews=False):
    output=Path(output).resolve()
    if output.suffix.lower()!='.zip': raise ValueError('Specify a .zip path')
    seed=json.loads((ROOT/'demo_public.json').read_text('utf8'))
    assert set(seed)=={'articles','date','cache'}
    assert all(not x.get('owner') and x['url'].startswith('https://') for x in seed['articles'])
    assert all('deepseek-v4.1-flash' in key and json.loads(content)['model']=='deepseek-v4.1-flash'
               for key,content,_ in seed['cache'])
    analysis=json.loads((ROOT/'demo_analysis.json').read_text('utf8'))
    assert len(analysis)==21
    assert all('deepseek-v4.1-flash' in key and key.split(':')[0] in ('edition','agent','facts','rank','onboard')
               and isinstance(json.loads(content),dict) for key,content,_ in analysis)
    entries={name:name for name in FILES}
    if previews:
        entries.update({'qa-output/welcome.png':'预览/首次使用.png',
                        'qa-output/daily1440.png':'预览/电脑.png','qa-output/daily390.png':'预览/手机.png'})
    for path in entries:
        if not (ROOT/path).is_file(): raise FileNotFoundError(path)
    output.parent.mkdir(exist_ok=True,parents=True)
    with ZipFile(output,'w',compression=ZIP_DEFLATED,compresslevel=9) as z:
        for name,entry in entries.items():
            z.write(ROOT/name,FOLDER+'/'+entry)
    with ZipFile(output) as z:
        assert z.testzip() is None and len(z.namelist())==len(entries)
        print(output.name, 'bytes',output.stat().st_size,'files',len(entries))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('output')
    parser.add_argument('--previews',action='store_true',help='Include reviewed demo screenshots from qa-output')
    options=parser.parse_args()
    pack(options.output,options.previews)
