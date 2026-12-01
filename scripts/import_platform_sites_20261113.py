"""Add six reviewed OPC website entries to the existing opc_platform database.

Default: generate a reviewable SQL file. --apply: back up the local and remote
platform_sites tables, SCP the SQL to the server, then apply to both databases.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import runpy
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data" / "platform-sites-20261113.json"
SQL_FILE = ROOT / "deploy" / "sql" / "20261113_platform_sites_additions.sql"
BATCH = "opc-nav-20261113"
FIELDS = ("source_key", "name", "url", "category", "owner", "services", "summary", "domain", "favicon_url", "sort_order")


def quote(value: object) -> str:
    if value is None:
        return "NULL"
    return "'" + str(value).replace("\\", "\\\\").replace("'", "''") + "'"


def load_sites() -> list[dict]:
    sites = json.loads(SOURCE.read_text(encoding="utf-8"))
    if len(sites) != 6:
        raise RuntimeError("Expected six platform sites")
    for site in sites:
        if set(site) != set(FIELDS) or not all(site[field] for field in FIELDS if field != "owner"):
            raise RuntimeError("Missing or unexpected platform field")
        url, icon = urlparse(site["url"]), urlparse(site["favicon_url"])
        if url.scheme != "https" or icon.scheme != "https" or not url.hostname or not icon.hostname:
            raise RuntimeError(f"Non-HTTPS site or icon: {site['source_key']}")
        if not re.fullmatch(r"opc-nav-20261113-[a-z]+", site["source_key"]):
            raise RuntimeError("Unexpected source key")
        if len(site["name"]) > 255 or len(site["category"]) > 120 or len(site["services"]) > 500:
            raise RuntimeError("Platform field is too long")
    if len({site["source_key"] for site in sites}) != 6 or len({site["url"] for site in sites}) != 6:
        raise RuntimeError("Duplicate platform source key or URL")
    if sorted(site["sort_order"] for site in sites) != list(range(38, 44)):
        raise RuntimeError("Unexpected platform sort order")
    return sites


def build_sql(sites: list[dict]) -> str:
    columns = ",".join(FIELDS) + ",placeholder_logo_path,status,verification_status,source_batch"
    lines = ["SET NAMES utf8mb4;", "START TRANSACTION;", "-- Six website entries reviewed 2026-11-13. Existing rows remain unchanged.", f"INSERT INTO platform_sites ({columns}) VALUES"]
    values = []
    for site in sites:
        cells = [str(site["sort_order"]) if field == "sort_order" else quote(site[field]) for field in FIELDS]
        values.append("  (" + ",".join([*cells, "NULL", "'published'", "'pending'", quote(BATCH)]) + ")")
    lines.append(",\n".join(values) + " ON DUPLICATE KEY UPDATE source_key=source_key;")
    lines.append("COMMIT;")
    return "\n".join(lines) + "\n"


def local_connection():
    config = (ROOT / "opc-backend" / "src" / "main" / "resources" / "application.yaml").read_text(encoding="utf-8")
    match = re.search(r"(?m)^    password:\s*(\S.*)$", config)
    if not match:
        raise RuntimeError("Local datasource password is unavailable")
    environment = os.environ.copy()
    environment["MYSQL_PWD"] = match.group(1).strip().strip('"')

    def mysql(sql: str):
        result = subprocess.run(["mysql.exe", "-u", "root", "--default-character-set=utf8mb4", "--batch", "--skip-column-names", "opc_platform"], input=sql.encode("utf-8"), stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=environment)
        if result.returncode:
            raise RuntimeError("Local MySQL failed: " + result.stderr.decode("utf-8", errors="replace"))
        return result.stdout.decode("utf-8").splitlines()

    return environment, mysql


def remote_connection():
    sys.path.insert(0, str(ROOT))
    deploy = runpy.run_path(str(ROOT / "scripts" / "deploy_opc.py"))
    transfer = runpy.run_path(str(ROOT / "scripts" / "deploy_current_scp.py"))
    deploy["load_local_deploy_secrets"](os.environ, deploy["LOCAL_DEPLOY_SECRET_FILE"])
    client = deploy["connect"]()

    def mysql(sql: str):
        return deploy["database_command"](client, sql)[1].splitlines()[1:]

    return deploy, transfer, client, mysql


def precheck(mysql, sites: list[dict]) -> dict:
    database = mysql("SELECT DATABASE();")
    if database != ["opc_platform"]:
        raise RuntimeError(f"Unexpected database identity: {database}")
    count = int(mysql("SELECT COUNT(*) FROM platform_sites;")[0])
    existing = [row.split("\t", 1) for row in mysql("SELECT source_key,url FROM platform_sites;")]
    collisions = [site["source_key"] for site in sites if any(key == site["source_key"] or url.rstrip("/") == site["url"].rstrip("/") for key, url in existing)]
    if collisions and len(collisions) != len(sites):
        raise RuntimeError(f"Partial platform-site import needs review: {collisions}")
    return {"database": database[0], "count": count, "existingCandidates": len(collisions)}


def verify(mysql, before: dict, sites: list[dict]) -> dict:
    after = precheck(mysql, sites)
    expected = before["count"] + (0 if before["existingCandidates"] else len(sites))
    if after["count"] != expected or after["existingCandidates"] != len(sites):
        raise RuntimeError(f"Platform-site import count mismatch: {before} -> {after}")
    rows = mysql(f"SELECT source_key,favicon_url,status FROM platform_sites WHERE source_batch={quote(BATCH)};")
    if len(rows) != len(sites) or any(len(row.split("\t")) != 3 or not row.split("\t")[1].startswith("https://") or row.split("\t")[2] != "published" for row in rows):
        raise RuntimeError("Imported platform-site fields are incomplete")
    return after


def backup_local(environment) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    backup = ROOT / "outputs" / f"platform_sites_before_{stamp}.sql"
    backup.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(["mysqldump.exe", "-u", "root", "--single-transaction", "--quick", "--no-tablespaces", f"--result-file={backup}", "opc_platform", "platform_sites"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=environment)
    if result.returncode or not backup.is_file() or not backup.stat().st_size:
        raise RuntimeError("Local platform_sites backup failed: " + result.stderr.decode("utf-8", errors="replace"))
    return backup


def backup_remote(deploy, client) -> str:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    directory = f"/opt/opc/backups/{BATCH}-{stamp}"
    command = ("set -euo pipefail\n" + deploy["DB_ENV"] + f"\nmkdir -p '{directory}'\n" +
               f"MYSQL_PWD=\"$DB_PASS\" mysqldump --single-transaction --quick --no-tablespaces -u \"$DB_USER\" opc_platform platform_sites | gzip -c > '{directory}/platform_sites.sql.gz.tmp'\n" +
               f"gzip -t '{directory}/platform_sites.sql.gz.tmp'\n" +
               f"mv '{directory}/platform_sites.sql.gz.tmp' '{directory}/platform_sites.sql.gz'\n" +
               f"test -s '{directory}/platform_sites.sql.gz'")
    deploy["run"](client, command, timeout=180)
    return directory


def apply(sites: list[dict]) -> None:
    local_env, local_mysql = local_connection()
    deploy, transfer, client, remote_mysql = remote_connection()
    try:
        local_before = precheck(local_mysql, sites)
        remote_before = precheck(remote_mysql, sites)
        if local_before["existingCandidates"] != remote_before["existingCandidates"]:
            raise RuntimeError("Local and remote candidate counts differ")
        local_backup = backup_local(local_env)
        remote_backup = backup_remote(deploy, client)
        transfer["scp_file"](client, SQL_FILE, remote_backup)
        sql_hash = hashlib.sha256(SQL_FILE.read_bytes()).hexdigest()
        uploaded_hash = deploy["run"](client, f"sha256sum '{remote_backup}/{SQL_FILE.name}' | cut -d' ' -f1")[1]
        if uploaded_hash != sql_hash:
            raise RuntimeError("SCP SQL checksum mismatch")
        remote_command = ("set -euo pipefail\n" + deploy["DB_ENV"] +
                          f"\nMYSQL_PWD=\"$DB_PASS\" mysql -u \"$DB_USER\" opc_platform < '{remote_backup}/{SQL_FILE.name}'")
        deploy["run"](client, remote_command, timeout=180)
        remote_after = verify(remote_mysql, remote_before, sites)
        local_mysql(SQL_FILE.read_text(encoding="utf-8"))
        local_after = verify(local_mysql, local_before, sites)
        print(json.dumps({"local": {"before": local_before, "after": local_after, "backup": str(local_backup)}, "server": {"before": remote_before, "after": remote_after, "backup": remote_backup}}, ensure_ascii=True))
    finally:
        client.close()


def main() -> None:
    sites = load_sites()
    SQL_FILE.parent.mkdir(parents=True, exist_ok=True)
    SQL_FILE.write_text(build_sql(sites), encoding="utf-8")
    print(json.dumps({"prepared": len(sites), "siteNames": [site["name"] for site in sites], "sql": str(SQL_FILE)}, ensure_ascii=True))
    if "--apply" in sys.argv[1:]:
        apply(sites)


if __name__ == "__main__":
    main()
