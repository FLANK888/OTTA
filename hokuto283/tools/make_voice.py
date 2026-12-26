"""產生 voice.js：用 Open JTalk 預先合成所有廣播語音片段。

需求：pip install pyopenjtalk numpy，以及 ffmpeg
聲音：apt install hts-voice-nitech-jp-atr503-m001（成年男聲，CC BY 3.0）
用法：python make_voice.py [聲音檔.htsvoice]   （輸出到上一層的 voice.js）
"""
import base64
import json
import pathlib
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pyopenjtalk

ST = ["函館", "五稜郭", "新函館北斗", "大沼公園", "森", "八雲", "長万部", "洞爺",
      "伊達紋別", "東室蘭", "登別", "白老", "苫小牧", "南千歳", "新札幌", "札幌",
      # 16 起為成田特快；編號要和 index.html 的 ST 一致
      "成田空港", "空港第2ビル", "成田", "佐倉", "四街道", "千葉", "東京", "品川",
      "渋谷", "新宿", "武蔵小杉", "横浜", "戸塚", "大船",
      # 30 起為やくも
      "岡山", "倉敷", "総社", "備中高梁", "新見", "生山", "根雨", "米子", "安来", "松江",
      "玉造温泉", "宍道", "出雲市",
      # 43 起為踊り子（東京、品川、横浜、大船與成田特快共用）
      "川崎", "小田原", "湯河原", "熱海", "網代", "伊東", "伊豆高原", "伊豆熱川", "伊豆稲取", "河津",
      "伊豆急下田",
      # 54 起為スペーシア X
      "浅草", "とうきょうスカイツリー", "北千住", "春日部", "栃木", "新鹿沼", "下今市", "東武日光",
      "東武ワールドスクウェア", "鬼怒川温泉"]
TERMINALS = (0, 15, 16, 22, 25, 29, 30, 42, 53, 54, 61, 63)
TRANSFER = {
    1: "道南いさりび鉄道線は、お乗り換えです。",
    2: "北海道新幹線は、お乗り換えです。",
    6: "函館線、倶知安、小樽方面は、お乗り換えです。",
    9: "室蘭方面は、お乗り換えです。",
    12: "日高線は、お乗り換えです。",
    13: "新千歳空港方面、石勝線方面は、お乗り換えです。",
    16: "第1ターミナルをご利用のお客様は、こちらでお降りください。",
    17: "第2ターミナル、第3ターミナルをご利用のお客様は、こちらでお降りください。",
    18: "成田線、京成線は、お乗り換えです。",
    19: "総武本線、成東方面は、お乗り換えです。",
    21: "内房線、外房線は、お乗り換えです。",
    22: "新幹線、山手線、京浜東北線、中央線は、お乗り換えです。",
    23: "東海道新幹線、京急線は、お乗り換えです。",
    24: "東急線、京王井の頭線、地下鉄線は、お乗り換えです。",
    25: "中央線、小田急線、京王線、地下鉄線は、お乗り換えです。",
    26: "南武線、東急線は、お乗り換えです。",
    27: "東海道線、根岸線、京急線、相鉄線は、お乗り換えです。",
    28: "地下鉄線は、お乗り換えです。",
    29: "東海道線、根岸線、湘南モノレールは、お乗り換えです。",
    30: "山陽新幹線、瀬戸大橋線、津山線、桃太郎線は、お乗り換えです。",
    31: "山陽線、水島臨海鉄道線は、お乗り換えです。",
    32: "桃太郎線、井原鉄道線は、お乗り換えです。",
    34: "姫新線、芸備線は、お乗り換えです。",
    37: "境線、山陰線、鳥取方面は、お乗り換えです。",
    41: "木次線は、お乗り換えです。",
    42: "山陰線、浜田方面、一畑電車は、お乗り換えです。",
    43: "南武線、京浜東北線は、お乗り換えです。",
    44: "東海道新幹線、小田急線、箱根登山線、大雄山線は、お乗り換えです。",
    46: "東海道新幹線、東海道線、沼津方面は、お乗り換えです。",
    48: "伊豆急行線の普通列車は、お乗り換えです。",
    54: "地下鉄銀座線、都営浅草線は、お乗り換えです。",
    55: "地下鉄半蔵門線、都営浅草線、京成線は、押上駅でお乗り換えです。",
    56: "常磐線、つくばエクスプレス線、地下鉄線は、お乗り換えです。",
    57: "東武アーバンパークラインは、お乗り換えです。",
    58: "両毛線は、お乗り換えです。",
    60: "東武日光方面、鬼怒川温泉方面の普通列車は、お乗り換えです。",
    63: "新藤原、会津方面は、お乗り換えです。",
}

