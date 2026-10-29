import bisect, json
img = open('kernel-24A446.decompressed', 'rb').read()
needle = b'applejpegdriver'
idx = 0
seen = set()
while True:
    i = img.find(needle, idx)
    if i < 0:
        break
    idx = i + 1
    s = i
    while s > 0 and 32 <= img[s-1] < 127:
        s -= 1
    e = img.find(b'\0', i)
    if e < 0:
        continue
    t = img[s:e].decode('ascii', 'replace')
    if 'com.apple' in t and t not in seen:
        seen.add(t)
        print(hex(0xfffffff007004000 + s), t)
