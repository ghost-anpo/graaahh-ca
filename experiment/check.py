"""Python 3.13, standard library only. Run in the experiment directory."""
import csv

N = 4095
B = N + 2
W = 2 * B + 1
O = B * W + B
D = (1, W+1, W, W-1, -1, -W-1, -W, 1-W)


def run(name, headings):
    active = {O+D[h]: h for h in headings}
    seen = bytearray(W * W)
    seen[O] = 1
    for p in active:
        seen[p] = 1
    rule = {0}
    hist = [0] * 9
    first = None
    with open(name+'.csv', 'w', newline='') as f:
        out = csv.writer(f)
        out.writerow(['n', 'active', 'east', 'prediction', 'diff',
                      'm1', 'm2', 'm3', 'm4', 'xor_errors'])
        for n in range(N+1):
            counts = [0] * 9
            if n:
                hits = {}
                for p, h in active.items():
                    for j in ((h-1) % 8, (h+1) % 8):
                        q = p + D[j]
                        if not seen[q]:
                            # First direction survives only for a single hit.
                            hits[q] = hits[q]+8 if q in hits else j
                active = {}
                for q, v in hits.items():
                    m = v//8 + 1
                    counts[m] += 1
                    seen[q] = 1
                    if m == 1:
                        active[q] = v
                    elif m % 2 and first is None:
                        first = (n, q % W - B, q // W - B)
                assert not any(counts[5:])
                hist = [a+b for a, b in zip(hist, counts)]
            if n % 2:
                rule = {y-1 for y in rule} ^ {y+1 for y in rule}
            east = {p//W-B for p in active if p % W == B+n+1}
            pred = 2**((n+1)//2).bit_count()
            diff = len(east ^ rule)
            assert diff == 0 and len(east) == pred
            out.writerow([n, len(active), len(east), pred, diff,
                          *counts[1:5], sum(counts[3::2])])
    print(name, hist[1:5], first, sum(seen), len(active), flush=True)


run('cross', (0, 2, 4, 6))
run('single', (0,))
