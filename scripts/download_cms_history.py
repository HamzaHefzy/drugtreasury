import json,subprocess,re,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import argparse
p=argparse.ArgumentParser()
p.add_argument('--output',type=Path,default=Path('data/raw/cms'))
a=p.parse_args()
root=a.output
root.mkdir(parents=True,exist_ok=True)
links=json.loads((Path(__file__).resolve().parents[1]/'data/public/cms-links.json').read_text())
def fetch(item):
 year=re.search(r'20\d{2}',item['label']).group();month=item['label'].split()[0].lower()
 p=root/(year+'-'+month+'.zip')
 result=subprocess.run(['curl','-fsSL','--retry','2','--max-time','45',item['url'],'-o',str(p)],capture_output=True,text=True)
 return {**item,'path':str(p),'ok':result.returncode==0,'sha256':hashlib.sha256(p.read_bytes()).hexdigest() if result.returncode==0 else None,'error':result.stderr if result.returncode else None}
with ThreadPoolExecutor(max_workers=5) as pool: results=list(pool.map(fetch,links))
(root/'download-manifest.json').write_text(json.dumps(results,indent=2))
for r in results:print(r['label'],r['ok'])
