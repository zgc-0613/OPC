"""Build the university and platform directory vectors from local MySQL public records."""

import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from build_case_vector_index import grant_local_vector_readers, has_public_source
from import_policy_vectors_pg import copy_value, psql, vector_literal
from policy_vector_pilot import MODEL_NAME, PILOT, QUERY_PREFIX, ROOT, embedder, model_fingerprint, split, unit_vectors


TABLE = 'directory_search.resource_passage'
SOURCES = ROOT / 'opc-backend/src/main/resources/db/directory_vector_sources.sql'
FIELDS = {'category': '分类', 'owner': '学校或运营方', 'location': '地区', 'summary': '简介', 'services': '主要服务'}
PROBES = {
    '宁波哪所高校有港航 AI 微专业，还提供 OPC 创业实践课程？': ('university', {7, 32}),
    '湖北大学的 AI-OPC 孵化有什么学分认定、注册和办公空间支持？': ('university', {8, 33}),
    '广州海珠区有能提供孵化、算力套餐和融资的 OPC 平台吗？': ('platform', {17}),
    '广西南宁面向东盟做 AI 外贸孵化和跨境订单对接的平台是什么？': ('platform', {25}),
}


def read_records(args):
    fields = ('kind', 'id', 'title', 'source_url', *FIELDS, 'verification_status', 'evidence_stamp')
    pairs = ', '.join(f"'{field}', {field}" for field in fields)
    sql = f"SELECT JSON_OBJECT({pairs}) FROM ({SOURCES.read_text(encoding='utf-8')}) AS sources ORDER BY kind, id;"
    command = [args.mysql, '--protocol=TCP', '-h', '127.0.0.1', '-P', str(args.mysql_port), '-u', args.mysql_user,
               '-NBr', '--default-character-set=utf8mb4', 'opc_platform']
    result = subprocess.run(command, input=sql.encode('utf-8'), stdout=subprocess.PIPE, check=True)
    rows = [json.loads(line) for line in result.stdout.decode('utf-8').splitlines() if line.strip()]
    return [row for row in rows if has_public_source(row)]


def build_passages(rows):
    for row in rows:
        key = f"{row['kind']}:{row['id']}"
        text = '\n'.join(f'{label}：{row[field].strip()}' for field, label in FIELDS.items()
                         if isinstance(row[field], str) and row[field].strip())
        for number, fragment in enumerate(split(text), 1):
            yield (f'{key}:{number}', key, row['kind'], row['title'], row['source_url'], row['verification_status'],
                   fragment, row['evidence_stamp'])


def import_index(container, passages, vectors):
    data = ['\t'.join(copy_value(value) for value in (*row, vector_literal(vector)))
            for row, vector in zip(passages, vectors, strict=True)]
    psql(container, '\n'.join((
        'BEGIN;',
        'CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;',
        'CREATE SCHEMA IF NOT EXISTS directory_search;',
        f'''CREATE TABLE IF NOT EXISTS {TABLE} (
             passage_id text PRIMARY KEY, resource_key text NOT NULL, kind text NOT NULL,
             title text NOT NULL, source_url text NOT NULL, verification_status text NOT NULL,
             content text NOT NULL, evidence_stamp text NOT NULL, embedding public.vector(512) NOT NULL);''',
        f'LOCK TABLE {TABLE} IN SHARE ROW EXCLUSIVE MODE;',
        f'CREATE TEMP TABLE incoming_directory_passage (LIKE {TABLE}) ON COMMIT DROP;',
        'COPY incoming_directory_passage (passage_id,resource_key,kind,title,source_url,verification_status,content,evidence_stamp,embedding) FROM STDIN;',
        *data, r'\.',
        f'DELETE FROM {TABLE};',
        f'INSERT INTO {TABLE} SELECT * FROM incoming_directory_passage;',
        grant_local_vector_readers(TABLE),
        'COMMIT;', '',
    )))


def verify(container, model, np):
    vectors = unit_vectors(np, list(model.embed([QUERY_PREFIX + question for question in PROBES])))
    results = []
    for (question, (kind, ids)), vector in zip(PROBES.items(), vectors, strict=True):
        literal = vector_literal(vector)
        sql = f'''SELECT resource_key, min(embedding <=> '{literal}'::vector) AS distance
                  FROM {TABLE} WHERE kind = '{kind}' GROUP BY resource_key
                  HAVING min(embedding <=> '{literal}'::vector) <= 0.46 ORDER BY distance, resource_key LIMIT 3;'''
        keys = [line.split('|', 1)[0] for line in psql(container, sql).splitlines()]
        expected = sorted(f'{kind}:{id}' for id in ids)
        results.append({'question': question, 'expected': expected, 'matches': keys,
                        'passed': any(key in expected for key in keys)})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mysql', default='mysql', help='MySQL client executable. Set MYSQL_PWD in the environment.')
    parser.add_argument('--mysql-port', type=int, default=3306)
    parser.add_argument('--mysql-user', default='root')
    parser.add_argument('--container', default='opc-pgvector-dev')
    parser.add_argument('--model-cache', type=Path, default=PILOT / 'models')
    parser.add_argument('--output', type=Path, default=ROOT / 'outputs' / 'directory-vector-index')
    args = parser.parse_args()

    records = read_records(args)
    counts = Counter(row['kind'] for row in records)
    if not counts['university'] or not counts['platform']:
        raise SystemExit('Both public university and platform records are needed to refresh their combined index')
    passages = list(build_passages(records))
    checksum = model_fingerprint(args.model_cache)
    policy_index = PILOT / 'index-all-materials' / 'index.json'
    if not checksum or (policy_index.is_file() and checksum != json.loads(policy_index.read_text(encoding='utf-8'))['model_sha256']):
        raise SystemExit('Use the existing BGE model for policy and case retrieval')
    model, np = embedder(args.model_cache)
    vectors = unit_vectors(np, list(model.embed((f'{row[3]}\n{row[6]}' for row in passages), batch_size=16)))
    if vectors.shape != (len(passages), 512):
        raise ValueError('Unexpected vector count or dimensions')
    import_index(args.container, passages, vectors)
    actual = psql(args.container, f'SELECT count(DISTINCT resource_key),count(*) FROM {TABLE};')
    if actual != f'{len(records)}|{len(passages)}':
        raise ValueError(f'Imported row counts do not match the input: {actual}')
    results = verify(args.container, model, np)
    report = {'model': MODEL_NAME, 'model_sha256': checksum, 'records': dict(counts), 'passages': len(passages),
              'status_counts': dict(Counter(f"{row['kind']}:{row['verification_status']}" for row in records)),
              'queries': results}
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / 'index.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"Indexed {counts['university']} university and {counts['platform']} platform entries ({len(passages)} passages).")
    if not all(item['passed'] for item in results):
        raise SystemExit('Some sample queries did not find the expected entry. Check index.json.')
    print(f'Passed {len(results)} directory semantic queries.')


if __name__ == '__main__':
    main()
