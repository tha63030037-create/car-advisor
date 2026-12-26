# -*- coding: utf-8 -*-
"""
Finding the cars a Roomi (consult chat) question is about (14 Dec 2026).

Two jobs, both deterministic so the LLM only ever sees real cars:
  * normalize(): Thai spellings of brands and models -> the English names in car_specs.json,
    so "คอโรลล่าครอส ดีไหม" finds the Toyota Corolla Cross instead of being refused as off-topic.
  * parse_filters() + browse(): "งบ 8 แสน 7 ที่นั่ง", "PPV ดีเซล", "MPV ไฮบริด", "บ้านน้ำท่วม"
    become hard filters (seats, body, fuel, budget, ground clearance, length) on the real data.
    A knowledge question ("แบต EV เสื่อมกี่ปี") is not a request for a list, so it gets no cars.
"""
import re

# longest first is applied automatically; values are the English tokens used in car names
TH_ALIASES = {
    # brands
    "โตโยต้า": "toyota", "ฮอนด้า": "honda", "มาสด้า": "mazda", "นิสสัน": "nissan", "อีซูซุ": "isuzu",
    "มิตซูบิชิ": "mitsubishi", "มิตซู": "mitsubishi", "ซูซูกิ": "suzuki", "ซูบารุ": "subaru",
    "ฮุนได": "hyundai", "ฮุนไดย์": "hyundai", "เกีย": "kia", "เอ็มจี": "mg", "บีวายดี": "byd",
    "จีลี่": "geely", "เบนซ์": "mercedes-benz", "เมอร์เซเดส": "mercedes-benz", "บีเอ็มดับเบิลยู": "bmw",
    "บีเอ็ม": "bmw", "มินิ": "mini", "เล็กซัส": "lexus", "อาวดี้": "audi", "ออดี้": "audi",
    "ปอร์เช่": "porsche", "เชอรี่": "chery", "โอโมดา": "omoda", "โอโมดะ": "omoda", "ฟอร์ด": "ford",
    "วอลโว่": "volvo", "เทสล่า": "tesla", "เทสลา": "tesla", "เจคู": "jaecoo", "แจคู": "jaecoo",
    "ดีพอล": "deepal", "ฉางอัน": "changan", "จีดับบลิวเอ็ม": "gwm", "ฮาวาล": "haval", "โอร่า": "ora",
    "แทงค์": "tank", "ซีคเกอร์": "zeekr", "เอ็กซ์เผิง": "xpeng", "ลีปมอเตอร์": "leapmotor",
    "วูหลิง": "wuling", "เปอโยต์": "peugeot", "จี๊ป": "jeep", "เดนซ่า": "denza", "ไอออน": "aion",
    "ลีพมอเตอร์": "leapmotor", "โลตัส": "lotus", "หงฉี": "hongqi", "หงชี": "hongqi", "โวย่า": "voyah", "สมาร์ท": "smart",
    "แลนด์โรเวอร์": "land rover", "แลนโรเวอร์": "land rover", "แลนด์ โรเวอร์": "land rover",
    "เรนจ์โรเวอร์ สปอร์ต": "range rover sport", "เรนจ์โรเวอร์สปอร์ต": "range rover sport",
    "เรนจ์โรเวอร์": "range rover", "เรนจ์ โรเวอร์": "range rover", "เรนโรเวอร์": "range rover",
    "ดีเฟนเดอร์": "defender", "เวลาร์": "velar",
    # models we do not have (old or not sold here), so questions about them are still about cars
    "วีออส": "vios", "แจ๊ส": "jazz", "แจ๊ซ": "jazz", "บริโอ้": "brio", "มาร์ช": "march", "ซิลฟี่": "sylphy",
    "เฟอร์รารี่": "ferrari", "ลัมโบ": "lamborghini", "เชฟโรเลต": "chevrolet", "เชฟโรเล็ต": "chevrolet", "เชฟ โคโลราโด": "chevrolet colorado",
    "วินฟาสต์": "vinfast", "เสี่ยวหมี่": "xiaomi", "โปรตอน": "proton", "โฟล์ค": "volkswagen", "จากัวร์": "jaguar",
    "เบนท์ลีย์": "bentley", "โรลส์": "rolls-royce", "แม็คลาเรน": "mclaren", "มาเซราติ": "maserati",
    "รีโว่": "revo", "ซุปร้า": "supra", "ซูปร้า": "supra", "วีโก้": "vigo", "อินโนว่า": "innova", "ไฮเอซ": "hiace", "คอมมิวเตอร์": "commuter",
    "ทีน่า": "teana", "จู๊ค": "juke", "แลนเซอร์": "lancer", "โคโลราโด": "colorado", "แคปติว่า": "captiva",
    # models
    "ยาริส": "yaris", "เอทีฟ": "ativ", "เอทิฟ": "ativ", "ซิตี้": "city", "ซิตี": "city",
    "คอโรลล่า": "corolla", "โคโรลล่า": "corolla", "อัลติส": "altis", "ครอส": "cross",
    "แคมรี่": "camry", "คัมรี่": "camry", "ฟอร์จูนเนอร์": "fortuner", "เลเจนเดอร์": "legender",
    "ไฮลักซ์": "hilux", "ทราโว่": "travo", "ไฮลักซ์แชมป์": "hilux champ", "ไฮลักซ์ แชมป์": "hilux champ", "อัลพาร์ด": "alphard", "เวลไฟร์": "vellfire",
    "ซีวิค": "civic", "ซีวิก": "civic", "แอคคอร์ด": "accord", "เอชอาร์วี": "hr-v", "ซีอาร์วี": "cr-v",
    "บีอาร์วี": "br-v", "ดับบลิวอาร์วี": "wr-v", "สเต็ปวากอน": "step wgn",
    "ดีแม็กซ์": "d-max", "ดีแมคซ์": "d-max", "ดีแม็คซ์": "d-max", "ดีแมกซ์": "d-max", "ดีแม็ก": "d-max", "ดีแมก": "d-max",
    "มิวเอ็กซ์": "mu-x", "มิว-เอ็กซ์": "mu-x", "มิว เอ็กซ์": "mu-x",
    "เอ็กซ์แพนเดอร์": "xpander", "เอ็กแพนเดอร์": "xpander", "ไทรทัน": "triton", "ปาเจโร่": "pajero",
    "แอททราจ": "attrage", "แอทราจ": "attrage", "มิราจ": "mirage", "เอ็กซ์ฟอร์ซ": "xforce",
    "อัลเมร่า": "almera", "คิกส์": "kicks", "เทอร์ร่า": "terra", "นาวาร่า": "navara", "เซเรน่า": "serena",
    "เอ็กซ์เทรล": "x-trail", "สวิฟท์": "swift", "สวิฟ": "swift", "จิมนี่": "jimny", "ฟรองซ์": "fronx",
    "ดอลฟิน": "dolphin", "ซีไลออน": "sealion", "ซีลไลออน": "sealion", "ซีล": "seal",
    "แอตโต้": "atto", "อัตโต้": "atto", "แอตโตะ": "atto", "เรนเจอร์": "ranger", "แร็พเตอร์": "raptor",
    "เอเวอเรสต์": "everest", "มัสแตง": "mustang", "จูเลี่ยน": "jolion", "โจเลียน": "jolion",
    "ไอออนิค": "ioniq", "ครีต้า": "creta", "สตาร์เกเซอร์": "stargazer", "สตาเรีย": "staria",
    "ซานตาเฟ": "santa fe", "คาร์นิวัล": "carnival", "โซเรนโต้": "sorento",
    "โมเดลวาย": "model y", "โมเดลทรี": "model 3", "โมเดล": "model",
    "เอ็กซ์เตนเดอร์": "extender", "ไซเบอร์สเตอร์": "cyberster", "ทิกโก้": "tiggo", "ฟอเรสเตอร์": "forester",
    "พานาเมร่า": "panamera", "พานาเมรา": "panamera", "คาเยนน์": "cayenne", "คาเยน": "cayenne",
    "แพนาเมร่า": "panamera", "เมกะแค็บ": "mega cab", "เมกาแค็บ": "mega cab", "คิงแค็บ": "king cab", "โอเพนแค็บ": "open cab",
    "ครอสเทรค": "crosstrek", "เอาท์แลนเดอร์": "outlander",
    # names the same car goes by in other markets
    "ซีกัลล์": "seagull", "ซีกัล": "seagull", "ซีกอล": "seagull", "เซิร์ฟ": "surf",
}
# Thai words that start with an alias but mean something else: เกียร์ (gear), มินิแวน (minivan)
_NOT_BEFORE = {"เกีย": r"(?!ร)", "มินิ": r"(?!แวน|มอล|มัม|บาร์)", "ซีล": r"(?!ด|ยาง|ประตู|กระจก|ซิลิ|ขอบ)",
               "แจ๊ส": r"(?!บาร์|ซ)", "แจ๊ซ": r"(?!บาร์)", "โฟล์ค": r"(?!ซอง)", "แทงค์": r"(?!น้ำ)",
               "มาร์ช": r"(?!ชิ่ง|ช)", "ครอส": r"(?!ฟิต|เวิร์ด)"}
