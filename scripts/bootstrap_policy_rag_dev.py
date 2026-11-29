"""Prepare the isolated Compose databases and run the public policy RAG demo."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
from tempfile import TemporaryDirectory

from import_policy_vectors_pg import TABLE, import_passages, psql, vector_literal
from policy_vector_pilot import ROOT, build, embedder, model_fingerprint, unit_vectors
from serve_policy_embeddings import serve


WORKSPACE = ROOT / 'outputs' / 'policy-rag-dev'
SAMPLE = ROOT / 'data' / 'policy-rag-dev-sample.json'
MODEL_REPO = 'Qdrant/bge-small-zh-v1.5'
MODEL_REVISION = '46fbe35fd4374a00fee7de77dfddaeb6dd6a2c59'
MODEL_SHA256 = '1294ea4b6331115a353d81f96b85e8c8d7fdcc284453d5b2fab5b016230aad38'
MODEL_FILES = ('config.json', 'model_optimized.onnx', 'special_tokens_map.json',
               'tokenizer_config.json', 'tokenizer.json')


def output(args, *, sql=None):
    return subprocess.run(args, input=sql.encode('utf-8') if sql is not None else None,
                          stdout=subprocess.PIPE, check=True, cwd=ROOT).stdout.decode('utf-8').strip()


def compose(args):
    command = ['docker', 'compose', '-f', str(ROOT / 'compose.dev.yml'), '--env-file', str(args.env_file)]
    if args.project:
        command += ['--project-name', args.project]
    return command


def prepare_model(cache):
    repo_cache = cache / 'models--Qdrant--bge-small-zh-v1.5'
    snapshot = repo_cache / 'snapshots' / MODEL_REVISION
    if not all((snapshot / name).is_file() for name in MODEL_FILES):
        from huggingface_hub import snapshot_download
        snapshot_download(repo_id=MODEL_REPO, revision=MODEL_REVISION, cache_dir=cache,
                          allow_patterns=MODEL_FILES, token=False)
    with (snapshot / 'model_optimized.onnx').open('rb') as model:
        if hashlib.file_digest(model, 'sha256').hexdigest() != MODEL_SHA256:
            raise ValueError('The cached BGE model does not match the expected revision')
    reference = repo_cache / 'refs' / 'main'
    reference.parent.mkdir(parents=True, exist_ok=True)
    if reference.exists() and reference.read_text(encoding='utf-8').strip() != MODEL_REVISION:
        raise ValueError('Use a dedicated model cache for the pinned development model')
    if not reference.exists():
        reference.write_text(MODEL_REVISION, encoding='utf-8')


def build_sample(workspace, cache, rows):
    index = workspace / 'index'
    workspace.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=workspace) as directory:
        temp = Path(directory)
        manifest = []
        for row in rows:
            text = row['summary'].encode('utf-8')
            filename = f"{row['id']}.txt"
            (temp / filename).write_bytes(text)
            manifest.append({
                'id': row['id'], 'title': row['title'], 'region_id': row['region_id'],
                'status': 'published', 'source_status': 'published', 'evidence_status': 'verified',
                'source_evidence_status': 'verified', 'evidence_revision': 1,
                'nature': 'formal_policy', 'extraction_status': 'needs_review',
                'source_type': 'government_site', 'source_publisher': row['publisher'],
                'retrieval_source_title': row['title'], 'retrieval_material_type': 'policy_summary',
                'retrieval_text_path': filename, 'retrieval_text_sha256': hashlib.sha256(text).hexdigest(),
                'extracted_url': row['url'], 'publish_date': row['date'], 'document_no': None,
            })
        manifest_bytes = json.dumps({'records': manifest}, ensure_ascii=False).encode('utf-8')
        expected_hash = hashlib.sha256(manifest_bytes).hexdigest()
        if index.exists():
            details = json.loads((index / 'index.json').read_text(encoding='utf-8'))
            if details['manifest_sha256'] != expected_hash or details['model_sha256'] != MODEL_SHA256:
                raise ValueError('The saved sample index is stale. Choose a new --workspace before rebuilding.')
            return index
        (temp / 'manifest.json').write_bytes(manifest_bytes)
        build(argparse.Namespace(corpus=temp, index=temp / 'index', model_cache=cache))
        (temp / 'index').rename(index)
    return index


def mysql_value(value):
    if isinstance(value, int):
        return str(value)
    return f"CONVERT(0x{value.encode('utf-8').hex()} USING utf8mb4)"


def seed_mysql(mysql, rows):
    sql = ['START TRANSACTION;']
    for row in rows:
        value = {key: mysql_value(item) for key, item in row.items()}
        sql.extend([
            f"INSERT INTO regions (id,name,level) VALUES ({value['region_id']},{value['region']},'province') "
            "ON DUPLICATE KEY UPDATE id=regions.id;",
            f"INSERT INTO sources (id,title,source_type,publisher,url,accessed_at,status,ai_evidence_status,evidence_revision) "
            f"VALUES ({value['id']},{value['title']},'government_site',{value['publisher']},{value['url']},"
            f"{value['date']},'published','verified',1) ON DUPLICATE KEY UPDATE id=sources.id;",
            "INSERT INTO policies (id,title,region_id,issuing_body,source_id,policy_level,policy_type,material_nature,"
            "summary,original_url,publish_date,accessed_at,status,ai_evidence_status,evidence_revision) "
            f"VALUES ({value['id']},{value['title']},{value['region_id']},{value['publisher']},{value['id']},"
            f"{value['level']},'comprehensive','formal_policy',{value['summary']},{value['url']},{value['date']},"
            f"{value['date']},'published','verified',1) ON DUPLICATE KEY UPDATE id=policies.id;",
        ])
    ids = ','.join(str(row['id']) for row in rows)
    sql += [f"""SELECT p.id, HEX(p.title), HEX(p.summary), p.region_id, HEX(r.name), p.source_id, HEX(s.url), p.status
               FROM policies p JOIN regions r ON r.id = p.region_id JOIN sources s ON s.id = p.source_id
               WHERE p.id IN ({ids}) ORDER BY p.id;""", 'COMMIT;']
    actual = output(mysql, sql='\n'.join(sql)).splitlines()
    expected = []
    for row in rows:
        title, summary, region, url = (row[key].encode('utf-8').hex().upper()
                                      for key in ('title', 'summary', 'region', 'url'))
        expected.append(f"{row['id']}\t{title}\t{summary}\t{row['region_id']}\t{region}\t{row['id']}\t{url}\tpublished")
    if actual != expected:
        raise ValueError('Development MySQL IDs do not match the sample policy records')


def import_and_verify(command, index, cache, rows):
    container = output(command + ['ps', '-q', 'pgvector'])
    if not container:
        raise ValueError('Start the development pgvector container first')
    details = json.loads((index / 'index.json').read_text(encoding='utf-8'))
    passages = [json.loads(line) for line in (index / 'passages.jsonl').read_text(encoding='utf-8').splitlines()]
    model, np = embedder(cache)
    vectors = np.load(index / 'vectors.npy', allow_pickle=False)
    if vectors.shape != (len(passages), 512) or not np.isfinite(vectors).all():
        raise ValueError('Unexpected sample vector dimensions')
    import_passages(container, passages, vectors)
    psql(container, r"""
