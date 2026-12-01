"""Build a public case vector index from local opc_platform and import it into pgvector."""

import argparse
from collections import Counter
from functools import partial
import json
from pathlib import Path
import subprocess
from urllib.parse import urlsplit

from import_policy_vectors_pg import copy_value, psql, vector_literal
from policy_vector_pilot import MODEL_NAME, PILOT, QUERY_PREFIX, ROOT, embedder, model_fingerprint, split, unit_vectors


CASE_IDS = (3, 4, 7, 9, 10, 11, 12, 13, 14, 16, 20, 24, 27, 28, 30, 33, 36, 37, 41, 44)
TABLE = 'case_search.case_passage'
FIELDS = {'summary': '案例概述', 'business_model': '商业模式', 'ai_tools': 'AI 工具', 'outcome': '实际成效'}
PROBES = {
    '一个员工负责补货巡检，用机械臂做咖啡的零售案例': 4,
    '建筑师自己开发的 AI 三维建筑设计平台': 11,
    '中小商家上传商品图片就能生成推广图文的创业案例': 28,
    '靠 AI 完成漫剧，从二手订单转向一手订单的是哪个案例？': 44,
}
VERIFIED_PROBES = {
    **{question: case_id for question, case_id in PROBES.items() if case_id != 28},
    '案例中做「小加同学」这个营销智能体的是谁，它能帮商家做什么？': 28,
    '谁把小学语文课文做成了课堂上可以播放的 AI 微电影？': 64,
    '哪家初创企业为具身机器人训练搭建世界模型，并采集真实场景数据？': 118,
    '哪场长三角 OPC 大会启动了吴江的太湖云湾人工智能集聚区？': 104,
    '哪位创业者开发线上小程序帮助康复师管理患者的居家康复训练？': 15,
    '哪个案例把五线谱识别后自动转换成简谱？': 37,
    '土星环主要由什么物质组成？': None,
}
BROADER_PROBES = {question: case_id for question, case_id in PROBES.items() if case_id == 28}


def case_query(scope='pilot'):
    cohort_filter = f"AND c.id IN ({','.join(map(str, CASE_IDS))})" if scope == 'pilot' else ''
    return f"""
        SELECT JSON_OBJECT('case_id', c.id, 'title', c.title, 'category', c.category,
                           'subcategory', c.subcategory, 'summary', c.summary, 'business_model', c.business_model,
                           'ai_tools', c.ai_tools, 'outcome', c.outcome,
                           'source_url', TRIM(s.url), 'source_title', s.title, 'source_publisher', s.publisher,
                           'evidence_stamp', CONCAT(c.id, ':', COALESCE(c.evidence_revision,0), ':',
                                                    s.id, ':', COALESCE(s.evidence_revision,0)))
        FROM case_items c INNER JOIN sources s ON s.id = c.source_id
        WHERE c.status = 'published' AND s.status = 'published'
          AND c.ai_evidence_status = 'verified' AND s.ai_evidence_status = 'verified'
          AND TRIM(s.title) <> '' AND TRIM(s.publisher) <> ''
          AND (LOWER(TRIM(s.url)) LIKE 'http://%' OR LOWER(TRIM(s.url)) LIKE 'https://%')
          {cohort_filter}
        ORDER BY c.id;
    """


def has_public_source(row):
    try:
        url = urlsplit(row['source_url'] or '')
        return url.scheme in ('http', 'https') and bool(url.hostname)
    except ValueError:
        return False


def parse_cases(output, scope='pilot'):
    rows = [json.loads(line) for line in output.splitlines() if line.strip()]
    rows = [row for row in rows if has_public_source(row)]
    if scope == 'pilot':
        missing = sorted(set(CASE_IDS) - {row['case_id'] for row in rows})
        if missing:
            raise SystemExit(f'Sample cases missing a verified public source: {missing}')
    if not rows:
        raise SystemExit('No eligible public cases with a valid source URL')
    return rows


def read_cases(args):
    command = [args.mysql, '--protocol=TCP', '-h', '127.0.0.1', '-P', str(args.mysql_port), '-u', args.mysql_user,
               '-NBr', '--default-character-set=utf8mb4', 'opc_platform']
    result = subprocess.run(command, input=case_query(args.scope).encode('utf-8'), stdout=subprocess.PIPE, check=True)
    return parse_cases(result.stdout.decode('utf-8'), args.scope)


def build_passages(rows):
    for row in rows:
        text = '\n'.join(f'{label}：{row[field].strip()}' for field, label in FIELDS.items()
                         if isinstance(row[field], str) and row[field].strip())
        if not text:
            raise ValueError(f"No indexable text for case {row['case_id']}")
        for number, passage in enumerate(split(text), 1):
            yield dict(passage_id=f"case:{row['case_id']}:{number}", case_id=row['case_id'], title=row['title'],
                       category=row['category'], subcategory=row['subcategory'], content=passage,
                       source_url=row['source_url'], source_title=row['source_title'],
                       source_publisher=row['source_publisher'], evidence_stamp=row['evidence_stamp'])


def grant_local_vector_readers(table):
    schema = table.split('.', 1)[0]
    return f'''DO $$ DECLARE reader text; BEGIN
        FOR reader IN SELECT rolname FROM pg_roles WHERE rolname IN ('opc_rag_reader', 'opc_vector_reader') LOOP
            EXECUTE format('GRANT USAGE ON SCHEMA {schema} TO %I', reader);
            EXECUTE format('GRANT SELECT ON {table} TO %I', reader);
        END LOOP;
    END $$;'''