# words before an alias that make it not a car: เพลงแจ๊ส (jazz music), ยางซีล
_NOT_AFTER = {"แจ๊ส": ("เพลง", "ดนตรี", "วง"), "แจ๊ซ": ("เพลง", "ดนตรี", "วง"), "ซีล": ("ยาง", "เปลี่ยน")}
_ALIAS_KEYS = sorted(TH_ALIASES, key=len, reverse=True)


# brand names that are also everyday words: "smart tv", "lotus's" (the supermarket). They count as the car brand
# only next to one of its models or the word "รถ"
_WORD_BRANDS = {
    "smart": r"(?:(?<=รถ)|(?<=รถ )|(?<=ยี่ห้อ )|(?<=แบรนด์ ))smart(?![a-z'])(?!\s*(?:tv|phone|key|watch|cab|home))|(?<![a-z])smart(?=\s*#[135](?!\d))",
    "lotus": r"(?:(?<=รถ)|(?<=รถ )|(?<=ยี่ห้อ )|(?<=แบรนด์ ))lotus(?![a-z'’])|(?<![a-z])lotus(?=\s+(?:emeya|eletre|emira|evija|elise|exige|evora)\b)",
}


def brand_pattern(brand):
    """Regex text that finds `brand` (lower case) in a normalized message."""
    return "(?:%s)" % _WORD_BRANDS.get(brand, r"(?<![a-z])" + re.escape(brand) + r"(?![a-z])")