\getenv reader_password OPC_POLICY_RAG_PASSWORD
SELECT 'CREATE ROLE opc_vector_reader LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'opc_vector_reader') \gexec
ALTER ROLE opc_vector_reader PASSWORD :'reader_password';
ALTER ROLE opc_vector_reader SET default_transaction_read_only TO on;
REVOKE CONNECT ON DATABASE opc_vector FROM PUBLIC;
GRANT CONNECT ON DATABASE opc_vector TO opc_vector_reader;
GRANT USAGE ON SCHEMA policy_search TO opc_vector_reader;
GRANT SELECT ON policy_search.policy_passage TO opc_vector_reader;
""")
    reader = command + ['exec', '-T', 'pgvector', 'sh', '-ec',
                        'PGPASSWORD="$OPC_POLICY_RAG_PASSWORD" exec psql -h 127.0.0.1 -XqAt -v ON_ERROR_STOP=1 -U opc_vector_reader -d opc_vector']
    result = output(reader, sql=f"SELECT count(*),count(DISTINCT policy_id) FROM {TABLE};\n")
    if result != f'{len(passages)}|{len(rows)}':
        raise ValueError('PostgreSQL sample coverage differs from MySQL')
    query_vectors = unit_vectors(np, list(model.embed([details['query_prefix'] + row['probe'] for row in rows])))
    for row, vector in zip(rows, query_vectors, strict=True):
        hit = output(reader, sql=f"SELECT policy_id FROM {TABLE} "
                     f"ORDER BY embedding <=> '{vector_literal(vector)}'::vector, passage_id LIMIT 1;\n")
        if hit != str(row['id']):
            raise ValueError(f"Sample retrieval returned {hit} instead of {row['id']}")
    print(f'Validated {len(passages)} pgvector passages and {len(rows)} semantic queries.')


def run_backend(env_file):
    env = dict(os.environ)
    for line in env_file.read_text(encoding='utf-8-sig').splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        key, value = line.split('=', 1)
        parsed = shlex.split(value, comments=True)
        env[key.strip()] = ' '.join(parsed)
    for key in ('SPRING_DATASOURCE_URL', 'OPC_POLICY_RAG_JDBC_URL', 'OPC_POLICY_RAG_EMBEDDING_URL'):
        if not env.get(key) or '://127.0.0.1:' not in env[key]:
            raise ValueError(f'{key} must point at a local development service')
    env.setdefault('SERVER_ADDRESS', '127.0.0.1')
    maven = shutil.which('mvn')
    if not maven:
        raise SystemExit('Install Maven and add mvn to PATH before running the backend')
    subprocess.run([maven, 'spring-boot:run'], cwd=ROOT / 'opc-backend', env=env, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--env-file', type=Path, default=ROOT / '.env')
    parser.add_argument('--project', help='Compose project name override for isolated test runs')
    parser.add_argument('--workspace', type=Path, default=WORKSPACE)
    parser.add_argument('--model-cache', type=Path)
    parser.add_argument('--port', type=int, default=55443)
    parser.add_argument('action', choices=('prepare', 'serve', 'backend'))
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    cache = (args.model_cache or workspace / 'models').resolve()
    if args.action == 'serve':
        serve(workspace / 'index', cache, args.port)
        return
    args.env_file = args.env_file.resolve(strict=True)
    if args.action == 'backend':
        run_backend(args.env_file)
        return
    command = compose(args)
    rows = sorted(json.loads(SAMPLE.read_text(encoding='utf-8')), key=lambda row: row['id'])
    prepare_model(cache)
    if model_fingerprint(cache) != MODEL_SHA256:
        raise ValueError('The model loaded by FastEmbed does not match the pinned development model')
    index = build_sample(workspace, cache, rows)
    mysql = command + ['exec', '-T', 'mysql', 'sh', '-ec',
                       'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -N -B --default-character-set=utf8mb4 -u root opc_platform']
    seed_mysql(mysql, rows)
    print(f'Validated {len(rows)} MySQL policy records and their sources.')
    import_and_verify(command, index, cache, rows)


if __name__ == '__main__':
    main()
