import json
import sys

with open(sys.argv[1]) as handle:
    value = json.load(handle)
items = value["items"]
cents = sum(item["cents"] for item in items)
tagged = sum(1 for item in items if item["tags"])
again = json.dumps(value, separators=(",", ":"))
print(f"{len(items)} items, {cents} cents, {tagged} tagged, {len(again)} bytes")