def normalize(text):
    """Lower-case text with Thai car names replaced by their English names (padded with spaces)."""
    t = re.sub(r"[   ]+", " ", (text or "")).lower()
    for k in _ALIAS_KEYS:
        if k in t:
            before = "".join("(?<!%s)" % w for w in _NOT_AFTER.get(k, ()))
            t = re.sub(before + re.escape(k) + _NOT_BEFORE.get(k, ""), " %s " % TH_ALIASES[k], t)
    # "cx 5" / "cx5" -> "cx-5", "hrv" -> "hr-v"
    t = re.sub(r"\bcx\s?-?\s?(\d0?)\b", r"cx-\1", t)
    t = re.sub(r"\b(hr|cr|br|wr)\s?v\b", r"\1-v", t)
    t = re.sub(r"\bd\s?max\b", "d-max", t)
    # Land Rover: "velar" -> "range rover velar"; Evoque / Discovery are not sold new here, so keep them apart from
    # the Range Rover we have; "range rover มีรุ่นไหน" asks for the whole brand
    t = re.sub(r"(?<!range rover )\bvelar\b", "range rover velar", t)
    t = re.sub(r"(?:\b(?:land|range) rover\s+)*\bevoque\b", "land rover evoque", t)
    t = re.sub(r"\brange rover(?=\s*(?:มี\s*)?(?:กี่\s*)?(?:รุ่นไหน|รุ่นอะไร|กี่รุ่น|รุ่นบ้าง|อะไรบ้าง))", "land rover", t)
    t = re.sub(r"\b(defender\s*110)\s*(?:รุ่น|ตัว)?\s*ดีเซล", r"\1 diesel", t)
    t = re.sub(r"\b(?:windows|microsoft)\s+defender\b", " ", t)
    t = re.sub(r"\bmu\s?x\b", "mu-x", t)
    # "mx5" / "miata" -> "mx-5" (we have the Mazda MX-5), bare "supra" -> "gr supra" (the old A80/MK4 stays outside)
    t = re.sub(r"\bmx\s?-?\s?5\b|\bmiata\b", "mx-5", t)
    t = re.sub(r"(?<!gr )(?<!gr)\bsupra\b(?!\s*-?\s*(?:mk\s?[1-4]|a[4-8]0|jza|jzx|ma\d))", "gr supra", t)
    t = re.sub(r"\bsupra\s*-?\s*(?:mk\s?5|a90)\b", "supra", t)
    # "gr 86" / "toyota 86" / "86 ดีไหม" -> the GR86 we have (gt86/ft86 and ae86 stay outside)
    t = re.sub(r"\bgr\s?-?\s?86\b|^\s*86\b", " gr86", t)
    t = re.sub(r"\btoyota\s+86\b", "toyota gr86", t)
    # "smart 1" / "smart hashtag 1" -> the Smart #1 we have ("smart 5g" is not a car)
    t = re.sub(r"\bsmart\s*(?:#|hashtag|แฮชแท็ก)?\s*([135])(?![\da-z])(?!\s*(?:ที่|คน|แสน|ล้าน|ปี|ดาว|บาท|ประตู|กม|km|นิ้ว|เครื่อง))", r"smart #\1", t)
    t = re.sub(r"\btank\s*500\s*(?:รุ่น)?\s*ดีเซล", "tank 500 diesel", t)
    t = re.sub(r"\brs\s?5\b(?!\s*(?:sportback|avant|coupe))", "rs 5 sportback", t)
    t = re.sub(r"\bx5\s*50e\b", "x5 xdrive50e", t)
    # "benz" alone is our brand Mercedes-Benz
    t = re.sub(r"\bmercedes\s*-?\s*benz\b|\bmercedes\b|\bbenz\b", "mercedes-benz", t)
    for pat, repl in _SAME_CAR:
        t = pat.sub(repl, t)
    return re.sub(r"[ \t]+", " ", t).strip()


