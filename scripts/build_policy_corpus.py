"""Extract a reproducible policy corpus from a read-only JSON database snapshot."""

import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
import csv
from datetime import datetime, timezone
import hashlib
import io
import ipaddress
import json
from pathlib import Path
import re
import socket
import unicodedata
from urllib.parse import urljoin, urlsplit
from zipfile import ZipFile
from xml.etree import ElementTree

from bs4 import BeautifulSoup
from pypdf import PdfReader
import requests


ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / 'outputs' / 'policy-vector-pilot'
LEGACY = ROOT / 'outputs' / 'archive/policy-corpus/V1-20260826/policy-full-text-manifest-20260826.json'
LEGACY_TEXT = ROOT / 'outputs' / 'archive/policy-corpus/V1-20260826/texts'
MAX_BYTES = 16 * 1024 * 1024
MANAGED_DNS_SUBNET = ipaddress.ip_network('198.18.0.0/15')
CONTENT = ('.TRS_Editor, .TRS_UEDITOR, #UCAP-CONTENT, #zoom, #Zoom, #vsb_content, '
           '#articleContent, #article-content, #article_content, .article-content, .article_content, '
           '.articleCon, .article-body, .detail-content, .detail_content, .zwgk-article, '
           '.Custom_UnionStyle, [itemprop=articleBody], article, main')
SITE_CONTENT = {
    'www.changzhou.gov.cn': '#GovInfoContent, .GovInfoContent',
    'www.ningbo.gov.cn': '.zoom',
    'www.gd.gov.cn': '#zw, .zw',
    'www.zhxz.gov.cn': '.info-skin-02, .content-box.content-bd',
    'kjt.sc.gov.cn': '#newsCon, .newsCon',
    'www.bjchy.gov.cn': '#content_article, .content_article',
    'public.zhengzhou.gov.cn': '.content-gov-doc',
    'kjt.ah.gov.cn': '.j-fontContent',
    'www.ny.gov.cn': '#zhengwen, .zhengwen',
    'www.sqsc.gov.cn': '.Section0, #Section0',
    'm.zzhkgq.gov.cn': '#content, .content',
    'gxt.hunan.gov.cn': '.j-show-body',
    'sst.suzhou.gov.cn': '.ui-box-detail_easy',
    'iitb.hainan.gov.cn': '.zoomcon',
    'zfgb.hangzhou.gov.cn': '.document-roll, #html_content',
    'www.dlhitech.gov.cn': '.fen-article-con',
}
CLAUSE = re.compile(r'第[一二三四五六七八九十百0-9]+[条章节]|[一二三四五六七八九十]+、|[（(][一二三四五六七八九十0-9]+[）)]|(?:^|\n)\s*[0-9]{1,2}[.．、](?![0-9])|申报条件|支持措施|实施期限')
NOTICE_ONLY = re.compile(r'(详见|见|参见|如下)附件|请下载附件|附件中查看')
COMMENTARY_HEADING = re.compile(r'政策解读|新闻发布会|文字实录|一图读懂|图解[：:]')
COMMENTARY_START = re.compile(r'各位记者朋友|各位媒体朋友|省委宣传部外宣新闻处|了解该政策的起草|政策解读如下')
TRAILING_WEB_LABEL = re.compile(r'^(?:相关链接|相关阅读|扫一扫|上一篇|下一篇|【打印本页】|【关闭窗口】)(?:[\s：:>（(]|$)')
RESTRICTED = re.compile(r'访问受限|安全验证|访问过于频繁|请开启JavaScript|页面不存在|找不到页面|网站防火墙|网络安全策略|Access Denied|Just a moment', re.I)


def key(text):
    return re.sub(r'[^\w\u3400-\u9fff]', '', unicodedata.normalize('NFKC', text or '')).lower()


def url_key(url):
    parts = urlsplit(url or '')
    return (parts.hostname, parts.path.rstrip('/'), parts.query)


def is_official(url):
    host = urlsplit(url or '').hostname or ''
    return host == 'gov.cn' or host.endswith('.gov.cn')


