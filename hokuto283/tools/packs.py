"""語音分包：只有一種車用到的片段放進該車種的檔案，其餘放 base。頁面只載入 base 與目前車種。

輸出 voice/{m|f}-{ja|en}-{分包}.js。這裡的車站編號要和 index.html 的 ST、RT 一致。
"""
import base64
import json
import pathlib
import re

r = range
STATIONS = {
    "hok": {*r(0, 16)},
    "nex": {*r(16, 30)},
    "yak": {*r(30, 43)},
    "odo": {22, 23, 27, 29, *r(43, 54), *r(89, 95)},
    "spx": {*r(54, 64)},
    "gin": {*r(64, 80), 30, 35, *r(37, 43), *r(80, 89)},
    "sun": {22, 27, 46, 95, 96, 97, 98, 66, 69, 30, 31, 33, 34, 37, 38, 39, 41, 42, 99, 100, 101},
    "sap": {22, 23, 27, 46, *r(48, 54)},
    "yuf": {*r(102, 111)},
    "noz": {22, 23, 111, 112, 64, 65, 113, 30, 82, 114, 110},
    "kum": {*r(115, 150)},
    "hir": {*r(150, 206)},
    "nag": {*r(206, 244)},
}
# 片段名稱（或開頭）屬於哪一種車；沒列到的放 base
OWN = {
    "hok": "thanks bye super hokuto g_koma g_uchi g_taru",
    "nex": "nex luggage g_tree",
    "yak": "yakumo g_taka",
    "odo": "odoriko",
    "spx": "spacia thanks_t bye_t cafe g_sumida g_nikko",
    "gin": "ginga free g_kareki g_hashi g_akashi g_miya g_seto",
    "sun": "sunseto sunizumo berth shower g_ohashi",
    "sap": "saphir green cafeteria",
    "yuf": "yufuin thanks_k bye_k buffet g_jion g_yufu g_beppu",
    "noz": "nozomi thanks_z bye_z zfree zlug trz g_zfuji g_himeji",
    "kum": "kma kmb kthanks kbye kthis kfare kbell khold khurry krush kcar kterm knoride kyel klatea klateb ksignal ksorry g_kumajo",
}
# 路面電車共用的句子：熊本市電以 k 開頭、廣島電鐵以 h、長崎電氣軌道以 n 開頭
TRAM = "kthis kbell khold khurry krush kcar kterm knoride kyel klatea klateb ksignal ksorry".split()
OWN["hir"] = " ".join(["hr1 hr2 hthanks hbye hfare g_dome g_itsuku", *("h" + k[1:] for k in TRAM)])
OWN["nag"] = " ".join(["na1 na3 na5 nthanks nbye nfare g_dejima g_port", *("n" + k[1:] for k in TRAM)])
OWNER = {k: p for p, ks in OWN.items() for k in ks.split()}


def pack(key):
    k = re.sub(r"^svc_", "", key)
    if k in OWNER:
        return OWNER[k]
    m = re.fullmatch(r"([a-z]+)_(\d+)", k)
    if not m:
        return "base"
    name, n = m[1], int(m[2])
    if name in OWNER:
        return OWNER[name]
    if name == "num":
        return "noz" if n > 54 else "base"
    if name in ("in", "out"):
        return "noz" if n > 11 else "base"
    use = [p for p, st in STATIONS.items() if n in st]
    assert use, key
    return use[0] if len(use) == 1 else "base"


def write(who, lang, clips, audio, credit):
    out = pathlib.Path(__file__).resolve().parent.parent / "voice"
    out.mkdir(exist_ok=True)
    packs = {}
    for (k, t), a in zip(clips.items(), audio):
        row = json.dumps([t, base64.b64encode(a).decode()], ensure_ascii=False)
        packs.setdefault(pack(k), []).append(f" {json.dumps('e_' + k if lang == 'en' else k)}:{row}")
    for p, rows in packs.items():
        f = out / f"{who}-{lang}-{p}.js"
        f.write_text(f"// 自動產生，請勿手動編輯。語音：{credit}\n"
                     f'addVoice("{who}-{lang}",{{\n' + ",\n".join(rows) + "\n});\n", encoding="utf-8")
        print(f.name, len(rows), f.stat().st_size)
    print(len(clips), "clips")