# the same car sold here under another name: BYD Seagull (China) / Dolphin Surf / Dolphin Mini is the BYD Atto 1 in Thailand
_SAME_CAR = [
    (re.compile(r"(?:\bbyd\s+)?\b(?:seagull|dolphin\s*-?\s*(?:mini|surf))\b"), "byd atto 1"),
]
SAME_CAR_NOTES = [
    (re.compile(r"seagull|dolphin\s*-?\s*(?:mini|surf)|ซีกัล|ซีกอล|ดอลฟิน\s*(?:มินิ|เซิร์ฟ)", re.I),
     "ผู้ใช้เรียกรถด้วยชื่อตลาดอื่น: BYD Seagull / Dolphin Surf / Dolphin Mini คือรถรุ่นเดียวกับ BYD Atto 1 ที่ขายในไทย "
     "ประโยคแรกให้บอกว่า 'Seagull ในไทยขายในชื่อ BYD Atto 1' แล้วตอบด้วยข้อมูล BYD Atto 1 ด้านบน "
     "ห้ามบอกว่ารุ่นนี้ไม่มีในฐานข้อมูล และห้ามใส่ชื่อนี้ใน outside_cars"),
]


def same_car_notes(text):
    """Notes for the LLM when the user named a car by its name in another market."""
    return [note for pat, note in SAME_CAR_NOTES if pat.search(text or "")]


# makes and models that are cars but are not in our data (the chat should still talk about them)
OTHER_CAR_RE = re.compile(
    r"\b(?:ferrari|lamborghini|bugatti|maserati|bentley|rolls-royce|mclaren|aston martin|alfa romeo|fiat|"
    r"chevrolet|cadillac|dodge|rivian|lucid|nio|li auto|xiaomi|aito|vinfast|proton|perodua|jaguar|citro[eë]n|"
    r"renault|skoda|cupra|opel|polestar|smart #?\d|genesis|infiniti|acura|lynk|volkswagen|vw|"
    r"vios|jazz|brio|march|sylphy|juke|ciaz|celerio|lancer|colorado|captiva|trailblazer|su7|yu7|"
    r"hilux revo|revo|vigo|commuter|hiace|teana)\b"
)


# well-known old, sports and foreign models the user may type with no brand ("รู้จัก rx7 มั้ย"):
# (pattern on normalize()d text, the name we show and search for). None of these is in our data.
CLASSIC_MODELS = [
    (r"\brx\s?-?\s?7\b|อาร์เอ็กซ์\s*(?:7|เซเว่น)", "Mazda RX-7"),
    (r"\brx\s?-?\s?8\b|อาร์เอ็กซ์\s*(?:8|เอท)", "Mazda RX-8"),
    (r"\brx\s?-?\s?3\b", "Mazda RX-3"),
    (r"\bae\s?-?\s?86\b|เออี\s*86|\b(?:sprinter\s+trueno|corolla\s+levin)\b|เทรโน่|ทรูโน่", "Toyota AE86 (Corolla Levin/Sprinter Trueno)"),
    (r"\b(?:gt|ft)\s?-?\s?86\b", "Toyota {M}"),
    (r"\bs\s?-?\s?2000\b", "Honda S2000"),
    (r"\bs\s?-?\s?660\b", "Honda S660"),
    (r"\bnsx\b", "Honda NSX"),
    (r"\bcr\s?-?\s?x\b", "Honda CR-X"),
    (r"\bcivic\s*(?:eg|ek|es|fd|fb|dimension|ไดเมนชั่น)\b|\bcivic\s*(?:ตาโต|เตารีด|นางฟ้า)", "Honda {M}"),
    (r"\bjazz\s*gk\b|\bjazz\s*ge\b", "Honda {M}"),
    (r"\bnissan\s+skyline\b|\bskyline\s*(?:gt\s?-?\s?r|gts|r3[2-4])\b|\br3[2-4]\b|สกายไลน์\s*(?:gt|จีที|r3)", "Nissan Skyline GT-R"),
    (r"\bgt\s?-?\s?r\b|\br35\b|จีทีอาร์", "Nissan GT-R"),
    (r"\b(?:silvia|s1[345])\b|ซิลเวีย", "Nissan Silvia"),
    (r"\b(?:180|200|240)\s?sx\b", "Nissan 180SX/240SX"),
    (r"\b(?:300\s?zx|350\s?z|370\s?z|fairlady)\b|แฟร์เลดี้", "Nissan Fairlady Z"),
    (r"\bcefiro\b|เซฟิโร่", "Nissan Cefiro"),
    (r"\bsupra\s*-?\s*(?:mk\s?[1-4]|a[4-8]0|jza\d*)\b", "Toyota {M}"),
    (r"\bcelica\b|เซลิก้า", "Toyota Celica"),
    (r"\bmr\s?-?\s?(?:2|s)\b", "Toyota MR2"),
    (r"\blancer\s*evo(?:lution)?\b|\bevo\s*(?:[1-9]|x|ix|viii|vii|vi|iv|v|iii|ii)\b|อีโว\s*\d", "Mitsubishi Lancer Evolution"),
    (r"\bimpreza\b|\bwrx\s*sti\b|อิมเพรสซ่า", "Subaru Impreza WRX STI"),
    (r"\bcorvette\b", "Chevrolet Corvette"),
    (r"\bcamaro\b", "Chevrolet Camaro"),
    (r"\bdodge\s+(?:challenger|charger|viper)\b|\bviper\b", "Dodge {M}"),
    (r"\bbeetle\b|เต่าโฟล์ค", "Volkswagen Beetle"),
    (r"\bgolf\s*(?:gti|r|mk\s?\d)\b", "Volkswagen {M}"),
    (r"\b(?:w124|w123|w140|190e)\b", "Mercedes-Benz {M}"),
    (r"\be(?:30|36|46|90|92)\b", "BMW {M}"),
    (r"\blotus\s+(?:elise|exige|emira|evora|eletre|emeya)\b", "{M}"),
    (r"\b(?:delorean)\b", "DeLorean DMC-12"),
]
CLASSIC_MODELS = [(re.compile(p), n) for p, n in CLASSIC_MODELS]