def candidates(row):
    seen = set()
    urls = []
    for field in ('original_url', 'evidence_url', 'source_url'):
        for url in re.findall(r'https?://[^\s；;，、<>"“”]+', row.get(field) or '', re.I):
            url = url.rstrip('。；）')
            if url not in seen:
                seen.add(url)
                urls.append((field, url))
    return urls[:5]


def validate_public_url(url, managed_hosts):
    parts = urlsplit(url)
    if parts.scheme not in {'http', 'https'} or not parts.hostname or parts.username or parts.password:
        raise ValueError('not a public HTTP URL')
    if parts.port not in {None, 80, 443}:
        raise ValueError('not a standard web port')
    addresses = [ipaddress.ip_address(info[4][0]) for info in socket.getaddrinfo(parts.hostname, parts.port or 443)]
    managed_host = managed_hosts is not None and (parts.hostname in managed_hosts or is_official(url))
    if not addresses or any(not (ip.is_global or (managed_host and ip in MANAGED_DNS_SUBNET)) for ip in addresses):
        raise ValueError('non-public host')


def fetch(session, url, managed_hosts):
    for _ in range(5):
        validate_public_url(url, managed_hosts)
        with session.get(url, allow_redirects=False, stream=True, timeout=(4, 8)) as response:
            if response.is_redirect:
                url = urljoin(url, response.headers['Location'])
                continue
            response.raise_for_status()
            raw = bytearray()
            for block in response.iter_content(65536):
                raw.extend(block)
                if len(raw) > MAX_BYTES:
                    raise ValueError('download exceeds size limit')
            return bytes(raw), url, response.headers.get('Content-Type', '')
    raise ValueError('redirect limit exceeded')


def clean(text):
    return '\n'.join(line for raw in text.splitlines() if (line := ' '.join(raw.split())))


def identity(row, text):
    normalized = key(text)
    title = key(row['title'])
    doc_no = key(row.get('document_no'))
    compact_title = re.sub(r'^(?:关于印发|印发|关于发布|发布|关于)', '', title)
    compact_title = re.sub(r'(?:的通知|通知|公告)$', '', compact_title)
    return ((len(title) >= 8 and title in normalized)
            or (len(compact_title) >= 10 and compact_title in normalized)
            or (len(doc_no) >= 6 and doc_no in normalized))


def html_page(raw, link):
    if raw.startswith(b'\xef\xbb\xbf'):
        body = raw.decode('utf-8-sig')
    else:
        try:
            body = raw.decode('utf-8')
        except UnicodeDecodeError:
            body = raw.decode('gb18030', errors='replace')
    soup = BeautifulSoup(body, 'html.parser')
    for node in soup.select('script, style, noscript, nav, footer, iframe, template, svg, aside'):
        node.decompose()
    heads = ' '.join(node.get_text(' ', strip=True) for node in soup.select('title, h1, h2')[:7])
    site_selector = SITE_CONTENT.get(urlsplit(link).hostname)
    nodes = (soup.select(site_selector) if site_selector else []) or soup.select(CONTENT)
    strong = bool(nodes)
    nodes = nodes or soup.select('#content, .content, #main, .main') or [soup.body or soup]
    texts = []
    for node in nodes:
        lines = clean(node.get_text('\n', strip=True)).splitlines()
        while lines and TRAILING_WEB_LABEL.match(lines[-1]):
            lines.pop()
        texts.append('\n'.join(lines))
    text = max(texts, key=lambda t: (bool(CLAUSE.search(t)), len(t)), default='')
    links = []
    for node in soup.select('a[href]'):
        href = urljoin(link, node['href'])
        label = node.get_text(' ', strip=True)
        parts = urlsplit(href)
        if not is_official(href) and parts.hostname != urlsplit(link).hostname:
            continue
        path = parts.path.lower()
        is_file = path.endswith(('.pdf', '.docx', '.doc')) or (
            'download' in path and label.lower().endswith(('.pdf', '.docx', '.doc')))
        original_page = label in {'政策原文', '查看原文', '文件原文'} and href != link
        if is_file or original_page:
            links.append((original_page or bool(re.search(r'正文|政策|关于|措施|办法|方案|规定|通知', label)), href))
    attachments = list(dict.fromkeys(href for _, href in sorted(links, key=lambda p: not p[0])))[:3]
    return text, heads, strong, attachments


