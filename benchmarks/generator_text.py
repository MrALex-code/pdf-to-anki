"""Isolate offline card generation, reusing the accepted synthetic text format."""
import hashlib,json,statistics,subprocess,sys,time
from pathlib import Path
repo=Path(sys.argv[1]).resolve()
if '--child' in sys.argv:
    sys.path.insert(0,str(repo))
    from src.extractor import Section
    from src.generator import generate_flashcards
    sections=[Section(f'CHAPITRE {i:03d}','\n'.join(f'Sequence {i:03d}-{j:03d} documents a synthetic experimental measurement without any external data.' for j in range(1,181)),i) for i in range(1,26)]
    start=time.perf_counter();cards=generate_flashcards(sections);elapsed=time.perf_counter()-start
    print(json.dumps({'seconds':elapsed,'cards':len(cards),'sha256':hashlib.sha256(json.dumps([c.__dict__ for c in cards],ensure_ascii=False,sort_keys=True).encode()).hexdigest()}))
else:
    samples=[json.loads(subprocess.check_output([sys.executable,__file__,str(repo),'--child'],text=True)) for _ in range(7)]
    print(json.dumps({'median_seconds':statistics.median(s['seconds'] for s in samples),'samples':samples},indent=2))