def classic_names(norm_text):
    """Names from CLASSIC_MODELS the (normalized) text mentions, in order, no repeats."""
    out = []
    for pat, name in CLASSIC_MODELS:
        m = pat.search(norm_text or "")
        if not m:
            continue
        if "{M}" in name:  # keep the generation the user typed: "Toyota Supra MK4", "BMW E46"
            words = m.group(0).split()
            name = name.replace("{M}", " ".join(w.upper() if any(ch.isdigit() for ch in w) or len(w) <= 3 else w.capitalize()
                                                 for w in words)).strip()
        if name not in out:
            out.append(name)
    if "Nissan Skyline GT-R" in out and "Nissan GT-R" in out:
        out.remove("Nissan GT-R")
    return out


# a car-like model code with no brand: rx7, s2000, 350z, w124, r34. Not phones, consoles, games or diseases.
_CODE_RE = re.compile(r"(?<![a-z0-9])(?:[a-z]{1,4}\s?-?\s?\d{1,4}[a-z]{0,2}|\d{3}\s?(?:z|zx|sx))(?![a-z0-9])")
_NOT_CAR_CODE = re.compile(
    r"\b(?:ps\s?\d|xbox|switch|nintendo|iphone|ipad|ipod|macbook|galaxy|samsung|pixel|xiaomi\s*(?:\d|redmi|mi)|redmi|oppo|vivo|"
    r"huawei|realme|rtx|gtx|rx\s?\d{3,4}|ryzen|intel|core\s?i\d|windows|covid|sars|h\dn\d|pm\s?2\.?5|mp[34]|"
    r"gta|gt\s?7|fifa|fc\s?\d|pubg|dota|valorant|airpods|watch|tv|ram|ssd|usb|hdmi|wifi|[345]g|4k|8k|bts|mrt|arl|"
    r"nct|exo|got7|twice|airbus|boeing|a3[2-8]0|co2|gopro|hero|nikon|canon|sony|fuji(?:film)?|lumix|leica|dji|"
    r"กระดาษ|เครื่องบิน|เที่ยวบิน|flight|ตึก|อาคาร|ห้อง|ชั้น|วงเกาหลี|ศิลปิน|กล้อง(?!หน้ารถ|ถอย|รอบคัน)|"
    r"vitamin|วิตามิน|spf|ครีม|ปืน|ak\s?-?47|m16|ff\s?\d+|final fantasy|เกม|game|"
    # car parts and tech: "ยาง r16", "เกียร์ dct 7 สปีด", "ชาร์จ ac 7kw", "แบต ns60", "obd2", "หลอด h4" are car
    # questions, not model names: they go to the normal answer, not the outside-car label
    r"ยาง|ขอบ|ล้อ|แม็ก|เกียร์|สปีด|ชาร์จ|หัวชาร์จ|แบต|หลอด|ไฟหน้า|obd|น้ำมันเครื่อง|ฟิล์ม|กรอง|เบรก|โช้ค|"
    r"kw\b|kwh|ccs|type\s?2|chademo)")


