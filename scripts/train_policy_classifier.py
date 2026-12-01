"""Train and evaluate a local classifier for OPC policy material types."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from difflib import SequenceMatcher
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import re
import subprocess
import unicodedata
from urllib.parse import urlsplit

import joblib
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import balanced_accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import make_pipeline

from policy_vector_pilot import PILOT, ROOT, embedder, model_fingerprint, unit_vectors


LABELS = {'formal_policy': '正式政策', 'consultation_draft': '征求意见稿', 'other_material': '政策相关资料'}
METHODS = {'majority': '只猜最常见类别', 'tfidf_title': '标题 TF‑IDF + 逻辑回归',
           'tfidf': '标题与摘要 TF‑IDF + 逻辑回归', 'bge': '标题与摘要 BGE + 逻辑回归'}
OTHER_NATURES = ('authoritative_media', 'nonformal_policy_info', 'official_activity',
                 'official_platform_service', 'standard_reference')
SEED = 23
FOLDS = 5
REVIEW_THRESHOLD = 0.70
QUERY = f"""
    SELECT JSON_OBJECT('id', p.id, 'source_id', s.id, 'title', p.title, 'summary', p.summary,
                       'document_no', p.document_no, 'region_id', p.region_id, 'source_url', s.url,
                       'original_url', p.original_url, 'nature', p.material_nature)
    FROM policies p JOIN sources s ON p.source_id = s.id
    WHERE p.ai_evidence_status = 'verified' AND s.status = 'published' AND s.ai_evidence_status = 'verified'
      AND p.status IN ('published', 'consultation', 'expired')
      AND p.material_nature IN {('formal_policy', 'consultation_draft', *OTHER_NATURES)}
      AND TRIM(p.title) <> '' AND TRIM(p.summary) <> ''
    ORDER BY p.id;
