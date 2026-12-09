import os
import re
import sys
from collections import Counter

files = []
for directory, subdirectories, names in os.walk(sys.argv[1]):
    subdirectories.sort()
    files.extend(os.path.join(directory, name) for name in sorted(names) if name.endswith(".rs"))
counts = Counter()
words = 0
for path in files:
    with open(path, encoding="utf-8") as handle:
        for word in re.split(r"[^\w]", handle.read()):
            if word:
                words += 1
                counts[word] += 1
print(f"{len(files)} files, {words} words, {len(counts)} distinct")
for word, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))[:5]:
    print(count, word)
