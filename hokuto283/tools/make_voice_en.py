"""產生 voice-en.js（男聲 rms）與 voice-en-f.js（女聲 slt）：用 Flite 預先合成英文廣播片段。

需求：apt install flite，pip install numpy，以及 ffmpeg
用法：python make_voice_en.py m|f   （輸出到上一層）
"""
import base64
import json
import pathlib
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np

VOICE, OUT, VAR = {"m": ("rms", "voice-en.js", "VOICE_EN"), "f": ("slt", "voice-en-f.js", "VOICE_EN_F")}[sys.argv[1]]

# 站名與發音（CMU 音素）；順序要和 index.html 的 ST 一致
ST = [
    ("Hakodate", "hh aa1 k ow0 d aa1 t ey0"),
    ("Goryokaku", "g ao1 r y ow0 k aa1 k uw0"),
    ("Shin-Hakodate-Hokuto", "sh ih1 n hh aa0 k ow0 d aa1 t ey0 hh ow1 k uw0 t ow0"),
    ("Onuma-Koen", "ow1 n uw0 m aa0 k ow1 eh0 n"),
    ("Mori", "m ao1 r iy0"),
    ("Yakumo", "y aa1 k uw0 m ow0"),
    ("Oshamambe", "ow0 sh aa0 m aa1 m b ey0"),
    ("Toya", "t ow1 y aa0"),
    ("Date-Mombetsu", "d aa1 t ey0 m ow0 m b eh1 t s uw0"),
    ("Higashi-Muroran", "hh ih0 g aa1 sh iy0 m uh1 r ow0 r aa0 n"),
    ("Noboribetsu", "n ow0 b ao1 r iy0 b eh1 t s uw0"),
    ("Shiraoi", "sh ih0 r aa1 ow0 iy0"),
    ("Tomakomai", "t ow0 m aa0 k ow0 m ay1"),
    ("Minami-Chitose", "m iy0 n aa1 m iy0 ch ih0 t ow1 s ey0"),
    ("Shin-Sapporo", "sh ih1 n s aa1 p ao0 r ow0"),
    ("Sapporo", "s aa1 p ao0 r ow0"),
    ("Narita Airport Terminal 1", None),
    ("Narita Airport Terminal 2 and 3", None),
    ("Narita", "n aa1 r iy0 t aa0"),
    ("Sakura", "s aa1 k uh0 r aa0"),
    ("Yotsukaido", "y ow0 t s uw0 k ay1 d ow0"),
    ("Chiba", "ch iy1 b aa0"),
    ("Tokyo", "t ow1 k y ow0"),
    ("Shinagawa", "sh iy0 n aa1 g aa0 w aa0"),
    ("Shibuya", "sh ih0 b uw1 y aa0"),
    ("Shinjuku", "sh ih1 n jh uw0 k uw0"),
    ("Musashi-Kosugi", "m uw0 s aa1 sh iy0 k ow0 s uw1 g iy0"),
    ("Yokohama", "y ow0 k ow0 hh aa1 m aa0"),
    ("Totsuka", "t ow1 t s uw0 k aa0"),
    ("Ofuna", "ow1 f uw0 n aa0"),
    ("Okayama", "ow0 k aa0 y aa1 m aa0"),
    ("Kurashiki", "k uw0 r aa1 sh iy0 k iy0"),
    ("Soja", "s ow1 jh aa0"),
    ("Bitchu-Takahashi", "b iy1 ch uw0 t aa0 k aa0 hh aa1 sh iy0"),
    ("Niimi", "n iy1 m iy0"),
    ("Shoyama", "sh ow0 y aa1 m aa0"),
    ("Neu", "n eh1 uw0"),
    ("Yonago", "y ow1 n aa0 g ow0"),
    ("Yasugi", "y aa1 s uw0 g iy0"),
    ("Matsue", "m aa1 t s uw0 eh0"),
    ("Tamatsukuri-Onsen", "t aa0 m aa1 t s uw0 k uw0 r iy0 ow1 n s eh0 n"),
    ("Shinji", "sh ih1 n jh iy0"),
    ("Izumoshi", "iy0 z uw0 m ow1 sh iy0"),
    ("Kawasaki", "k aa0 w aa0 s aa1 k iy0"),
    ("Odawara", "ow0 d aa0 w aa1 r aa0"),
    ("Yugawara", "y uw0 g aa0 w aa1 r aa0"),
    ("Atami", "aa1 t aa0 m iy0"),
    ("Ajiro", "aa1 jh iy0 r ow0"),
    ("Ito", "iy1 t ow0"),
    ("Izu-Kogen", "iy1 z uw0 k ow1 g eh0 n"),
    ("Izu-Atagawa", "iy1 z uw0 aa0 t aa1 g aa0 w aa0"),
    ("Izu-Inatori", "iy1 z uw0 iy0 n aa1 t ao0 r iy0"),
    ("Kawazu", "k aa1 w aa0 z uw0"),
    ("Izukyu-Shimoda", "iy1 z uw0 k y uw0 sh iy0 m ow1 d aa0"),
    ("Asakusa", "aa0 s aa1 k uw0 s aa0"),
    ("Tokyo Skytree", None),
    ("Kita-Senju", "k iy0 t aa0 s eh1 n jh uw0"),
    ("Kasukabe", "k aa0 s uw1 k aa0 b ey0"),
    ("Tochigi", "t ow1 ch iy0 g iy0"),
    ("Shin-Kanuma", "sh ih1 n k aa1 n uw0 m aa0"),
    ("Shimo-Imaichi", "sh iy0 m ow0 iy0 m aa1 iy0 ch iy0"),
    ("Tobu-Nikko", "t ow1 b uw0 n iy1 k ow0"),
    ("Tobu World Square", None),
    ("Kinugawa-Onsen", "k iy1 n uw0 g aa0 w aa0 ow1 n s eh0 n"),
    ("Kyoto", "k y ow1 t ow0"),
    ("Shin-Osaka", "sh ih1 n ow1 s aa0 k aa0"),
    ("Osaka", "ow1 s aa0 k aa0"),
    ("Sannomiya", "s aa0 n n ow1 m iy0 y aa0"),
    ("Kobe", "k ow1 b ey0"),
    ("Himeji", "hh iy1 m eh0 jh iy0"),
    ("Tennoji", "t eh1 n n ow0 jh iy0"),
    ("Wakayama", "w aa0 k aa1 y aa0 m aa0"),
    ("Kii-Tanabe", "k iy1 t aa0 n aa1 b ey0"),
    ("Shirahama", "sh iy0 r aa0 hh aa1 m aa0"),
    ("Susami", "s uw1 s aa0 m iy0"),
    ("Kushimoto", "k uw0 sh iy0 m ow1 t ow0"),
    ("Koza", "k ow1 z aa0"),
    ("Taiji", "t ay1 jh iy0"),
    ("Kii-Katsuura", "k iy1 k aa0 t s uw1 r aa0"),
    ("Shingu", "sh ih1 n g uw0"),
]
TERMINALS = (0, 15, 16, 22, 25, 29, 30, 42, 53, 54, 61, 63, 64, 79)
WORDS = {n: p for n, p in ST if p}
WORDS.update({
    "Hokuto": "hh ow1 k uw0 t ow0",
    "Isaribi": "iy0 s aa1 r iy0 b iy0",
    "Hokkaido": "hh ao0 k ay1 d ow0",
    "Shinkansen": "sh ih1 n k aa1 n s eh0 n",
    "Kutchan": "k uw1 ch aa0 n",
    "Otaru": "ow1 t aa0 r uw0",
    "Muroran": "m uh1 r ow0 r aa0 n",
    "Hidaka": "hh iy1 d aa0 k aa0",
    "Chitose": "ch ih0 t ow1 s ey0",
    "Sekisho": "s eh1 k iy0 sh ow0",
    "Keisei": "k ey1 s ey0",
    "Sobu": "s ow1 b uw0",
    "Uchibo": "uw1 ch iy0 b ow0",
    "Sotobo": "s ow1 t ow0 b ow0",
    "Yamanote": "y aa0 m aa0 n ow1 t ey0",
    "Keihin-Tohoku": "k ey1 hh ih0 n t ow1 hh ow0 k uw0",
    "Chuo": "ch uw1 ow0",
    "Tokaido": "t ow0 k ay1 d ow0",
    "Keikyu": "k ey1 k y uw0",
    "Tokyu": "t ow1 k y uw0",
    "Keio": "k ey1 ow0",
    "Inokashira": "iy1 n ow0 k aa1 sh iy0 r aa0",
    "Odakyu": "ow0 d aa1 k y uw0",
    "Nambu": "n aa1 m b uw0",
    "Negishi": "n eh1 g iy0 sh iy0",
    "Sotetsu": "s ow1 t eh0 t s uw0",
    "Shonan": "sh ow1 n aa0 n",
    "Sanyo": "s aa1 n y ow0",
    "Seto-Ohashi": "s eh1 t ow0 ow0 hh aa1 sh iy0",
    "Tsuyama": "t s uw0 y aa1 m aa0",
    "Momotaro": "m ow0 m ow0 t aa1 r ow0",
    "Rinkai": "r ih1 n k ay0",
    "Mizushima": "m iy0 z uw1 sh iy0 m aa0",
    "Ibara": "iy1 b aa0 r aa0",
    "Kishin": "k iy1 sh ih0 n",
    "Geibi": "g ey1 b iy0",
    "Sakai": "s aa0 k ay1",
    "Sanin": "s aa1 n ih0 n",
    "Tottori": "t ow0 t ao1 r iy0",
    "Kisuki": "k iy1 s uw0 k iy0",
    "Hamada": "hh aa0 m aa1 d aa0",
    "Ichibata": "iy0 ch iy0 b aa1 t aa0",
    "Odoriko": "ow0 d ow1 r iy0 k ow0",
    "Hakone": "hh aa0 k ow1 n eh0",
    "Tozan": "t ow1 z aa0 n",
    "Daiyuzan": "d ay1 y uw0 z aa0 n",
    "Numazu": "n uw1 m aa0 z uw0",
    "Izukyu": "iy1 z uw0 k y uw0",
    "Spacia": "s p ey1 sh iy0 aa0",
    "Skytree": "s k ay1 t r iy0",
    "Tobu": "t ow1 b uw0",
    "Ginza": "g ih1 n z aa0",
    "Hanzomon": "hh aa1 n z ow0 m ow0 n",
    "Joban": "jh ow1 b aa0 n",
    "Tsukuba": "t s uw1 k uw0 b aa0",
    "Oshiage": "ow0 sh iy0 aa1 g ey0",
    "Higashi": "hh ih0 g aa1 sh iy0",
    "Ryomo": "r iy0 ow1 m ow0",
    "Shin-Fujiwara": "sh ih1 n f uw0 jh iy0 w aa1 r aa0",
    "Aizu": "ay1 z uw0",
    "Ginga": "g ih1 n g aa0",
    "Nara": "n aa1 r aa0",
    "Sagano": "s aa1 g aa0 n ow0",
    "Kosei": "k ow1 s ey0",
    "Kintetsu": "k ih1 n t eh1 t s uw0",
    "Midosuji": "m iy1 d ow0 s uw0 jh iy0",
    "Takarazuka": "t aa0 k aa0 r aa1 z uw0 k aa0",
    "Hankyu": "hh aa1 n k y uw0",
    "Hanshin": "hh aa1 n sh ih0 n",
    "Bantan": "b aa1 n t aa0 n",
    "Yamatoji": "y aa0 m aa1 t ow0 jh iy0",
    "Kishigawa": "k iy0 sh iy0 g aa1 w aa0",
    "Kisei": "k iy1 s ey0",
    "Kumanoshi": "k uw0 m aa0 n ow1 sh iy0",
    "Yusei": "y uw1 s ey0",
})
CHANGE = "Please change here for "
c = {
    "thanks": "Thank you for traveling with JR Hokkaido today.",
    "bye": "Thank you for traveling with JR Hokkaido.",
    "thanks_e": "Thank you for traveling with JR East today.",
    "bye_e": "Thank you for traveling with JR East.",
    "thanks_w": "Thank you for traveling with JR West today.",
    "bye_w": "Thank you for traveling with JR West.",
    "reserved_w": "All seats on this train are reserved. If you do not have a reserved seat ticket, please tell the crew.",
    "svc_yakumo": "the limited express Yakumo,",
    "svc_odoriko": "the limited express Odoriko,",
    "svc_ginga": "the limited express West Express Ginga,",
    "free": "The free space in car number 4, Yusei, is open to all passengers.",
    "night": "The lights will be dimmed during the night. Please be considerate of passengers who are sleeping.",
    "svc_spacia": "the limited express Spacia X,",
    "thanks_t": "Thank you for traveling with Tobu Railway today.",
    "bye_t": "Thank you for traveling with Tobu Railway.",
    "cafe": "The cafe counter is open in car number 1. Please feel free to visit.",
    "this": "This is",
    "svc_super": "the limited express Super Hokuto,",
    "svc_hokuto": "the limited express Hokuto,",
    "svc_nex": "the limited express Narita Express,",
    "stops": "We will be stopping at",
    "tilt": "This train tilts as it goes around curves. If you are standing, please hold on to a handrail.",
    "smoke": "Smoking is not allowed anywhere on this train.",
    "spring": "The cherry blossoms are in full bloom along the line. Please enjoy the view.",
    "summer": "It is very hot today. Please drink plenty of water.",
    "autumn": "The autumn leaves are at their best along the line. Please enjoy the view.",
    "winter": "Trains may be delayed because of snow. Thank you for your understanding.",
    "slip": "The platform may be slippery because of snow. Please watch your step.",
    "reserved": "All seats on this train are reserved. If your ticket does not have a seat number, please use any vacant seat.",
    "luggage": "Please use the luggage racks for large bags.",
    "left": "The doors on the left side will open.",
    "right": "The doors on the right side will open.",
    "forget": "Please make sure you have all your belongings with you.",
    "term": "terminating here.",
    "noride": "Please do not board this train.",
    "yellow": "For your safety, please stand behind the yellow line.",
    "hurry": "The train is about to depart. Please board now.",
    "rush": "Please do not rush onto the train.",
    "doors": "The doors are closing. Please be careful.",
    "tr_1": CHANGE + "the South Hokkaido Isaribi Railway line.",
    "tr_2": CHANGE + "the Hokkaido Shinkansen.",
    "tr_6": CHANGE + "the Hakodate line, for Kutchan and Otaru.",
    "tr_9": CHANGE + "trains to Muroran.",
    "tr_12": CHANGE + "the Hidaka line.",
    "tr_13": CHANGE + "trains to New Chitose Airport, and the Sekisho line.",
    "tr_16": "Passengers for Terminal 1, please get off here.",
    "tr_17": "Passengers for Terminal 2 and Terminal 3, please get off here.",
    "tr_18": CHANGE + "the Narita line, and the Keisei line.",
    "tr_19": CHANGE + "the Sobu Main line.",
    "tr_21": CHANGE + "the Uchibo line, and the Sotobo line.",
    "tr_22": CHANGE + "the Shinkansen, the Yamanote line, the Keihin-Tohoku line, and the Chuo line.",
    "tr_23": CHANGE + "the Tokaido Shinkansen, and the Keikyu line.",
    "tr_24": CHANGE + "the Tokyu line, the Keio Inokashira line, and the subway.",
    "tr_25": CHANGE + "the Chuo line, the Odakyu line, the Keio line, and the subway.",
    "tr_26": CHANGE + "the Nambu line, and the Tokyu line.",
    "tr_27": CHANGE + "the Tokaido line, the Negishi line, the Keikyu line, and the Sotetsu line.",
    "tr_28": CHANGE + "the subway.",
    "tr_29": CHANGE + "the Tokaido line, the Negishi line, and the Shonan Monorail.",
    "tr_30": CHANGE + "the Sanyo Shinkansen, the Seto-Ohashi line, the Tsuyama line, and the Momotaro line.",
    "tr_31": CHANGE + "the Sanyo line, and the Mizushima Rinkai Railway.",
    "tr_32": CHANGE + "the Momotaro line, and the Ibara Railway.",
    "tr_34": CHANGE + "the Kishin line, and the Geibi line.",
    "tr_37": CHANGE + "the Sakai line, and the Sanin line for Tottori.",
    "tr_41": CHANGE + "the Kisuki line.",
    "tr_42": CHANGE + "the Sanin line for Hamada, and the Ichibata Electric Railway.",
    "tr_43": CHANGE + "the Nambu line, and the Keihin-Tohoku line.",
    "tr_44": CHANGE + "the Tokaido Shinkansen, the Odakyu line, the Hakone Tozan line, and the Daiyuzan line.",
    "tr_46": CHANGE + "the Tokaido Shinkansen, and the Tokaido line for Numazu.",
    "tr_48": CHANGE + "local trains on the Izukyu line.",
    "tr_54": CHANGE + "the Ginza subway line, and the Asakusa subway line.",
    "tr_55": "Please change at nearby Oshiage station for the Hanzomon subway line, the Asakusa subway line, and the Keisei line.",
    "tr_56": CHANGE + "the Joban line, the Tsukuba Express, and the subway.",
    "tr_57": CHANGE + "the Tobu Urban Park line.",
    "tr_58": CHANGE + "the Ryomo line.",
    "tr_60": CHANGE + "local trains to Tobu-Nikko, and Kinugawa-Onsen.",
    "tr_63": CHANGE + "trains to Shin-Fujiwara, and Aizu.",
    "tr_64": CHANGE + "the Tokaido Shinkansen, the Nara line, the Sagano line, the Kosei line, the Kintetsu line, and the subway.",
    "tr_65": CHANGE + "the Shinkansen, the Osaka Higashi line, and the Midosuji subway line.",
    "tr_66": CHANGE + "the Osaka Loop line, the Takarazuka line, the Hankyu line, the Hanshin line, and the subway.",
    "tr_67": CHANGE + "the Hankyu line, the Hanshin line, the subway, and the Port Liner.",
    "tr_69": CHANGE + "the Sanyo Shinkansen, the Bantan line, the Kishin line, and the Sanyo Electric Railway.",
    "tr_70": CHANGE + "the Osaka Loop line, the Yamatoji line, the Kintetsu line, and the subway.",
    "tr_71": CHANGE + "the Wakayama line, and the Kishigawa line.",
    "tr_79": CHANGE + "the Kisei line for Kumanoshi.",
}
for i in range(1, 55):
    c[f"num_{i}"] = f"number {i},"