"""


def load_policies(args):
    if args.dataset:
        return json.loads(args.dataset.read_text(encoding='utf-8'))
    if not os.environ.get('MYSQL_PWD'):
        raise SystemExit('Set MYSQL_PWD in the current terminal before reading local opc_platform')
    command = [args.mysql, '--protocol=TCP', '-h', '127.0.0.1', '-P', str(args.mysql_port), '-u', args.mysql_user,
               '-NBr', '--default-character-set=utf8mb4', 'opc_platform']
    result = subprocess.run(command, input=QUERY.encode('utf-8'), stdout=subprocess.PIPE, check=True)
    return [json.loads(line) for line in result.stdout.decode('utf-8').split('\n') if line.strip()]


def normalized(value):
    return re.sub(r'[^\w]', '', unicodedata.normalize('NFKC', value or '').lower())


def title_key(value):
    stripped = re.sub(r'关于印发|关于发布|公开征求意见|征求意见稿|试行|正式发布', '', value)
    return normalized(stripped).removesuffix('的通知').removesuffix('的公告')


def source_key(value):
    try:
        url = urlsplit(value or '')
    except ValueError:
        return None
    if url.scheme in ('http', 'https') and url.hostname:
        return url.hostname.lower(), url.path.rstrip('/'), url.query
    return None


def group_documents(rows):
    roots = list(range(len(rows)))

    def root(index):
        while roots[index] != index:
            index = roots[index]
        return index

    def merge(left, right):
        left_root, right_root = sorted((root(left), root(right)))
        roots[right_root] = left_root

    seen = {}
    titles = [title_key(row['title']) for row in rows]
    for index, row in enumerate(rows):
        doc = normalized(row['document_no'])
        summary = normalized(row['summary'])
        keys = [('source', row['source_id'])]
        keys += [('url', url) for field in ('source_url', 'original_url') if (url := source_key(row[field]))]
        if len(doc) >= 5:
            keys.append(('document', doc))
        if len(titles[index]) >= 10:
            keys.append(('title', titles[index]))
        if len(summary) >= 40:
            keys.append(('summary', summary))
        for key in keys:
            merge(index, seen.setdefault(key, index))

    for index, title in enumerate(titles):
        if len(title) < 15:
            continue
        for other in range(index):
            if rows[index]['region_id'] == rows[other]['region_id'] and len(titles[other]) >= 15:
                if SequenceMatcher(None, title, titles[other], autojunk=False).ratio() >= 0.9:
                    merge(index, other)
    return [rows[root(index)]['id'] for index in range(len(rows))]


def make_text(title, summary):
    return '\n'.join(part.strip() for part in (title, summary) if part and part.strip())


def classification_metrics(y, predicted):
    labels = list(LABELS)
    details = classification_report(y, predicted, labels=labels, output_dict=True, zero_division=0)
    return {'macro_f1': float(f1_score(y, predicted, labels=labels, average='macro', zero_division=0)),
            'balanced_accuracy': float(balanced_accuracy_score(y, predicted)),
            'by_label': {label: details[label] for label in labels},
            'confusion_matrix': confusion_matrix(y, predicted, labels=labels).tolist()}


def extract_embeddings(texts, cache):
    model, np_module = embedder(cache)
    return unit_vectors(np_module, list(model.embed(texts, batch_size=16)))


def write_report(path, report):
    best = report['prototype']
    metrics = report['metrics'][best]
    lines = [
        '# OPC 政策材料分类实验', '',
        f"本次使用 {report['records']} 条已核验政策资料，归入 {report['document_groups']} 个文档组。"
        '每条政策作为一个样本，使用标题和摘要作为输入。征求意见稿保留独立类别，已过期正式文件按材料性质归入正式政策，有效期另行判断。',
        '', '## 样本与评估方法', '',
        '样本分布为' + '、'.join(f"{LABELS[key]} {report['label_counts'][key]} 条" for key in LABELS) + '。',
        '使用五折分组交叉验证。相同来源、链接、文号、规范化标题或摘要，以及同地区标题高度相似的资料归入同一组。',
        '发布和核验状态用于筛选样本。文号、来源和地区用于分组。模型输入只使用标题和摘要。',
        '', '## 模型比较', '',
        '| 方法 | 宏平均 F1 | 平衡准确率 | 各折 F1 范围 |', '| --- | ---: | ---: | ---: |',
    ]
    for method, entry in report['metrics'].items():
        scores = entry['fold_macro_f1']
        lines.append(f"| {METHODS[method]} | {entry['macro_f1']:.3f} | {entry['balanced_accuracy']:.3f} | "
                     f'{min(scores):.3f}–{max(scores):.3f} |')
    lines += ['', f'已生成的原型采用 **{METHODS[best]}**。下表按真实材料类型列出预测结果。', '',
              '| 真实类别 | 预测为正式政策 | 预测为征求意见稿 | 预测为政策相关资料 |',
              '| --- | ---: | ---: | ---: |']
    for label, values in zip(LABELS, metrics['confusion_matrix'], strict=True):
        lines.append(f"| {LABELS[label]} | {' | '.join(map(str, values))} |")
    lines += ['', '## 使用边界', '',
              '结果来自现有库内分组交叉验证。已入库摘要可能提供后期整理过的线索，原型应在新收集的政策上继续验证。',
              '预测输出用于录入时的人工核验。各类别分数是模型分数，后续可用独立样本评估置信度。',
              '', '每条样本的原标签、折次、来源和预测详见 [evaluation.json](evaluation.json)。', '']
    path.write_text('\n'.join(lines), encoding='utf-8')


def train(args):
    rows = load_policies(args)
    natures = {'formal_policy', 'consultation_draft', *OTHER_NATURES}
    if any(row['nature'] not in natures for row in rows):
        raise ValueError('The training data contains a material nature outside the reviewed classes')
    groups = np.asarray(group_documents(rows))
    y = np.asarray([row['nature'] if row['nature'] in ('formal_policy', 'consultation_draft')
                    else 'other_material' for row in rows])
    labels = set(LABELS)
    if set(y) != labels or any(len(set(groups[y == label])) < FOLDS for label in labels):
        raise SystemExit('Need enough document groups in each reviewed class for grouped evaluation')
    texts = np.asarray([make_text(row['title'], row['summary']) for row in rows])
    titles = np.asarray([row['title'] for row in rows])
    model_hash = model_fingerprint(args.model_cache)
    if not model_hash:
        raise SystemExit('BGE model cache was not found')
    embeddings = extract_embeddings(texts, args.model_cache)

    splits = list(StratifiedGroupKFold(n_splits=FOLDS, shuffle=True, random_state=SEED).split(texts, y, groups))
    for train_indices, test_indices in splits:
        if labels != set(y[train_indices]) or labels != set(y[test_indices]):
            raise ValueError('A fold is missing material types. Review the class and duplicate-group coverage.')
        if set(groups[train_indices]) & set(groups[test_indices]):
            raise ValueError('Document grouping overlaps between training and test records')

    def model_for(method):
        classifier = LogisticRegression(class_weight='balanced', max_iter=1000, random_state=SEED)
        if method == 'majority':
            return DummyClassifier(strategy='most_frequent')
        if method == 'bge':
            return classifier
        return make_pipeline(TfidfVectorizer(analyzer='char', ngram_range=(2, 4), min_df=2, sublinear_tf=True), classifier)

    inputs = {'majority': np.zeros((len(rows), 1)), 'tfidf_title': titles, 'tfidf': texts, 'bge': embeddings}
    metrics, predictions = {}, {}
    for method, data in inputs.items():
        out = np.empty(len(rows), dtype=object)
        fold_scores = []
        for fit, test in splits:
            model = model_for(method).fit(data[fit], y[fit])
            out[test] = model.predict(data[test])
            fold_scores.append(float(f1_score(y[test], out[test], labels=list(LABELS), average='macro', zero_division=0)))
        metrics[method] = classification_metrics(y, out)
        metrics[method]['fold_macro_f1'] = fold_scores
        predictions[method] = out.tolist()

    # Compare the two full-text representations for the prototype, using the same folds.
    winner = max(('tfidf', 'bge'), key=lambda name: metrics[name]['macro_f1'])
    model = model_for(winner).fit(inputs[winner], y)
    out_dir = args.output.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({'method': winner, 'model': model, 'bge_sha256': model_hash}, out_dir / 'policy-classifier.joblib')
    dataset = json.dumps(rows, ensure_ascii=False, indent=2).encode('utf-8')
    (out_dir / 'dataset.json').write_bytes(dataset)
    fold_by_index = {int(index): number for number, (_, test) in enumerate(splits, 1) for index in test}
    report = {'generated_at': datetime.now(timezone.utc).isoformat(), 'records': len(rows),
              'document_groups': len(set(groups)), 'labels': LABELS, 'label_counts': dict(Counter(y)),
              'folds': FOLDS, 'seed': SEED, 'dataset_sha256': hashlib.sha256(dataset).hexdigest(),
              'sklearn': version('scikit-learn'), 'bge_sha256': model_hash, 'metrics': metrics, 'prototype': winner,
              'out_of_fold': [{'id': row['id'], 'title': row['title'], 'source_url': row['source_url'],
                               'label': str(y[i]), 'group': int(groups[i]), 'fold': fold_by_index[i],
                               'predictions': {method: values[i] for method, values in predictions.items()}}
                              for i, row in enumerate(rows)]}
    (out_dir / 'evaluation.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    write_report(out_dir / 'report.md', report)
    print(json.dumps({'records': len(rows), 'groups': len(set(groups)), 'label_counts': report['label_counts'],
                      'macro_f1': {name: round(item['macro_f1'], 4) for name, item in metrics.items()},
                      'prototype': winner}, ensure_ascii=False))


def predict(args):
    text = make_text(args.title, args.summary)
    if not text:
        raise SystemExit('Provide a nonempty policy title or summary')
    artifact = joblib.load(args.model)
    model = artifact['model']
    if artifact['method'] == 'bge':
        if model_fingerprint(args.model_cache) != artifact['bge_sha256']:
            raise SystemExit('Use the same BGE model checkpoint as training')
        data = extract_embeddings([text], args.model_cache)
    else:
        data = [text]
    scores = model.predict_proba(data)[0]
    ranked = sorted(zip(model.classes_, scores, strict=True), key=lambda item: item[1], reverse=True)
    print(json.dumps({'suggestion': LABELS[ranked[0][0]], 'low_confidence': bool(ranked[0][1] < REVIEW_THRESHOLD),
                      'scores': {LABELS[label]: round(float(score), 4) for label, score in ranked}}, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model-cache', type=Path, default=PILOT / 'models')
    subcommands = parser.add_subparsers(dest='command', required=True)
    local = subcommands.add_parser('train')
    local.add_argument('--mysql', default='mysql')
    local.add_argument('--mysql-port', type=int, default=3306)
    local.add_argument('--mysql-user', default='root')
    local.add_argument('--dataset', type=Path, help='Reproduce a run from its exported dataset.json instead of MySQL.')
    local.add_argument('--output', type=Path, default=ROOT / 'outputs' / 'policy-ml')
    example = subcommands.add_parser('predict')
    example.add_argument('--title', required=True)
    example.add_argument('--summary', default='')
    example.add_argument('--model', type=Path, default=ROOT / 'outputs' / 'policy-ml' / 'policy-classifier.joblib')
    args = parser.parse_args()
    (train if args.command == 'train' else predict)(args)


if __name__ == '__main__':
    main()