def case_import_sql(passages, vectors):
    columns = ', '.join(passages[0]) + ', embedding'
    data = ['\t'.join(copy_value(value) for value in (*row.values(), vector_literal(vector)))
            for row, vector in zip(passages, vectors, strict=True)]
    return '\n'.join((
        'BEGIN;',
        'CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;',
        'CREATE SCHEMA IF NOT EXISTS case_search;',
        f'''CREATE TABLE IF NOT EXISTS {TABLE} (
             passage_id text PRIMARY KEY, case_id bigint NOT NULL, title text NOT NULL,
             category text, subcategory text, content text NOT NULL, source_url text NOT NULL,
             source_title text NOT NULL, source_publisher text NOT NULL, evidence_stamp text NOT NULL,
             embedding public.vector(512) NOT NULL);''',
        f'CREATE INDEX IF NOT EXISTS case_passage_case_id_idx ON {TABLE} (case_id);',
        f'LOCK TABLE {TABLE} IN SHARE ROW EXCLUSIVE MODE;',
        f'CREATE TEMP TABLE incoming_case_passage (LIKE {TABLE}) ON COMMIT DROP;',
        f'COPY incoming_case_passage ({columns}) FROM STDIN;',
        *data, r'\.',
        f'DELETE FROM {TABLE} WHERE case_id IN (SELECT case_id FROM incoming_case_passage);',
        f'INSERT INTO {TABLE} ({columns}) SELECT {columns} FROM incoming_case_passage;',
        grant_local_vector_readers(TABLE),
        'COMMIT;', '',
    ))


def verify_queries(execute, model, np, probes=PROBES, *, case_ids=(), required=True):
    if not probes:
        return []
    query_vectors = unit_vectors(np, list(model.embed([QUERY_PREFIX + question for question in probes])))
    cohort_filter = ('WHERE case_id IN (' + ','.join(map(str, case_ids)) + ')') if case_ids else ''
    results = []
    for (question, expected), vector in zip(probes.items(), query_vectors, strict=True):
        literal = vector_literal(vector)
        sql = f'''SELECT case_id, min(embedding <=> '{literal}'::vector) AS distance
                  FROM {TABLE} {cohort_filter}
                  GROUP BY case_id HAVING min(embedding <=> '{literal}'::vector) <= 0.46
                  ORDER BY distance, case_id LIMIT 3;'''
        ids = [int(row.split('|')[0]) for row in execute(sql).splitlines()]
        passed = not ids if expected is None else expected in ids
        if required and not passed:
            raise ValueError(f'Expected case {expected!r} (None means no match), got {ids}')
        results.append({'question': question, 'expected_case_id': expected, 'matched_case_ids': ids,
                        'passed': passed})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scope', choices=('pilot', 'verified'), default='pilot',
                        help='Index the original 20-case pilot or all verified published cases with public sources.')
    parser.add_argument('--mysql', default='mysql', help='MySQL client executable. Set MYSQL_PWD in the environment.')
    parser.add_argument('--mysql-port', type=int, default=3306)
    parser.add_argument('--mysql-user', default='root')
    parser.add_argument('--container', default='opc-pgvector-dev')
    parser.add_argument('--model-cache', type=Path, default=PILOT / 'models')
    parser.add_argument('--output', type=Path, default=ROOT / 'outputs' / 'case-vector-pilot')
    args = parser.parse_args()
    rows = read_cases(args)
    passages = list(build_passages(rows))
    model_sha256 = model_fingerprint(args.model_cache)
    policy_index = PILOT / 'index-all-materials' / 'index.json'
    policy_model_sha256 = (json.loads(policy_index.read_text(encoding='utf-8'))['model_sha256']
                           if policy_index.is_file() else model_sha256)
    if not model_sha256 or model_sha256 != policy_model_sha256:
        raise ValueError('Use the same local BGE model as the policy embedding service')
    model, np = embedder(args.model_cache)
    vectors = unit_vectors(np, list(model.embed((f"{row['title']}\n{row['subcategory'] or ''}\n{row['content']}"
                                                 for row in passages), batch_size=16)))
    if vectors.shape != (len(passages), 512):
        raise ValueError('Unexpected dimensions or vector count')
    execute = partial(psql, args.container)
    execute(case_import_sql(passages, vectors))
    case_ids = tuple(row['case_id'] for row in rows)
    ids_sql = ','.join(map(str, case_ids))
    coverage = execute(f'SELECT count(DISTINCT case_id),count(*) FROM {TABLE} WHERE case_id IN ({ids_sql});')
    if coverage != f'{len(rows)}|{len(passages)}':
        raise ValueError(f'Imported case/fragment counts do not match the MySQL selection: {coverage}')
    expected_probes = VERIFIED_PROBES if args.scope == 'verified' else PROBES
    probes = {question: expected for question, expected in expected_probes.items()
              if expected is None or expected in case_ids}
    results = verify_queries(execute, model, np, probes, case_ids=case_ids)
    args.output.mkdir(parents=True, exist_ok=True)
    report = {'scope': args.scope, 'model': MODEL_NAME, 'model_sha256': model_sha256,
              'case_count': len(rows), 'passage_count': len(passages),
              'category_counts': dict(Counter(row['category'] or '未分类' for row in rows)),
              'queries': results}
    if args.scope == 'verified':
        broad_probes = {question: expected for question, expected in BROADER_PROBES.items() if expected in case_ids}
        report['broad_queries'] = verify_queries(execute, model, np, broad_probes, case_ids=case_ids, required=False)
    (args.output / 'index.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Indexed {len(rows)} verified cases ({len(passages)} passages). Passed {len(results)} semantic queries.')


if __name__ == '__main__':
    main()
