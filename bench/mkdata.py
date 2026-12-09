"""Writes the JSON document the jsonsum program reads: deterministic, about 2 MB."""
import json
import sys

items = []
for number in range(20000):
    tags = [f"tag{(number * 7 + k) % 13}" for k in range(number % 4)]
    items.append({"id": number, "name": f"item-{number:05}", "cents": (number * 7919) % 100000, "tags": tags})
with open(sys.argv[1], "w") as out:
    json.dump({"version": 1, "items": items}, out)