for i in range(1, 12):
    c[f"in_{i}"] = f"Now approaching platform {i},"
    c[f"out_{i}"] = f"Departing from platform {i},"
for i, (n, _) in enumerate(ST):
    c[f"n_{i}"] = f"{n},"
    c[f"next_{i}"] = f"The next station is {n}."
    c[f"arr_{i}"] = f"We will soon be arriving at {n}."
for i in TERMINALS:
    n = ST[i][0]
    c[f"for_{i}"] = f"bound for {n}."
    c[f"end_{i}"] = f"and {n}, our final stop."
    c[f"nextend_{i}"] = f"The next station is {n}, our final stop."
    c[f"soonend_{i}"] = f"We will soon be arriving at {n}, our final stop."

# 每個站名換成單一代號，再用自訂字典指定發音，避免連字號被拆開唸。
# 代號必須像英文單字（子音母音相間），否則 Flite 會逐個字母拼讀
SYL = ["ba", "do", "fi", "ga", "lo", "mi", "na", "po"]
ALIAS = {w: "ra" + SYL[i // 64] + SYL[i // 8 % 8] + SYL[i % 8] + "lo" for i, w in enumerate(WORDS)}
PATTERN = re.compile(r"\b(" + "|".join(sorted(map(re.escape, WORDS), key=len, reverse=True)) + r")\b")


def synth(text, lex, tmp, k):
    wav = pathlib.Path(tmp, f"{k}.wav")
    spoken = PATTERN.sub(lambda m: ALIAS[m[1]], text).replace("JR", "J R")
    said = subprocess.run(["flite", "-voice", VOICE, "-add_lex", lex, "--setf", "duration_stretch=1.08", "-ps",
                           "-t", spoken + " ", "-o", str(wav)], check=True, capture_output=True, text=True).stdout
    said = " ".join(said.replace("pau", "").split())
    for w in PATTERN.findall(text):  # 確認站名、路線名真的照指定的音素發音
        want = re.sub(r"\d", "", WORDS[w])
        if want not in said:
            raise SystemExit(f"{k}：{w} 發音不符，應為 {want}，實際 {said}")
    # 去頭尾靜音、統一音量
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav), "-af",
                          "silenceremove=1:0:-45dB,areverse,silenceremove=1:0:-45dB,areverse,"
                          "adelay=30,apad=pad_dur=0.06", "-f", "f32le", "-"], stdout=subprocess.PIPE, check=True).stdout
    x = np.frombuffer(raw, "<f4")
    x = x / np.abs(x).max() * 0.9
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", "16000", "-ac", "1", "-i", "-",
                           "-ar", "24000", "-b:a", "32k", "-f", "mp3", "-"],
                          input=x.astype("<f4").tobytes(), stdout=subprocess.PIPE, check=True).stdout


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(4) as pool:
        lex = pathlib.Path(tmp, "lex")
        lex.write_text("".join(f"{ALIAS[w]} : {p}\n" for w, p in WORDS.items()))
        audio = list(pool.map(lambda kv: synth(kv[1], str(lex), tmp, kv[0]), c.items()))
    rows = [f" {json.dumps('e_' + k)}:{json.dumps([t, base64.b64encode(a).decode()])}"
            for (k, t), a in zip(c.items(), audio)]
    out = pathlib.Path(__file__).resolve().parent.parent / OUT
    out.write_text("// 由 tools/make_voice_en.py 產生，請勿手動編輯。\n"
                   f"// 語音：Flite cmu_us_{VOICE} (c) Carnegie Mellon University\n"
                   "window." + VAR + "={\n" + ",\n".join(rows) + "\n};\n", encoding="utf-8")
    print(len(c), "clips", out.stat().st_size, "bytes")
