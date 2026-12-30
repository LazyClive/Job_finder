"""M2 归一化：公司/岗位/城市去重键、JD 指纹、薪资解析。"""
import re

from . import utils


def nfkc(text):
    """全角转半角 + 小写。"""
    out = []
    for ch in str(text or ""):
        code = ord(ch)
        if 0xFF01 <= code <= 0xFF5E:
            out.append(chr(code - 0xFEE0))
        elif code == 0x3000:
            out.append(" ")
        else:
            out.append(ch)
    return "".join(out).lower()


def strip_brackets(text):
    text = str(text or "")
    prev = None
    while prev != text:
        prev = text
        text = re.sub(r"[\(（\[\【{｛][^\)）\]\】}｝]*[\)）\]\】}｝]?", "", text)
    return text


def only_words(text):
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]+", "", nfkc(text))


COMPANY_SUFIX = [
    "有限责任公司", "股份有限公司", "集团有限公司", "有限公司", "股份公司", "集团", "公司",
    "limited", "coltd", "ltd", "inc", "corp",
]


def norm_company(name):
    s = only_words(strip_brackets(nfkc(name)))
    for suf in COMPANY_SUFIX:
        if s.endswith(suf) and len(s) > len(suf):
            s = s[:-len(suf)]
    return s


def norm_title(title):
    s = only_words(strip_brackets(nfkc(title)))
    return s


def norm_city(city):
    s = only_words(city)
    if s.endswith("市") and len(s) > 2:
        s = s[:-1]
    return s


def make_dedup_key(company, title, city):
    return "{0}|{1}|{2}".format(norm_company(company), norm_title(title), norm_city(city))


def make_jd_hash(jd_text):
    compact = re.sub(r"\s+", " ", nfkc(jd_text)).strip()
    return utils.sha256(compact)


def make_text_hash(text):
    return utils.sha256(re.sub(r"\s+", " ", nfkc(text)).strip())


_MUT = {"k": 1000, "千": 1000, "w": 10000, "万": 10000}


def parse_salary(text):
    """返回月薪 (min_yuan, max_yuan)；无法判断返回 None。"""
    s = nfkc(text).replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(k|千|w|万)?\s*[-~—–到至]\s*(\d+(?:\.\d+)?)\s*(k|千|w|万)?", s)
    if m:
        lo = float(m.group(1))
        hi = float(m.group(3))
        unit_lo = m.group(2) or m.group(4)
        unit_hi = m.group(4) or m.group(2)
        if unit_lo:
            lo *= _MUT.get(unit_lo, 1)
        elif lo < 1000:
            lo *= 1000
        if unit_hi:
            hi *= _MUT.get(unit_hi, 1)
        elif hi < 1000:
            hi *= 1000
        if hi < lo:
            lo, hi = hi, lo
        return (lo, hi)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(k|千|w|万)", s)
    if m:
        v = float(m.group(1)) * _MUT[m.group(2)]
        return (v, v)
    m = re.search(r"(\d{4,})", s)
    if m:
        v = float(m.group(1))
        return (v, v)
    return None


def tokenise(text):
    return [t for t in re.split(r"[\s,，、;；/|]+", nfkc(text)) if t]
