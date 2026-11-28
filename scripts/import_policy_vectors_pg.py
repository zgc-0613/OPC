"""Load the FindOPC policy index into the local pgvector test database."""

import argparse
import json
from pathlib import Path
import subprocess

from policy_vector_pilot import MODEL_NAME, PILOT, embedder, model_fingerprint, unit_vectors


TABLE = 'policy_search.policy_passage'
COLUMNS = (
    'passage_id', 'policy_id', 'title', 'content', 'source_url', 'material_type',
    'source_title', 'source_type', 'source_publisher', 'page_no', 'region_id',
    'publish_date', 'document_no', 'evidence_revision', 'embedding',
)
SCHEMA = f"""
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;
CREATE SCHEMA IF NOT EXISTS policy_search;
CREATE TABLE IF NOT EXISTS {TABLE} (
    passage_id text PRIMARY KEY,
    policy_id bigint NOT NULL,
    title text NOT NULL,
    content text NOT NULL,
    source_url text NOT NULL,
    material_type text NOT NULL CHECK (material_type IN (
        'policy_full_text', 'news_report', 'policy_summary', 'press_conference'
    )),
    source_title text,
    source_type text,
    source_publisher text,
    page_no integer CHECK (page_no > 0),
    region_id bigint,
    publish_date date,
    document_no text,
    evidence_revision integer,
    embedding public.vector(512) NOT NULL
);
CREATE INDEX IF NOT EXISTS policy_passage_policy_id_idx ON {TABLE} (policy_id);
"""


def psql(container, sql):
    return subprocess.run(
        ['docker', 'exec', '-i', container, 'psql', '-X', '-qAt',
         '-v', 'ON_ERROR_STOP=1', '-U', 'opc_vector_admin', '-d', 'opc_vector'],
        input=sql.encode('utf-8'), stdout=subprocess.PIPE, check=True,
    ).stdout.decode('utf-8').strip()


def vector_literal(vector):
    return '[' + ','.join(format(float(number), '.9g') for number in vector) + ']'


def copy_value(value):
    if value is None:
        return r'\N'
    return (str(value).replace('\\', r'\\').replace('\t', r'\t')
            .replace('\r', r'\r').replace('\n', r'\n'))


def import_passages(container, passages, vectors):
    lines = []
    for p, vector in zip(passages, vectors, strict=True):
        values = (
            p['id'], p['policy_id'], p['title'], p['text'], p['url'], p['material_type'],
            p.get('source_title'), p.get('source_type'), p.get('source_publisher'),
            p['page'], p['region_id'], p['publish_date'], p['document_no'],
            p['evidence_revision'], vector_literal(vector),
        )
        lines.append('\t'.join(copy_value(value) for value in values))

    columns = ', '.join(COLUMNS)
    updates = ', '.join(f'{column} = excluded.{column}' for column in COLUMNS[1:])
    sql = '\n'.join((
        'BEGIN;', SCHEMA,
        f'LOCK TABLE {TABLE} IN SHARE ROW EXCLUSIVE MODE;',
        f'CREATE TEMP TABLE incoming_policy_passage (LIKE {TABLE}) ON COMMIT DROP;',
        f'COPY incoming_policy_passage ({columns}) FROM STDIN;',
        *lines, r'\.',
        f'INSERT INTO {TABLE} ({columns}) SELECT {columns} FROM incoming_policy_passage',
        f'ON CONFLICT (passage_id) DO UPDATE SET {updates};',
        f"""DO $$
        BEGIN
            IF (SELECT count(*) FROM {TABLE}) <> (SELECT count(*) FROM incoming_policy_passage) THEN
                RAISE EXCEPTION 'Existing test index contains passages absent from this import';
            END IF;
        END $$;""",
        'COMMIT;',
    )) + '\n'
    psql(container, sql)


def verify_search(container, index, model, np, prefix):
    smoke = json.loads((index / 'retrieval-smoke.json').read_text(encoding='utf-8'))
    queries = [prefix + item['question'] for item in smoke]
    embeddings = unit_vectors(np, list(model.embed(queries)))
    results = []
    for item, query in zip(smoke, embeddings, strict=True):
        vector = vector_literal(query)
        sql = f"""
            SELECT json_build_object('passage_id', passage_id, 'policy_id', policy_id,
                   'title', title, 'material_type', material_type, 'url', source_url, 'page', page_no)
            FROM {TABLE}
            ORDER BY embedding <=> '{vector}'::public.vector, passage_id LIMIT 1;
        """
        hit = json.loads(psql(container, sql))
        baseline = item['hits'][0]
        for key in ('passage_id', 'url', 'page'):
            if hit[key] != baseline[key]:
                raise ValueError(f"PostgreSQL result differs from the local index for {item['question']}: {key}")
        results.append({'question': item['question'], 'top_result': hit})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--container', default='opc-pgvector-dev')
    parser.add_argument('--index', type=Path, default=PILOT / 'index-all-materials')
    args = parser.parse_args()
    index = args.index
    details = json.loads((index / 'index.json').read_text(encoding='utf-8'))
    if (details['dimensions'], details['model']) != (512, MODEL_NAME):
        raise ValueError('The index must use the 512-dimensional policy embedding model')
    if details['model_sha256'] != model_fingerprint(PILOT / 'models'):
        raise ValueError('The cached embedding model differs from the index model')
    model, np = embedder(PILOT / 'models')
    vectors = np.load(index / 'vectors.npy', allow_pickle=False)
    passages = [json.loads(line) for line in (index / 'passages.jsonl').read_text(encoding='utf-8').splitlines()]
    if vectors.shape != (details['passage_count'], 512) or not np.isfinite(vectors).all():
        raise ValueError('Unexpected dimensions or non-finite values in the vector file')
    import_passages(args.container, passages, vectors)
    counts = json.loads(psql(args.container, f"""
        SELECT json_object_agg(material_type, records) FROM (
            SELECT material_type, count(DISTINCT policy_id) AS records
            FROM {TABLE} GROUP BY material_type
        ) grouped;
    """))
    if counts != details['material_counts']:
        raise ValueError('PostgreSQL material totals differ from the local index')
    results = verify_search(args.container, index, model, np, details['query_prefix'])
    report = {'database': 'opc_vector', 'table': TABLE, 'dimensions': 512,
              'record_count': sum(counts.values()), 'material_counts': counts,
              'passage_count': len(passages), 'retrieval': results}
    (index / 'postgres-verification.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