# units and terms, not model names: "ev 500", "euro 5", "200 hp"
_GENERIC_CODE_PREFIX = {"ev", "bev", "hev", "phev", "km", "kwh", "kw", "hp", "ps", "cc", "nm", "rpm", "kg", "mm", "cm", "suv",
                        "mpv", "ppv", "abs", "ncap", "euro", "gen", "ver", "v", "no", "x", "th", "st", "nd", "rd", "q", "step",
                        "level", "lv", "type", "top", "vat", "e", "b", "rm", "a", "co", "ml", "mg", "g", "m", "l",
                        "w", "mah", "gb", "tb", "hz", "pm", "ep", "ss", "season", "part", "vol", "ch", "r", "at", "mt", "cvt",
                        "dct", "ac", "dc", "ns", "h", "d", "spf", "tg", "fd", "iso"}


def is_our_model_code(code, cars):
    """'c220' / 'cla 250' typed without spaces or suffix: the start of one of our models ('C 220 d', 'CLA 250+ EV')."""
    k = re.sub(r"[\s\-]+", "", (code or "").lower())
    if len(k) < 3 or not re.search(r"\d", k):
        return False
    for c in cars:
        brand = (c.get("brand") or "").lower()
        name = (c.get("name") or "").lower()
        for txt in (c.get("model") or "", name[len(brand):] if name.startswith(brand) else name):
            if re.match(re.escape(k), re.sub(r"[\s\-]+", "", txt.lower().strip())):
                return True
    return False


def car_code(text):
    """'รู้จัก rx7 มั้ย' -> 'rx7': a brandless token shaped like a car model code, '' if none or not a car."""
    low = (text or "").lower()
    if _NOT_CAR_CODE.search(low):
        return ""
    for m in _CODE_RE.finditer(low):
        letters = re.match(r"[a-z]*", m.group(0)).group(0)
        if letters not in _GENERIC_CODE_PREFIX:
            return m.group(0).strip()
    return ""


def names_other_car(norm_text):
    return bool(OTHER_CAR_RE.search(norm_text or "")) or bool(classic_names(norm_text))


MODEL_BRAND = {"vios": "Toyota", "revo": "Toyota", "hilux revo": "Toyota", "vigo": "Toyota", "commuter": "Toyota",
               "hiace": "Toyota", "jazz": "Honda", "brio": "Honda", "march": "Nissan", "sylphy": "Nissan",
               "juke": "Nissan", "teana": "Nissan", "ciaz": "Suzuki", "celerio": "Suzuki", "lancer": "Mitsubishi",
           "colorado": "Chevrolet", "captiva": "Chevrolet",
               "trailblazer": "Chevrolet", "su7": "Xiaomi", "yu7": "Xiaomi"}


def other_car_name(text):
    """'Ferrari 296 ดีไหม' -> 'Ferrari 296': the make/model words around the match, for search links."""
    norm = normalize(text)
    m = OTHER_CAR_RE.search(norm)
    if not m:
        return ""
    tail = re.match(r"[ \-]*([a-z0-9][a-z0-9\-\.]*)", norm[m.end():])
    name = m.group(0) + (" " + tail.group(1) if tail else "")
    brand = MODEL_BRAND.get(m.group(0))
    if brand and brand.lower() not in norm:
        name = brand + " " + name
    return " ".join(w.upper() if len(w) <= 3 and any(ch.isdigit() for ch in w) else w.capitalize() for w in name.split())


# a request for a list of cars, as opposed to a knowledge question about cars in general
LIST_CUE = re.compile(
    r"มีรุ่นไหน|มีอะไรบ้าง|มีคันไหน|มีตัวไหน|รุ่นไหนบ้าง|รุ่นไหนดี|คันไหนดี|ตัวไหนดี|อะไรดี|แนะนำ|"
    r"ควรเอารถ|ควรซื้อรถ|ควรใช้รถ|รถอะไร|เอารถ|อยากได้|หารถ|มองหา|ช่วยเลือก|ตัวเลือก|ไม่เกิน|ราคาประมาณ|งบ"
)
KNOWLEDGE_CUE = re.compile(r"ต่างกัน|ยังไง|อย่างไร|คืออะไร|ดีกว่า|ข้อดี|ข้อเสีย|กี่ปี|ไหมครับ$|ไหม$|มั้ย$|เสื่อม|ทำไม")
BODY_WORDS = [
    ("hatchback", r"แฮทช์|แฮทช|แฮช|hatch"),
    ("mpv", r"\bmpv\b|รถตู้|มินิแวน|minivan|\bvan\b"),
    ("ppv", r"\bppv\b"),
    ("pickup", r"กระบะ|pickup|ปิคอัพ|ปิกอัพ"),
    ("sedan", r"เก๋ง|ซีดาน|sedan"),
    ("suv", r"\bsuv\b|เอสยูวี|ครอสโอเวอร์"),
    ("coupe", r"คูเป้|coupe|สปอร์ต 2 ประตู|เปิดประทุน"),
]
FUEL_WORDS = [
    ("diesel", r"ดีเซล|diesel"),
    ("hybrid", r"ไฮบริด|hybrid|\bhev\b|\bphev\b|e:hev|e-power|อีพาวเวอร์"),
    ("ev", r"\bev\b|\bbev\b|ไฟฟ้า(?:ล้วน)?|รถไฟฟ้า"),
    ("petrol", r"เบนซิน|แก๊สโซฮอล์|ใช้น้ำมัน(?!ดีเซล)|รถน้ำมัน"),
]


