import json
from pathlib import Path
import urllib.request

url = "https://findopc.online/api/public/policies?page=1&pageSize=500"
with urllib.request.urlopen(url, timeout=30) as response:
    payload = json.load(response)
records = payload.get("data", [])
output = Path("outputs/archive/policy-evidence/V1-20260826/policies-public-20260826.json")
output.parent.mkdir(parents=True, exist_ok=True)
with output.open("w", encoding="utf-8") as handle:
    json.dump(records, handle, ensure_ascii=False, indent=2)
print(f"records={len(records)}")
for record in records:
    print(f"{record.get('id')}|{record.get('regionName')}|{record.get('title')}|{record.get('tags','')}")
