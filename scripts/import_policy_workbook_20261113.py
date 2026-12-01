"""Prepare and apply the 2026-11 OPC policy workbook to the existing opc_platform DB.

The workbook's policy IDs are source identifiers, not database primary keys.
Default mode only writes a reviewable SQL file. ``--apply`` backs up production,
uploads the SQL over SCP, and imports it into the existing opc_platform database.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import openpyxl

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.build_policy_import_20261019 import (
    LEVELS,
    MATERIALS,
    SCOPES,
    TOPIC_FIELDS,
    clean,
    make_key_points,
    quote,
    sql_date,
)


DEFAULT_WORKBOOK = ROOT / "data" / "OPC地方政策_20261020-20261110_结构化整理.xlsx"
OUTPUT = ROOT / "outputs" / "archive/policy-import/V6-20261113"
BATCH = "policy-import-20261113"
REVIEWER = "manual-workbook-20261113"
ACCESS_DATE = "2026-11-13"
EXPECTED_IDS = list(range(163, 178))
SHEET = "政策数据"
TOPIC_FIELDS_ALL = [*TOPIC_FIELDS, ("具体政策·其他", "其他")]


def load_records(path: Path) -> list[dict]:
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheet = workbook[SHEET]
    headers = [clean(v) for v in next(sheet.iter_rows(min_row=4, max_row=4, max_col=28, values_only=True))]
    required = {"政策id", "政策标题", "发布日期", "政策原文网页链接", "辅证链接", "政策状态", "政策等级", "省", "发文单位", "summary摘要（100字左右）", "涉及主题", "是否综合类（专项/综合）", "政策性质"}
    missing = required - set(headers)
    if missing:
        raise RuntimeError(f"Missing workbook headers: {sorted(missing)}")
    records = []
    for excel_row, values in enumerate(sheet.iter_rows(min_row=5, max_col=28, values_only=True), 5):
        row = dict(zip(headers, values))
        if not clean(row.get("政策id")):
            continue
        nature_label = clean(row["政策性质"])
        scope_label = clean(row["是否综合类（专项/综合）"])
        level_label = clean(row["政策等级"])
        if nature_label not in MATERIALS or scope_label not in SCOPES or level_label not in LEVELS:
            raise RuntimeError(f"Unsupported classification in Excel row {excel_row}")
        topics = [part.strip() for part in re.split(r"[、，,；;\s]+", clean(row["涉及主题"])) if part.strip()]
        measures = {label: clean(row[field]) for field, label in TOPIC_FIELDS_ALL if clean(row.get(field)) not in ("", "无", "无。", "—", "-")}
        if not set(topics).issubset(set(measures)) or not set(topics).issubset({label for _, label in TOPIC_FIELDS}):
            raise RuntimeError(f"Topic/measure mismatch in Excel row {excel_row}: {topics} / {list(measures)}")
        status_text = clean(row["政策状态"])
        if status_text not in {"现行有效", "征求意见稿", "失效", "已失效", "废止"}:
            raise RuntimeError(f"Unsupported policy status in Excel row {excel_row}: {status_text}")
        item = {
            "workbookId": int(row["政策id"]), "excelRow": excel_row,
            "title": clean(row["政策标题"]), "url": clean(row["政策原文网页链接"]),
            "evidenceUrl": clean(row.get("辅证链接")) or None,
            "statusText": status_text,
            "status": "expired" if status_text in {"失效", "已失效", "废止"} else MATERIALS[nature_label][1],
            "level": LEVELS[level_label], "province": clean(row["省"]),
            "city": clean(row.get("市")) or None, "district": clean(row.get("区")) or None,
            "documentNo": clean(row.get("文号")) or None,
            "issuer": clean(row["发文单位"]),
            "publishDate": sql_date(row.get("发布日期")),
            "effectiveDate": sql_date(row.get("开始实施时间")),
            "validPeriod": clean(row.get("政策有效时长")) or None,
            "repealDate": None if sql_date(row.get("废止日期")) == "NULL" else sql_date(row.get("废止日期")),
            "repealNote": clean(row.get("废止日期")) if sql_date(row.get("废止日期")) == "NULL" else "",
            "natureLabel": nature_label, "nature": MATERIALS[nature_label][0],
            "scopeLabel": scope_label, "policyType": SCOPES[scope_label],
            "summary": clean(row["summary摘要（100字左右）"]),
            "topics": topics, "measures": {k: v for k, v in measures.items() if k != "其他"},
            "other": measures.get("其他", ""),
        }
        absent = [key for key in ("title", "url", "province", "issuer", "summary") if not item[key]]
        if absent:
            raise RuntimeError(f"Missing required values in Excel row {excel_row}: {absent}")
        for key, limit in (("title", 255), ("url", 1000), ("issuer", 500), ("documentNo", 100)):
            if item[key] and len(item[key]) > limit:
                raise RuntimeError(f"{key} too long in Excel row {excel_row}")
        records.append(item)
    if [item["workbookId"] for item in records] != EXPECTED_IDS:
        raise RuntimeError("Unexpected workbook policy IDs")
    if len({(item["title"], item["province"]) for item in records}) != len(records):
        raise RuntimeError("Duplicate policy title and province within workbook")
    return records


def build_sql(records: list[dict], workbook_name: str) -> str:
    lines = ["SET NAMES utf8mb4;", "START TRANSACTION;", f"-- {BATCH}; workbook IDs 163-177. Do not use workbook IDs as database IDs."]
    for item in records:
        notes = f"import_batch={BATCH}; workbook_id={item['workbookId']}; workbook={workbook_name}; manually curated workbook"
        support = "\n\n".join(f"【{topic}】\n{text}" for topic, text in item["measures"].items())
        if item["other"]:
            support += ("\n\n" if support else "") + f"【其他说明】\n{item['other']}"
        # One source page can document multiple distinct policies. Source and
        # policy identities therefore both include the policy title.
        key_points = make_key_points(item)
        if item["repealNote"]:
            key_points += "\n废止日期说明：" + item["repealNote"]
        host = urlsplit(item["url"]).hostname or ""
        source_type = "government_site" if host == "gov.cn" or host.endswith(".gov.cn") else "news"
        lines.extend([
            "", f"-- Workbook ID {item['workbookId']}, Excel row {item['excelRow']}",
            "INSERT INTO sources (title,source_type,publisher,url,local_file,accessed_at,notes,status,ai_evidence_status,evidence_revision)",
            f"SELECT {quote(item['title'])},{quote(source_type)},{quote(item['issuer'])},{quote(item['url'])},NULL,{quote(ACCESS_DATE)},{quote(notes)},'published','verified',1",
            f"WHERE NOT EXISTS (SELECT 1 FROM sources WHERE title={quote(item['title'])} AND url={quote(item['url'])});",
            f"SET @source_id := (SELECT id FROM sources WHERE title={quote(item['title'])} AND url={quote(item['url'])} ORDER BY id LIMIT 1);",
            f"SET @region_id := (SELECT id FROM regions WHERE name={quote(item['province'])} AND level='province' ORDER BY id LIMIT 1);",
            "INSERT INTO policies (title,region_id,issuing_body,document_no,publish_date,effective_date,valid_period,source_id,policy_level,policy_type,material_nature,applicability_mode,summary,key_points,support_measures,tags,original_url,evidence_url,local_file,accessed_at,status,reviewer,ai_evidence_status,evidence_revision)",
            f"SELECT {quote(item['title'])},@region_id,{quote(item['issuer'])},{quote(item['documentNo'])},{item['publishDate']},{item['effectiveDate']},{quote(item['validPeriod'])},@source_id,{quote(item['level'])},{quote(item['policyType'])},{quote(item['nature'])},'unclassified',{quote(item['summary'])},{quote(key_points)},{quote(support)},{quote('，'.join(item['topics']))},{quote(item['url'])},{quote(item['evidenceUrl'])},NULL,{quote(ACCESS_DATE)},{quote(item['status'])},{quote(REVIEWER)},'verified',1",
            f"WHERE @source_id IS NOT NULL AND @region_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM policies WHERE title={quote(item['title'])} AND region_id=@region_id);",
            f"SET @policy_id := (SELECT id FROM policies WHERE title={quote(item['title'])} AND region_id=@region_id ORDER BY id LIMIT 1);",
        ])
        for order, (_, topic) in enumerate(TOPIC_FIELDS, 1):
            if topic in item["topics"]:
                lines.extend([
                    f"INSERT INTO tags (name,tag_type,is_industry,sort_order) VALUES ({quote(topic)},'policy',0,{order}) ON DUPLICATE KEY UPDATE id=LAST_INSERT_ID(id);",
                    "SET @tag_id := LAST_INSERT_ID();",
                    "INSERT IGNORE INTO policy_tags (policy_id,tag_id) SELECT @policy_id,@tag_id WHERE @policy_id IS NOT NULL;",
                ])
    lines += ["", "COMMIT;", ""]
    return "\n".join(lines)


def remote_summary(deploy, client) -> dict:
    output = deploy["database_command"](client, f"""
