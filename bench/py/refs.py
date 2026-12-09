import os
import re
import sys

files = []
for directory, subdirectories, names in os.walk(sys.argv[1]):
    subdirectories.sort()
    files.extend(os.path.join(directory, name) for name in sorted(names) if name.endswith(".md"))
pattern = re.compile(r"(?:^|[^0-9A-Za-z_/])#([0-9]+)\b", re.MULTILINE)
numbers = set()
found = 0
for path in files:
    with open(path, encoding="utf-8") as handle:
        for match in pattern.finditer(handle.read()):
            found += 1
            numbers.add(int(match.group(1)))
print(f"{len(files)} files, {found} references, {len(numbers)} distinct, highest {max(numbers, default=0)}")