def parse_budget(text):
    from app.chat import parse_budget as pb
    b = pb(text)
    if not b and re.search(r"งบ\s*(?:ประมาณ|ราว ?ๆ?)?\s*ล้าน", text or ""):
        b = 1000000  # "งบล้าน", "งบล้านนึง"
    return b


def parse_filters(text):
    """Hard filters a browse question states in words. Empty dict when it states none."""
    low = (text or "").lower()
    f = {}
    bodies = [b for b, rx in BODY_WORDS if re.search(rx, low)]
    if bodies:
        f["body"] = bodies
    fuels = [x for x, rx in FUEL_WORDS if re.search(rx, low)]
    if "hybrid" in fuels and "ev" in fuels and not re.search(r"\bev\b|ไฟฟ้าล้วน", low):
        fuels.remove("ev")  # "ไฮบริด" questions often say "ไฟฟ้า" for the electric motor
    if fuels:
        f["fuel"] = fuels
    # "7 ที่นั่ง", "พา 7 คน" set seats; "ลูก 2 คน" does not
    m = re.search(r"(\d{1,2})\s*ที่(?:นั่ง)?(?![ก-๙])|(\d{1,2})\s*ที่นั่ง", low) or \
        re.search(r"(?:พา|นั่ง|ขน|บรรทุก|ทั้งหมด|รวม)[^\d]{0,8}(\d{1,2})\s*คน", low)
    n = int(next(g for g in m.groups() if g)) if m else 0
    if 4 <= n <= 15:
        f["seats_min"] = n
    elif re.search(r"ครอบครัวใหญ่|คนเยอะ|หลายคน|พ่อแม่.*ลูก.*|ทั้งบ้าน", low):
        f["seats_min"] = 7
    b = parse_budget(text)
    if b:
        f["budget"] = b
    if re.search(r"น้ำท่วม|ลุยน้ำ|ทางลุย|ออฟโรด|off-?road|ลูกรัง|ขึ้นดอย|ขึ้นเขา", low):
        f["high_clearance"] = True
    if re.search(r"4\s*x\s*4|4wd|awd|ขับสี่|ขับเคลื่อนสี่|ขับ 4", low):
        f["awd"] = True
    if re.search(r"จอดง่าย|ซอยแคบ|คันเล็ก|รถเล็ก|ขับในเมือง|ในเมือง", low) and "body" not in f:
        f["compact"] = True
    return f


def is_browse(text, filters):
    """A list question: a filter plus a list cue, or a budget, or a body/seat requirement."""
    if not filters:
        return False
    if LIST_CUE.search(text or ""):
        return True
    if KNOWLEDGE_CUE.search(text or ""):
        return False  # "SUV กับเก๋งต่างกันยังไง" is a question about kinds of car, not a shopping list
    return any(k in filters for k in ("budget", "seats_min", "body", "high_clearance", "awd"))


def browse(cars, f, limit=8):
    """Real cars that pass every filter, nearest the budget first (no budget: cheapest first)."""
    out = []
    b = f.get("budget")
    for c in cars:
        if f.get("body") and c["bodyType"] not in f["body"]:
            continue
        if f.get("fuel") and c["fuelType"] not in f["fuel"]:
            continue
        if f.get("seats_min") and (c.get("seats") or 0) < f["seats_min"]:
            continue
        if b and c["price"] > b:  # the user's budget as they said it, no silent margin
            continue
        if f.get("high_clearance"):
            gc = c.get("ground_clearance_mm") or 0
            awd = str(c.get("drivetrain") or "").upper() in ("AWD", "4WD", "4X4")
            if gc < 200 and not awd:
                continue
        if f.get("awd") and str(c.get("drivetrain") or "").upper() not in ("AWD", "4WD"):
            continue
        if f.get("compact") and (c.get("length_mm") or 9999) > 4400:
            continue
        out.append(c)
    # 2-3 seat work trucks only come first when the user asked for a pickup or a seat count
    small_last = not f.get("body") and not f.get("seats_min")
    tiny = lambda c: small_last and (c.get("seats") or 5) < 4
    if b:
        out.sort(key=lambda c: (tiny(c), abs(c["price"] - b * 0.9), c["price"]))
    else:
        out.sort(key=lambda c: (tiny(c), c["price"]))
    if not f.get("body") and len(out) > limit:
        # no body asked for: at most 2 of each body type, so "บ้านน้ำท่วม" is not 6 cheap pickups
        seen, mixed = {}, []
        for c in out:
            if seen.get(c["bodyType"], 0) < 2:
                mixed.append(c)
                seen[c["bodyType"]] = seen.get(c["bodyType"], 0) + 1
        out = mixed
    return out[:limit]


