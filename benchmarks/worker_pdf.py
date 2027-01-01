"""Reproducible Cartéclat benchmark using synthetic PDF fixtures only."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import time

import pymupdf as fitz


def fixtures(directory):
    directory.mkdir(exist_ok=True, parents=True)
    for name,pages in [('accepted',25),('oversize',150)]:
        path=directory/f'{name}.pdf'
        if path.exists(): continue
        with fitz.open() as doc:
            for i in range(1,pages+1):
                page=doc.new_page(width=1000,height=2500)
                lines=[f'CHAPITRE {i:03d}']+[f'Sequence {i:03d}-{j:03d} documents a synthetic experimental measurement without any external data.' for j in range(1,181)]
                page.insert_text((40,40),'\n'.join(lines),fontsize=8)
            doc.save(path,deflate=True)


def child(repo,path):
    sys.path.insert(0,str(repo.resolve()))
    from src.gui_worker import generate_document
    start=time.perf_counter()
    try:
        out=generate_document(path)
        details={'status':'ok','cards':len(out['cards']),'sha256':hashlib.sha256(json.dumps(out,ensure_ascii=False,sort_keys=True).encode()).hexdigest()}
    except ValueError as error:
        details={'status':'rejected','error':str(error)}
    return dict(details, seconds=time.perf_counter()-start, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('repo',type=Path);parser.add_argument('directory',type=Path);parser.add_argument('--child',type=Path);parser.add_argument('--runs',type=int,default=5)
    args=parser.parse_args()
    if args.child:
        print(json.dumps(child(args.repo,args.child),ensure_ascii=False));return
    fixtures(args.directory)
    result={'python':sys.version.split()[0],'pymupdf':fitz.VersionBind,'runs':args.runs,'fixtures':{}}
    for name in ('accepted','oversize'):
        path=args.directory/f'{name}.pdf'; samples=[]
        for _ in range(args.runs):
            value=subprocess.check_output([sys.executable,__file__,str(args.repo),str(args.directory),'--child',str(path)],text=True)
            samples.append(json.loads(value))
        result['fixtures'][name]={'bytes':path.stat().st_size,'median_seconds':statistics.median(s['seconds'] for s in samples),'median_peak_rss_kib':statistics.median(s['peak_rss_kib'] for s in samples),'samples':samples}
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