SELECT DATABASE();
SELECT COUNT(*), MAX(id) FROM policies;
SELECT COUNT(*) FROM policies WHERE reviewer={quote(REVIEWER)};
SELECT COUNT(*) FROM sources WHERE notes LIKE {quote('%import_batch=' + BATCH + '%')};
SELECT COUNT(*) FROM policies p WHERE p.reviewer={quote(REVIEWER)} AND NOT EXISTS (SELECT 1 FROM policy_tags pt WHERE pt.policy_id=p.id);
""")[1].splitlines()
    return {"database": output[1], "policyCount": int(output[3].split("\t")[0]), "maxPolicyId": int(output[3].split("\t")[1]), "batchPolicies": int(output[5]), "batchSources": int(output[7]), "taglessBatch": int(output[9])}


def apply(sql_path: Path, records: list[dict]) -> None:
    sys.path.insert(0, str(ROOT))
    deploy = runpy.run_path(str(ROOT / "scripts" / "deploy_opc.py"))
    transfer = runpy.run_path(str(ROOT / "scripts" / "deploy_current_scp.py"))
    deploy["load_local_deploy_secrets"](os.environ, deploy["LOCAL_DEPLOY_SECRET_FILE"])
    client = deploy["connect"]()
    try:
        before = remote_summary(deploy, client)
        if before["database"] != "opc_platform":
            raise RuntimeError(f"Wrong production database: {before['database']}")
        if before["batchPolicies"] not in (0, len(records)) or before["batchSources"] not in (0, len(records)):
            raise RuntimeError(f"Partial prior batch needs review: {before}")
        # Compare source titles and URLs with production before any mutation.
        result = deploy["database_command"](client, "SELECT title,original_url FROM policies;")[1].splitlines()[1:]
        existing = [line.split("\t", 1) for line in result if "\t" in line]
        duplicate_titles = [r["workbookId"] for r in records if any(p[0] == r["title"] for p in existing)]
        if duplicate_titles and before["batchPolicies"] == 0:
            raise RuntimeError(f"Existing policy title requires manual merge: {duplicate_titles}")
        province_names = set(deploy["database_command"](client, "SELECT name FROM regions WHERE level='province';")[1].splitlines()[1:])
        missing_regions = {r["province"] for r in records} - province_names
        if missing_regions:
            raise RuntimeError(f"Missing province mappings: {missing_regions}")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        directory = f"/opt/opc/backups/{BATCH}-{stamp}"
        backup_command = ("set -euo pipefail\n" + deploy["DB_ENV"] + f"\nmkdir -p '{directory}'\n" +
            f"MYSQL_PWD=\"$DB_PASS\" mysqldump --single-transaction --quick --no-tablespaces -u \"$DB_USER\" opc_platform | gzip -c > '{directory}/opc_platform.sql.gz.tmp'\n" +
            f"gzip -t '{directory}/opc_platform.sql.gz.tmp'\n" +
            f"mv '{directory}/opc_platform.sql.gz.tmp' '{directory}/opc_platform.sql.gz'\n" +
            f"test -s '{directory}/opc_platform.sql.gz'")
        deploy["run"](client, backup_command, timeout=240)
        transfer["scp_file"](client, sql_path, directory)
        actual_hash = deploy["run"](client, f"sha256sum '{directory}/{sql_path.name}' | cut -d' ' -f1")[1]
        if actual_hash != hashlib.sha256(sql_path.read_bytes()).hexdigest():
            raise RuntimeError("SCP upload checksum mismatch")
        command = "set -euo pipefail\n" + deploy["DB_ENV"] + f"\nMYSQL_PWD=\"$DB_PASS\" mysql -u \"$DB_USER\" opc_platform < '{directory}/{sql_path.name}'"
        deploy["run"](client, command, timeout=240)
        after = remote_summary(deploy, client)
        if after["database"] != "opc_platform" or after["batchPolicies"] != len(records) or after["batchSources"] != len(records) or after["taglessBatch"]:
            raise RuntimeError(f"Import verification failed: {after}; backup={directory}")
        expected_total = before["policyCount"] + (0 if before["batchPolicies"] else len(records))
        if after["policyCount"] != expected_total:
            raise RuntimeError(f"Unexpected policy count: {before} -> {after}; backup={directory}")
        print(json.dumps({"backup": directory, "before": before, "after": after, "scopedRelease": "policy data only"}, ensure_ascii=True))
    finally:
        client.close()


def apply_local(sql_path: Path, records: list[dict]) -> None:
    config = (ROOT / "opc-backend" / "src" / "main" / "resources" / "application.yaml").read_text(encoding="utf-8")
    match = re.search(r"(?m)^    password:\s*(\S.*)$", config)
    if not match:
        raise RuntimeError("Local datasource password is missing from application.yaml")
    environment = os.environ.copy()
    environment["MYSQL_PWD"] = match.group(1).strip().strip('"')

    def mysql(sql: bytes) -> list[str]:
        process = subprocess.run(["mysql.exe", "-u", "root", "--default-character-set=utf8mb4", "--batch", "--skip-column-names", "opc_platform"], input=sql, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=environment)
        if process.returncode:
            raise RuntimeError(process.stderr.decode("utf-8", errors="replace"))
        return process.stdout.decode("utf-8").splitlines()

    def summary() -> dict:
        rows = mysql(f"SELECT DATABASE(); SELECT COUNT(*),MAX(id) FROM policies; SELECT COUNT(*) FROM policies WHERE reviewer={quote(REVIEWER)}; SELECT COUNT(*) FROM sources WHERE notes LIKE {quote('%import_batch=' + BATCH + '%')}; SELECT COUNT(*) FROM policies p WHERE p.reviewer={quote(REVIEWER)} AND NOT EXISTS (SELECT 1 FROM policy_tags pt WHERE pt.policy_id=p.id);".encode("utf-8"))
        count, last_id = rows[1].split("\t")
        return {"database": rows[0], "policyCount": int(count), "maxPolicyId": int(last_id), "batchPolicies": int(rows[2]), "batchSources": int(rows[3]), "taglessBatch": int(rows[4])}

    before = summary()
    if before["database"] != "opc_platform" or before["batchPolicies"] not in (0, len(records)) or before["batchSources"] not in (0, len(records)):
        raise RuntimeError(f"Unexpected local database state: {before}")
    if before["batchPolicies"] == 0:
        existing_titles = set(mysql(b"SELECT title FROM policies;"))
        duplicate_titles = [r["workbookId"] for r in records if r["title"] in existing_titles]
        if duplicate_titles:
            raise RuntimeError(f"Local policy title requires manual merge: {duplicate_titles}")
    provinces = set(mysql(b"SELECT name FROM regions WHERE level='province';"))
    if {r["province"] for r in records} - provinces:
        raise RuntimeError("Missing local province mappings")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = OUTPUT / f"local-opc_platform-before-{stamp}.sql"
    process = subprocess.run(["mysqldump.exe", "-u", "root", "--single-transaction", "--quick", "--no-tablespaces", f"--result-file={backup}", "opc_platform"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=environment)
    if process.returncode or not backup.is_file() or not backup.stat().st_size:
        raise RuntimeError("Local database backup failed: " + process.stderr.decode("utf-8", errors="replace"))
    mysql(sql_path.read_bytes())
    after = summary()
    expected = before["policyCount"] + (0 if before["batchPolicies"] else len(records))
    if after["database"] != "opc_platform" or after["policyCount"] != expected or after["batchPolicies"] != len(records) or after["batchSources"] != len(records) or after["taglessBatch"]:
        raise RuntimeError(f"Local import verification failed: {after}; backup={backup}")
    print(json.dumps({"localBackup": str(backup), "before": before, "after": after}, ensure_ascii=True))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=DEFAULT_WORKBOOK)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--apply-local", action="store_true")
    args = parser.parse_args()
    records = load_records(args.source)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    sql_path = OUTPUT / "update.sql"
    sql_path.write_text(build_sql(records, args.source.name), encoding="utf-8")
    print(json.dumps({"records": len(records), "ids": EXPECTED_IDS, "materialNatures": dict(Counter(r["nature"] for r in records)), "status": dict(Counter(r["status"] for r in records)), "topicRelations": sum(len(r["topics"]) for r in records), "sql": str(sql_path)}, ensure_ascii=True))
    if args.apply:
        apply(sql_path, records)
    if args.apply_local:
        apply_local(sql_path, records)


if __name__ == "__main__":
    main()
