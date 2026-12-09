import sys
limit = int(sys.argv[1])
composite = bytearray(limit + 1)
count = 0
total = 0
for n in range(2, limit + 1):
    if not composite[n]:
        count += 1
        total += n
        for multiple in range(n * n, limit + 1, n):
            composite[multiple] = 1
print(f"{count} primes up to {limit}, sum {total}")