c = {
    "thanks": "本日も、JR北海道をご利用いただきまして、ありがとうございます。",
    "this": "この列車は、",
    "stops": "途中の停車駅は、",
    "tilt": "この列車は、カーブで車体を傾けて走ります。お立ちのお客様は、手すりなどにおつかまりください。",
    "smoke": "車内は、デッキも含めまして、全席禁煙です。",
    "left": "お出口は、左側です。",
    "right": "お出口は、右側です。",
    "forget": "お忘れ物のないよう、ご注意ください。",
    "bye": "本日は、JR北海道をご利用いただきまして、ありがとうございました。",
    "soon": "まもなく、",
    "term": "当駅どまりの列車が、まいります。",
    "noride": "この列車には、ご乗車になれません。",
    "yellow": "危ないですから、黄色い線の内側まで、お下がりください。",
    "thanks_e": "本日も、JR東日本をご利用いただきまして、ありがとうございます。",
    "bye_e": "本日は、JR東日本をご利用いただきまして、ありがとうございました。",
    "thanks_w": "本日も、JR西日本をご利用いただきまして、ありがとうございます。",
    "bye_w": "本日は、JR西日本をご利用いただきまして、ありがとうございました。",
    "reserved_w": "この列車は、全車指定席です。指定席特急券をお持ちでないお客様は、乗務員にお知らせください。",
    "thanks_t": "本日も、東武鉄道をご利用いただきまして、ありがとうございます。",
    "bye_t": "本日は、東武鉄道をご利用いただきまして、ありがとうございました。",
    "cafe": "1号車では、カフェカウンターを営業しております。どうぞ、ご利用ください。",
    # 季節
    "spring": "沿線では、桜が見ごろを迎えております。どうぞ、車窓の景色をお楽しみください。",
    "summer": "暑い日が続いております。こまめな水分補給を、お願いいたします。",
    "autumn": "沿線では、紅葉が見ごろを迎えております。どうぞ、車窓の景色をお楽しみください。",
    "winter": "雪の影響により、列車に遅れが出ることがあります。あらかじめご了承ください。",
    "slip": "ホームは、雪で滑りやすくなっております。足もとにご注意ください。",
    "reserved": "この列車は、全車指定席です。座席未指定券をお持ちのお客様は、空いている席をご利用ください。",
    "luggage": "大きなお荷物は、荷物置き場をご利用ください。",
    # 發車前催促
    "hurry": "まもなく、発車いたします。ご乗車のお客様は、お急ぎください。",
    "rush": "駆け込み乗車は、危険ですので、おやめください。",
    "doors": "ドアが閉まります。ご注意ください。",
}
for k in TERMINALS:
    n = ST[k]
    c[f"for_{k}"] = f"{n}ゆきです。"
    c[f"come_{k}"] = f"{n}ゆきが、まいります。"
    c[f"go_{k}"] = f"{n}ゆきが、発車いたします。"
    c[f"end_{k}"] = f"終点、{n}です。"
    c[f"nextend_{k}"] = f"次は、終点、{n}です。"
    c[f"soonend_{k}"] = f"まもなく、終点、{n}です。"
for i, n in enumerate(ST):
    c[f"n_{i}"] = f"{n}、"
    c[f"next_{i}"] = f"次は、{n}、{n}です。"
    c[f"arr_{i}"] = f"まもなく、{n}、{n}です。"
for i, t in TRANSFER.items():
    c[f"tr_{i}"] = t
for i in range(1, 12):
    c[f"in_{i}"] = f"{i}番線に、"
    c[f"out_{i}"] = f"{i}番線から、"
for i in range(1, 25):
    c[f"super_{i}"] = f"特急、スーパー北斗{i}号、"
    c[f"hokuto_{i}"] = f"特急、北斗{i}号、"
for i in range(1, 55):
    c[f"nex_{i}"] = f"特急、成田エクスプレス{i}号、"
for i in range(1, 31):
    c[f"yakumo_{i}"] = f"特急、やくも{i}号、"
for i in range(1, 21):
    c[f"odoriko_{i}"] = f"特急、踊り子{i}号、"
for i in range(1, 13):
    c[f"spacia_{i}"] = f"特急、スペーシアX{i}号、"


VOICE = sys.argv[1] if len(sys.argv) > 1 else \
    "/usr/share/hts-voice/nitech-jp-atr503-m001/nitech_jp_atr503_m001.htsvoice"
HALF_TONE = -1.5  # 降低音高，讓聲音更像中年車掌
SPEED = 0.95
engine = pyopenjtalk.HTSEngine(VOICE.encode())
engine.set_speed(SPEED)
engine.add_half_tone(HALF_TONE)
lock = threading.Lock()  # 合成引擎不能同時使用

READING = {"苫小牧": "とまこまい", "空いている": "あいている",
           "生山": "しょうやま", "井原鉄道": "いばら鉄道", "一畑電車": "いちばた電車",
           "伊豆熱川": "いずあたがわ", "伊豆急下田": "いずきゅうしもだ",
           "スペーシアX": "スペーシアエックス",
           "新鹿沼": "しんかぬま", "常磐線": "じょうばん線"}  # 字典讀錯的詞，合成時改用假名


def synth(text):
    for a, b in READING.items():
        text = text.replace(a, b)
    with lock:
        x, sr = engine.synthesize(pyopenjtalk.extract_fullcontext(text)), engine.get_sampling_frequency()
    x = x / np.abs(x).max()
    on = np.flatnonzero(np.abs(x) > 0.012)
    x = x[max(0, on[0] - 1200): on[-1] + 2400] * 0.9
    return subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "1", "-i", "-",
         "-ar", "24000", "-b:a", "32k", "-f", "mp3", "-"],
        input=x.astype("<f4").tobytes(), stdout=subprocess.PIPE, check=True).stdout


pyopenjtalk.g2p("あ")  # 先載入字典
with ThreadPoolExecutor(4) as pool:
    audio = list(pool.map(synth, c.values()))
rows = [f" {json.dumps(k)}:{json.dumps([t, base64.b64encode(a).decode()], ensure_ascii=False)}"
        for (k, t), a in zip(c.items(), audio)]
out = pathlib.Path(__file__).resolve().parent.parent / "voice.js"
out.write_text("// 由 tools/make_voice.py 產生，請勿手動編輯。\n"
               "// 語音：nitech_jp_atr503_m001 (c) 2003-2012 Nagoya Institute of Technology, 2003-2008 Tokyo Institute of Technology, CC BY 3.0\n"
               "window.VOICE={\n" + ",\n".join(rows) + "\n};\n", encoding="utf-8")
print(len(c), "clips", out.stat().st_size, "bytes")
