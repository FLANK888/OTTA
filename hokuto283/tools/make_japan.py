"""把 @svg-maps/japan 的都道府縣輪廓簡化成 index.html 用的小地圖資料。

用法：npm pack @svg-maps/japan 後解開，python make_japan.py package/index.js
輸出 JSON（印到標準輸出），貼到 index.html 的 JP。
來源：MapSVG（mapsvg.com/maps/japan），CC BY 4.0；這裡把座標取整、去除小島，並省略沖繩。
"""
import json
import re
import sys

GRID = 1.5  # 座標對齊的格距；相鄰縣共用邊界點，對齊後仍然相接
MIN_AREA = 9
TOK = re.compile(r"[mz]|-?\d+(?:\.\d+)?(?:e-?\d+)?", re.I)


def rings(path):
    x = y = 0.0
    ring, tok, i, sx, sy = [], TOK.findall(path), 0, 0.0, 0.0
    while i < len(tok):
        if tok[i] == "m":
            if ring:
                yield ring
            i += 1
            x, y = x + float(tok[i]), y + float(tok[i + 1])
            sx, sy, ring, i = x, y, [(x, y)], i + 2
        elif tok[i] == "z":
            yield ring
            ring, x, y, i = [], sx, sy, i + 1
        else:
            x, y = x + float(tok[i]), y + float(tok[i + 1])
            ring.append((x, y))
            i += 2


def simplify(ring):
    out = []
    for x, y in ring:
        p = (round(x / GRID), round(y / GRID))
        if not out or out[-1] != p:
            out.append(p)
    if len(out) > 1 and out[0] == out[-1]:
        out.pop()
    a = abs(sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(out, out[1:] + out[:1]))) / 2
    return out if len(out) > 2 and a >= MIN_AREA / GRID ** 2 else None


src = open(sys.argv[1], encoding="utf-8").read()
res = {}
for pid, path in re.findall(r'"id":"([^"]+)","path":"([^"]+)"', src):
    if pid == "okinawa":
        continue
    d = ""
    for r in filter(None, map(simplify, rings(path))):
        d += f"M{r[0][0]} {r[0][1]}l" + " ".join(f"{b[0]-a[0]} {b[1]-a[1]}" for a, b in zip(r, r[1:])).replace(" -", "-") + "z"
    res[pid] = d
print(json.dumps(res, separators=(",", ":")))