def assess(row, raw, url, content_type):
    attachments = []
    pages = []
    scope = 'html_content'
    if raw.startswith(b'%PDF'):
        scope = 'pdf'
        reader = PdfReader(io.BytesIO(raw))
        if len(reader.pages) > 140:
            raise ValueError('PDF exceeds page limit')
        pages = [{'page': i, 'text': clean(page.extract_text() or '')} for i, page in enumerate(reader.pages, 1)]
        text = '\n\n'.join(p['text'] for p in pages if p['text'])
        heads, strong = '', True
    elif raw.startswith(b'PK\x03\x04'):
        scope = 'docx'
        with ZipFile(io.BytesIO(raw)) as docx:
            if 'word/document.xml' not in docx.namelist():
                return None, [], 'unsupported_zip'
            member = docx.getinfo('word/document.xml')
            if member.file_size > MAX_BYTES:
                raise ValueError('DOCX text exceeds size limit')
            xml = ElementTree.fromstring(docx.read(member))
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        text = clean('\n'.join(''.join(e.text or '' for e in p.findall('.//w:t', ns)) for p in xml.findall('.//w:p', ns)))
        heads, strong = '', True
    elif raw.startswith(b'\xd0\xcf\x11\xe0'):
        return None, [], 'legacy_office_attachment'
    elif 'html' in content_type or raw.lstrip().startswith((b'<', b'\xef\xbb\xbf<')):
        text, heads, strong, attachments = html_page(raw, url)
    else:
        return None, [], 'unsupported_format'
    matched = identity(row, heads + '\n' + text[:2500])
    if len(text) < 90 or RESTRICTED.search((heads + '\n' + text)[:480]):
        reason = 'pdf_needs_ocr' if scope == 'pdf' and len(text) < 90 else 'empty_or_blocked_page'
        return None, attachments if matched else [], reason
    clause_count = len(CLAUSE.findall(text))
    partial = bool(pages and any(len(p['text']) < 10 for p in pages))
    gazette = len(pages) > 3 and '公报' in key(pages[0]['text']) and '目录' in key(pages[0]['text'])
    notice = len(text) < 1800 and bool(attachments and NOTICE_ONLY.search(text))
    commentary = scope == 'html_content' and (bool(COMMENTARY_HEADING.search(heads)) or bool(COMMENTARY_START.search(text[:300])))
    likely_body = matched and strong and not partial and not notice and not gazette and not commentary and (
        clause_count >= 2 or (scope != 'html_content' and len(text) >= 360 and clause_count > 0)
    )
    full_candidate = likely_body and is_official(url)
    result = {'url': url, 'format': scope, 'text': text, 'pages': pages, 'raw': raw,
              'status': 'full_candidate' if full_candidate else 'needs_review',
              'reason': 'automatic_title_and_body_match' if full_candidate else (
                  'policy_commentary' if commentary else 'attachment_notice' if notice else
                  'gazette_requires_page_selection' if gazette else
                  'partially_extractable_pdf' if partial else
                  'nonofficial_source' if likely_body else 'body_or_identity_needs_review'),
              'rank': (int(full_candidate), int(matched), int(not notice), int(strong), min(clause_count, 10), min(len(text), 12000))}
    return result, attachments if matched else [], result['reason']


def legacy_candidate(row, cached, urls):
    allowed = {url_key(url) for _, url in urls}
    matches = [record for record in cached if key(record.get('title')) == key(row['title'])
               and url_key(record.get('selectedUrl')) in allowed and record.get('textFile')]
    for old in matches:
        name = str(old['textFile']).replace('\\', '/').rsplit('/', 1)[-1]
        path = LEGACY_TEXT / name
        if re.fullmatch(r'\d+\.txt', name) and path.is_file():
            text = clean(path.read_text(encoding='utf-8-sig'))
            if len(text) >= 90 and not RESTRICTED.search(text[:480]):
                return {'url': old['selectedUrl'], 'format': 'legacy_text', 'text': text, 'pages': [],
                        'raw': None, 'status': 'needs_review', 'reason': 'legacy_title_and_link_match',
                        'rank': (0, 1, 0, 0, 0, 0)}
    return None


