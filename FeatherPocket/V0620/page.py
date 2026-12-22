from pathlib import Path
import re
t=Path("test.log").read_text(encoding="utf-8-sig")
assert "INSTRUMENTATION_CODE: -1" in t
s=re.search(r'shoe50=(\d+)ms',t)[1]
p=Path("preview.tpl").read_text(encoding="utf-8-sig").replace('TIME50',f'{int(s)/1000:.1f}').replace('SIZE50',f'{Path("results/shoe50.mp4").stat().st_size/1e6:.1f}')
Path('index.html').write_text(p,encoding='utf8')
