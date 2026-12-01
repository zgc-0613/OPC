import re
from pathlib import Path
import requests
from bs4 import BeautifulSoup

url = 'https://jsnews.jschina.com.cn/jsyw/202608/t20260823_s6a8a4b10e4b027d1d0a3a13d.shtml'
r = requests.get(url, headers={'User-Agent': 'Mozilla/5.0'}, timeout=20)
output_dir = Path('outputs/archive/case-source/V1-20260824')
output_dir.mkdir(parents=True, exist_ok=True)
for enc in ('utf-8', 'gb18030'):
    soup = BeautifulSoup(r.content, 'html.parser', from_encoding=enc)
    for node in soup(['script', 'style', 'noscript']):
        node.decompose()
    text = re.sub(r'\s+', ' ', soup.get_text(' ', strip=True))
    (output_dir / f'case2-{enc}.txt').write_text(text, encoding='utf-8')
    print(enc, text[:2000])
