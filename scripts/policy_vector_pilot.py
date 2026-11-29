"""Build or query a local dense vector index of extracted FindOPC policy passages."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
from importlib.util import find_spec
import json
import os
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / 'outputs' / 'policy-vector-pilot'
MODEL_NAME = 'BAAI/bge-small-zh-v1.5'
QUERY_PREFIX = '为这个句子生成表示以用于检索相关文章：'
CHUNK_CHARS = 330
OVERLAP_CHARS = 45
SUPPORTING_MATERIAL_TYPES = {'news_report', 'policy_summary', 'press_conference'}


def is_eligible(row):
    return (row['extraction_status'] == 'full_candidate'
            and row['status'] == row['source_status'] == 'published'
            and row['evidence_status'] == row['source_evidence_status'] == 'verified'
            and (row['nature'] or row.get('reviewed_nature')) == 'formal_policy')


def split(text):
    start = 0
    while start < len(text):
        stop = min(start + CHUNK_CHARS, len(text))
        if stop < len(text):
            window = text[start + CHUNK_CHARS // 2:stop]
            ends = list(re.finditer(r'[。！？；\n]', window))
            if ends:
                stop = start + CHUNK_CHARS // 2 + ends[-1].end()
        passage = text[start:stop].strip()
        if passage:
            yield passage
        if stop == len(text):
            break
        start = stop - OVERLAP_CHARS


def read_passages(corpus, records):
    for row in records:
        full_text = is_eligible(row)
        material_type = 'policy_full_text' if full_text else row.get('retrieval_material_type')
        if not full_text and material_type not in SUPPORTING_MATERIAL_TYPES:
            continue
        text_path = row['text_path'] if full_text else row['retrieval_text_path']
        text_sha256 = row['text_sha256'] if full_text else row['retrieval_text_sha256']
        text_bytes = (corpus / text_path).read_bytes()
        if hashlib.sha256(text_bytes).hexdigest() != text_sha256:
            raise ValueError(f"Text checksum mismatch for policy {row['id']}")
        pages_path = (corpus / text_path).with_name('pages.json')
        pages = json.loads(pages_path.read_text(encoding='utf-8')) if full_text and pages_path.is_file() else [
            {'page': None, 'text': text_bytes.decode('utf-8')}]
        for page in pages:
            for index, text in enumerate(split(page['text']), 1):
                yield {'id': f"policy:{row['id']}:{page['page'] or 0}:{index}",
                       'policy_id': row['id'], 'title': row['title'], 'text': text,
                       'url': row['extracted_url'], 'material_type': material_type,
                       'source_title': row.get('retrieval_source_title'), 'source_type': row.get('source_type'),
                       'source_publisher': row.get('source_publisher'),
                       'page': page['page'], 'region_id': row['region_id'],
                       'publish_date': row['publish_date'], 'document_no': row['document_no'],
                       'evidence_revision': row['evidence_revision']}


def embedder(model_cache):
    local_tools = PILOT / 'tools'
    if find_spec('fastembed') is None and local_tools.is_dir():
        sys.path.insert(0, str(local_tools))
    os.environ.setdefault('HF_HUB_DISABLE_IMPLICIT_TOKEN', '1')
    os.environ.setdefault('HF_HOME', str(PILOT / 'hf-cache'))
    from fastembed import TextEmbedding
    import numpy as np

    model = TextEmbedding(MODEL_NAME, cache_dir=str(model_cache), threads=2, local_files_only=True)
    return model, np


def unit_vectors(np, vectors):
    values = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(values, axis=1, keepdims=True)
    if not np.isfinite(values).all() or (norms == 0).any():
        raise ValueError('Embedding model returned invalid vectors')
    return values / norms


def build(args):
    manifest_bytes = (args.corpus / 'manifest.json').read_bytes()
    rows = json.loads(manifest_bytes)['records']
    passages = list(read_passages(args.corpus, rows))
    if not passages:
        raise SystemExit('No reviewed material is eligible for indexing')
    if args.index.exists():
        raise SystemExit(f'Choose a new output path: {args.index}')
    model, np = embedder(args.model_cache)
    vectors = unit_vectors(np, list(model.embed(
        (f'{row["title"]}\n{row["text"]}' for row in passages), batch_size=16)))
    if len(vectors) != len(passages):
        raise ValueError('Number of vectors does not match the passage list')
    args.index.mkdir(parents=True, exist_ok=False)
    np.save(args.index / 'vectors.npy', vectors, allow_pickle=False)
    with (args.index / 'passages.jsonl').open('w', encoding='utf-8') as file:
        for row in passages:
            file.write(json.dumps(row, ensure_ascii=False) + '\n')
    materials = {p['policy_id']: p['material_type'] for p in passages}
    material_counts = Counter(materials.values())
    details = {'created_at': datetime.now(timezone.utc).isoformat(), 'model': MODEL_NAME,
               'model_sha256': model_fingerprint(args.model_cache),
               'fastembed_version': version('fastembed'), 'dimensions': vectors.shape[1],
               'manifest_sha256': hashlib.sha256(manifest_bytes).hexdigest(),
               'corpus_status_counts': dict(Counter(row['extraction_status'] for row in rows)),
               'policy_count': material_counts['policy_full_text'], 'record_count': len(materials),
               'material_counts': dict(material_counts), 'passage_count': len(passages),
               'chunk_chars': CHUNK_CHARS, 'overlap_chars': OVERLAP_CHARS, 'query_prefix': QUERY_PREFIX}
    (args.index / 'index.json').write_text(json.dumps(details, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(details, ensure_ascii=False))


def model_cache_artifact(cache):
    snapshot = cache / 'models--Qdrant--bge-small-zh-v1.5'
    ref = snapshot / 'refs' / 'main'
    if ref.is_file():
        path = snapshot / 'snapshots' / ref.read_text(encoding='utf-8').strip() / 'model_optimized.onnx'
        if path.is_file():
            return path
    return next(cache.rglob('model_optimized.onnx'), None)


def model_fingerprint(cache):
    artifact = model_cache_artifact(cache)
    if artifact:
        with artifact.open('rb') as file:
            return hashlib.file_digest(file, 'sha256').hexdigest()
    return None


def search(args):
    model, np = embedder(args.model_cache)
    details = json.loads((args.index / 'index.json').read_text(encoding='utf-8'))
    if details['model_sha256'] and model_fingerprint(args.model_cache) != details['model_sha256']:
        raise ValueError('Current model differs from the indexed model')
    rows = [json.loads(line) for line in (args.index / 'passages.jsonl').read_text(encoding='utf-8').splitlines()]
    vectors = np.load(args.index / 'vectors.npy', allow_pickle=False)
    if vectors.shape != (len(rows), details['dimensions']):
        raise ValueError('Passage list and vector matrix do not match')
    question = unit_vectors(np, list(model.embed([details['query_prefix'] + args.question])))[0]
    scores = vectors @ question
    indices = np.argsort(-scores, kind='stable')[:args.top]
    print(json.dumps([dict(rows[int(i)], score=round(float(scores[i]), 4)) for i in indices], ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-cache', type=Path, default=PILOT / 'models')
    parser.add_argument('--index', type=Path, default=PILOT / 'index')
    commands = parser.add_subparsers(required=True)
    build_parser = commands.add_parser('build')
    build_parser.add_argument('--corpus', type=Path, default=PILOT / 'corpus-live')
    build_parser.set_defaults(command=build)
    search_parser = commands.add_parser('search')
    search_parser.add_argument('question')
    search_parser.add_argument('--top', type=int, default=5, choices=range(1, 21))
    search_parser.set_defaults(command=search)
    args = parser.parse_args()
    args.command(args)


if __name__ == '__main__':
    main()