def collect(row, cached, managed_hosts, supplemental_urls, archived_source=None):
    urls = [('supplement', url) for url in supplemental_urls] + candidates(row)
    old = legacy_candidate(row, cached, urls)
    queue = list(urls)
    seen, attempts = set(), []
    best = None
    if archived_source:
        path, url = archived_source
        best, links, note = assess(row, path.read_bytes(), url, 'text/html')
        attempts.append({'field': 'saved_html', 'url': url, 'result': note})
        if best and best['status'] == 'full_candidate':
            return best, attempts
        queue[0:0] = [('attachment', link) for link in links]
    with requests.Session() as session:
        session.trust_env = False
        session.headers.update({'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) FindOPC-Policy-Corpus/1.0',
                                'Accept-Language': 'zh-CN,zh;q=0.9'})
        while queue and len(seen) < 7:
            field, url = queue.pop(0)
            if url in seen:
                continue
            seen.add(url)
            attempt = {'field': field, 'url': url}
            try:
                raw, final_url, content_type = fetch(session, url, managed_hosts)
                result, links, note = assess(row, raw, final_url, content_type)
                attempt.update({'final_url': final_url, 'result': note})
                queue[0:0] = [('attachment', link) for link in links if link not in seen]
                if result and (best is None or result['rank'] > best['rank']):
                    best = result
            except requests.HTTPError as exc:
                attempt['result'] = f'http_{exc.response.status_code}'
            except Exception as exc:
                attempt['result'] = type(exc).__name__
            attempts.append(attempt)
            if best and best['status'] == 'full_candidate':
                break
    if old and (best is None or old['rank'] > best['rank']):
        best = old
    return best, attempts


def json_write(path, payload):
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(path)