def describe(f):
    """Thai words for the filters, so the model can say what it searched for."""
    th = {"hatchback": "แฮทช์แบ็ก", "mpv": "MPV/รถตู้", "ppv": "PPV", "pickup": "กระบะ", "sedan": "เก๋ง",
          "suv": "SUV", "coupe": "คูเป้", "diesel": "ดีเซล", "hybrid": "ไฮบริด", "ev": "ไฟฟ้า", "petrol": "เบนซิน"}
    parts = [th[x] for x in f.get("body", []) + f.get("fuel", [])]
    if f.get("seats_min"):
        parts.append("%d ที่นั่งขึ้นไป" % f["seats_min"])
    if f.get("budget"):
        parts.append("ราคาไม่เกิน %s บาท" % format(int(f["budget"]), ","))
    if f.get("high_clearance"):
        parts.append("ใต้ท้องสูง 200 มม.ขึ้นไปหรือขับสี่")
    if f.get("awd"):
        parts.append("ขับสี่ล้อ (AWD/4WD)")
    if f.get("compact"):
        parts.append("ยาวไม่เกิน 4.4 ม.")
    return " · ".join(parts)


GENERIC_AFTER_BRAND = {"ev", "รุ่น", "ใหม่", "new", "ราคา", "ดี", "ไหม", "มั้ย", "the", "car", "cars", "รถ", "suv", "hybrid",
                       "hev", "phev", "ไฟฟ้า", "ไฮบริด", "ดีเซล", "กับ", "vs", "and", "or", "ของ", "4x4", "awd", "4wd"}


def outside_names(text, cars):
    """Brand + model words the user typed that match no car of that brand in our data:
    'BYD Seagull' -> ['BYD Seagull'], 'Toyota Vios' -> ['Toyota Vios']. Brands we have only."""
    norm = normalize(text)
    out = []
    by_brand = {}
    for c in cars:
        by_brand.setdefault((c.get("brand") or "").lower(), []).append(c)
    classics = classic_names(norm)
    out.extend(classics)
    for brand, group in by_brand.items():
        if len(brand) < 2:
            continue
        for m in re.finditer(brand_pattern(brand) + r"\s*([a-z0-9][a-z0-9\-\.:+]*(?:\s+[a-z0-9][a-z0-9\-\.:+]*)?)", norm):
            words = m.group(1).split()
            if not words or words[0] in GENERIC_AFTER_BRAND:
                continue
            if any(pat.search(" ".join(words)) for pat, _ in CLASSIC_MODELS):
                continue  # "nissan gtr" is already named "Nissan GT-R" above
            if words[0].isdigit() and re.match(r"\s*(?:ที่|คน|แสน|ล้าน|ปี|ดาว|บาท|ประตู|กม|km)", norm[m.start(1) + len(words[0]):]):
                continue  # "โตโยต้า 7 ที่นั่ง" is a seat count, not a model
            models = " | ".join(((c.get("model") or "") + " " + c["name"]).lower() for c in group)
            if re.search(r"(?<![a-z0-9])" + re.escape(words[0]) + r"(?![a-z0-9])", models):
                continue  # a model we have
            if is_our_model_code(words[0], group):
                continue  # "benz c220" is our "C 220 d"
            label = group[0]["brand"] + " " + " ".join(w for w in words if w not in GENERIC_AFTER_BRAND)
            out.append(" ".join(x.upper() if any(ch.isdigit() for ch in x) and len(x) <= 4 else x.capitalize() if i else x
                                for i, x in enumerate(label.split())))
    other = other_car_name(text)
    if other and any(w in c.lower() for c in classics for w in other.lower().split()[1:]):
        other = ""  # "vw golf gti" is already "Volkswagen Golf GTI"
    if other and not any(other.lower() in o.lower() or o.lower() in other.lower() for o in out):
        out.append(other)
    return out[:2]
