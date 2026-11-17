import json, bisect, sys
symd = json.load(open('/path/to/sptm-resources/lab/kc/kernel-24A446.decompressed.symbols.json'))
syms = sorted((int(k), v) for k, v in symd.items())
addrs = [a for a, _ in syms]
for a in sys.argv[1:]:
    t = int(a, 16)
    i = bisect.bisect_right(addrs, t) - 1
    print(hex(t), '->', syms[i][1], hex(syms[i][0]), 'delta', hex(t - syms[i][0]),
          '| next:', syms[i+1][1] if i+1 < len(syms) else '?')