def write_reports(out, snapshot_hash, rows):
    ordered = sorted(rows, key=lambda row: row['id'])
    json_write(out / 'manifest.json', {'created_at': datetime.now(timezone.utc).isoformat(),
               'snapshot_sha256': snapshot_hash, 'records': ordered})
    fields = ['id', 'title', 'status', 'nature', 'reviewed_nature', 'extraction_status', 'reason', 'format',
              'text_chars', 'first_pdf_page', 'last_pdf_page', 'original_url', 'extracted_url',
              'source_type', 'source_publisher', 'text_path', 'retrieval_material_type', 'retrieval_text_path']
    with (out / 'coverage.csv').open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        for row in ordered:
            writer.writerow({k: "'" + v if isinstance(v, str) and v.startswith(('=', '+', '-', '@')) else v for k, v in row.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot', type=Path, default=DEFAULT / 'snapshot.json')
    parser.add_argument('--out', type=Path, default=DEFAULT / 'corpus')
    parser.add_argument('--workers', type=int, default=8, choices=range(1, 13))
    parser.add_argument('--managed-dns', action='store_true',
                        help='Allow this workspace network proxy range for snapshot and government hosts')
    retries = parser.add_mutually_exclusive_group()
    retries.add_argument('--supplement', type=Path,
                         help='Retry missing rows in an existing corpus using a JSON map of policy IDs to source URLs')
    retries.add_argument('--recheck', action='store_true',
                         help='Retry incomplete rows while preserving existing text unless clearer evidence is obtained')
    args = parser.parse_args()
    snapshot = args.snapshot.read_bytes()
    rows = json.loads(snapshot)['records']
    if not rows or len({r['id'] for r in rows}) != len(rows) or not all(type(r['id']) is int for r in rows):
        raise SystemExit('Invalid policy IDs in snapshot')
    snapshot_hash = hashlib.sha256(snapshot).hexdigest()
    supplemental = {}
    manifest = {}
    if args.supplement or args.recheck:
        prior = json.loads((args.out / 'manifest.json').read_text(encoding='utf-8'))
        if prior['snapshot_sha256'] != snapshot_hash:
            raise SystemExit('The existing corpus was built from a different snapshot')
        manifest = {row['id']: row for row in prior['records']}
        if args.supplement:
            supplemental = {int(id_): urls for id_, urls in json.loads(args.supplement.read_text(encoding='utf-8')).items()}
            if any(i not in manifest or manifest[i]['extraction_status'] == 'full_candidate' for i in supplemental):
                raise SystemExit('Supplemental URLs must belong to incomplete records')
            rows = [row for row in rows if row['id'] in supplemental]
        else:
            rows = [row for row in rows if manifest[row['id']]['extraction_status'] != 'full_candidate']
    else:
        args.out.mkdir(parents=True, exist_ok=False)
    managed_hosts = None
    if args.managed_dns:
        managed_hosts = {urlsplit(url).hostname for row in rows for _, url in candidates(row)}
        managed_hosts.update(urlsplit(url).hostname for urls in supplemental.values() for url in urls)
    cached = json.loads(LEGACY.read_text(encoding='utf-8-sig')) if LEGACY.exists() else []
    with ThreadPoolExecutor(max_workers=args.workers) as executor:
        results = {}
        for row in rows:
            previous = manifest.get(row['id'], {})
            archived = None
            if previous.get('format') == 'html_content':
                source_file = args.out / previous.get('source_path', f'documents/{row["id"]}/source.html')
                if source_file.is_file():
                    archived = (source_file, previous['extracted_url'])
            future = executor.submit(collect, row, cached, managed_hosts, supplemental.get(row['id'], []), archived)
            results[future] = row
        for count, future in enumerate(as_completed(results), 1):
            row = results[future]
            candidate, attempts = future.result()
            previous = manifest.get(row['id'], {})
            previous_attempts = previous.get('attempts', [])
            if previous.get('text_path') and (not candidate or candidate['status'] != 'full_candidate'):
                previous['attempts'] = previous_attempts + attempts
                if count % 10 == 0 or count == len(rows):
                    print(f'{count}/{len(rows)} {dict(Counter(r["extraction_status"] for r in manifest.values()))}', flush=True)
                continue
            result = {**row, 'attempts': previous_attempts + attempts, 'extraction_status': 'missing'}
            if candidate:
                path = args.out / 'documents' / str(row['id'])
                path.mkdir(parents=True, exist_ok=True)
                text_file = path / 'text.txt'
                text_bytes = candidate['text'].encode('utf-8')
                text_file.write_bytes(text_bytes)
                if candidate['pages']:
                    json_write(path / 'pages.json', candidate['pages'])
                if candidate['raw'] is not None:
                    ext = {'pdf': 'pdf', 'docx': 'docx', 'html_content': 'html'}[candidate['format']]
                    source_hash = hashlib.sha256(candidate['raw']).hexdigest()
                    source_file = path / f'source.{ext}'
                    if source_file.exists() and hashlib.sha256(source_file.read_bytes()).hexdigest() != source_hash:
                        source_file = path / f'source-{source_hash[:12]}.{ext}'
                    source_file.write_bytes(candidate['raw'])
                    result.update({'source_sha256': source_hash, 'source_path': source_file.relative_to(args.out).as_posix()})
                result.update({'extraction_status': candidate['status'], 'reason': candidate['reason'],
                               'extracted_url': candidate['url'], 'format': candidate['format'],
                               'text_chars': len(candidate['text']), 'text_sha256': hashlib.sha256(text_bytes).hexdigest(),
                               'text_path': text_file.relative_to(args.out).as_posix()})
            elif any(a['result'] == 'pdf_needs_ocr' for a in attempts):
                result.update({'extraction_status': 'needs_ocr', 'reason': 'pdf_needs_ocr'})
            else:
                result['reason'] = 'no_usable_text' if attempts else 'no_public_url'
            manifest[row['id']] = result
            if count % 10 == 0 or count == len(rows):
                print(f'{count}/{len(rows)} {dict(Counter(r["extraction_status"] for r in manifest.values()))}', flush=True)
    write_reports(args.out, snapshot_hash, manifest.values())


if __name__ == '__main__':
    main()
