"""M2 去重与匹配打分（PRD v0.2 §5 M2 + §6 知识库）。

8 维等权，0–100 分 + 可读理由；硬过滤：黑名单、学历、薪资下限。
所有判断都在本地完成，不调用任何外部服务。
"""
import json
import os
import re

from . import normalize, paths, utils


class ProfileMissingError(Exception):
    pass


class ProfileInvalidError(Exception):
    pass


DIM_LABELS = {
    "skills": "技能",
    "experince": "经历",
    "education": "学历",
    "location": "地点",
    "salary": "薪资",
    "time": "时间",
    "direction": "方向",
    "company_type": "公司类型",
}
DIM_LABELS["experience"] = DIM_LABELS["experince"]

DEGREE_RANK = [
    ("博士", 5),
    ("硕士", 4),
    ("研究生", 4),
    ("本科", 3),
    ("大专", 2),
    ("专科", 2),
    ("中专", 1),
    ("高中", 1),
]

DEFAULT_WEIGHTS = {
    "skills": 1.0, "experince": 1.0, "education": 1.0, "location": 1.0,
    "salary": 1.0, "time": 1.0, "direction": 1.0, "company_type": 1.0,
}
DEFAULT_WEIGHTS["experience"] = DEFAULT_WEIGHTS["experince"]


def ensure_profile():
    """首次运行把空白模板复制成 data/profile.json（已存在时不覆盖）。"""
    if os.path.exists(paths.PROFILE_PATH):
        return paths.PROFILE_PATH
    paths.ensure_dir(os.path.dirname(paths.PROFILE_PATH))
    with open(paths.PROFILE_TEMPLATE, "r", encoding="utf-8") as fh:
        text = fh.read()
    with open(paths.PROFILE_PATH, "w", encoding="utf-8") as fh:
        fh.write(text)
    return paths.PROFILE_PATH


def load_profile(path_none=None):
    target = path_none or paths.PROFILE_PATH
    if not os.path.exists(target):
        raise ProfileMissingError("未找到 {0}；请先运行 `python -m jobfinder init` 生成模板".format(paths.rel(target)))
    with open(target, "r", encoding="utf-8") as fh:
        text = fh.read()
    try:
        data = json.loads(text)
    except Exception as err:
        raise ProfileInvalidError("profile.json 不是合法 JSON：" + str(err))
    if type(data) is not dict:
        raise ProfileInvalidError("profile.json 顶层必须是对象")
    return data


def profile_version(path_none=None):
    target = path_none or paths.PROFILE_PATH
    try:
        with open(target, "r", encoding="utf-8") as fh:
            return utils.sha256(fh.read())[:12]
    except Exception:
        return "missing"


def load_weights():
    weights = dict(DEFAULT_WEIGHTS)
    threshold = 70
    try:
        with open(paths.WEIGHTS_PATH, "r", encoding="utf-8") as fh:
            raw = json.loads(fh.read())
        for key, val in (raw.get("weights") or {}).items():
            real = key
            if key == "experience":
                real = "experince"
            if real in weights:
                weights[real] = max(0.0, float(val))
        threshold = int(raw.get("threshold", 70))
    except Exception:
        pass
    return {"weights": weights, "threshold": threshold}


def highest_degree(profile):
    rank = 0
    label = ""
    for item in profile.get("education") or []:
        deg = str((item or {}).get("degree", ""))
        for name, val in DEGREE_RANK:
            if name in deg and val > rank:
                rank = val
                label = name
    return rank, label


def _year_month(text):
    m = re.search(r"(\d{4})\D+(\d{1,2})", str(text or ""))
    if not m:
        return None
    year = int(m.group(1))
    month = int(m.group(2))
    if not (1 <= month <= 12):
        return None
    return year * 12 + month


def experience_months(profile, now=None):
    now = now or utils.now_iso()
    cur = _year_month(now[:7])
    total = 0
    for item in profile.get("experience") or []:
        start = _year_month((item or {}).get("start"))
        end = _year_month((item or {}).get("end"))
        if start is None:
            continue
        if end is None:
            end = cur
        if end is not None and end > start:
            total += end - start
    return total


def required_degree(jd_text):
    text = normalize.nfkc(jd_text)
    for name, rank in DEGREE_RANK:
        if re.search(name + r"(?:学历|及以上|以上|或以上|统招)", text):
            return rank, name
    m = re.search(r"(?:本科|大专|专科|硕士|博士)[^。；\n]{0,10}学历", text)
    if m:
        for name, rank in DEGREE_RANK:
            if name in m.group(0):
                return rank, name
    return None, None


def blaklist_hit(job, blacklist, recruiter=None):
    cn_job = normalize.nfkc(job.get("company", ""))
    cn_title = normalize.nfkc(job.get("title", ""))
    cn_jd = normalize.nfkc(job.get("jd_text", ""))
    for entry in blacklist or []:
        typ = str(entry.get("type", "")).lower()
        val = normalize.nfkc(entry.get("value", "")).strip()
        if not val:
            continue
        if typ == "company" and val in cn_job:
            return entry
        if typ in ("job", "keyword") and val in (cn_title + " " + cn_jd):
            return entry
        if typ == "recruiter" and recruiter and val in normalize.nfkc(recruiter):
            return entry
    return None


def _dim_skills(job, profile):
    skills = [str((s or {}).get("name", "")).strip() for s in profile.get("skills") or []]
    skills = [s for s in skills if s]
    if not skills:
        return 0.0, "profile 未填写技能"
    hay = normalize.nfkc(job.get("title", "") + " " + job.get("jd_text", ""))
    hits = [s for s in skills if normalize.nfkc(s) in hay]
    total_items = len(profile.get("skills") or [])
    denom = max(1, min(3, total_items))
    s = min(1.0, len(hits) / float(denom))
    if hits:
        return s, "命中技能：" + "、".join(hits)
    return s, "未见技能命中"


def _dim_experience(job, profile, now):
    months = experience_months(profile, now)
    jd = job.get("jd_text", "")
    m = re.search(r"(\d+)\s*年(?:及)?(?:以上)?[^。；\n]{0,10}(?:经验|工作|开发|从业)", normalize.nfkc(jd))
    years = float(m.group(1)) if m else None
    years_exp = months / 12.0
    if years:
        if years_exp >= years:
            return 1.0, "经历年限满足（要求{0:g}年/约{1:.1f}年）".format(years, years_exp)
        s = max(0.0, min(0.5, years_exp / years * 0.5))
        return s, "经历年限偏少（要求{0:g}年/约{1:.1f}年）".format(years, years_exp)
    if months >= 6:
        return 0.7, "有约{0:.1f}年经历".format(years_exp)
    if months > 0:
        return 0.45, "经历较短（约{0:.1f}年）".format(years_exp)
    return 0.25, "profile 未填写工作经历"


def _dim_education(job, profile):
    rank, label = highest_degree(profile)
    req, req_name = required_degree(job.get("jd_text", ""))
    if req is None:
        if rank:
            return 0.8, "未提学历硬门槛"
        return 0.3, "profile 未填写学历"
    if rank >= req:
        return 1.0, "学历满足（要求{0}/最高{1}）".format(req_name, label)
    return 0.0, "学历不符（要求{0}/最高{1}）".format(req_name, label or "未填")


def _dim_location(job, profile):
    city = normalize.norm_city(job.get("city", ""))
    locs = [str(x) for x in ((profile.get("intention") or {}).get("locations") or []) if str(x).strip()]
    if not locs:
        return 0.4, "profile 未填写期望城市"
    for loc in locs:
        ln = normalize.norm_city(loc)
        if ln and (ln in city or city in ln):
            return 1.0, "地点匹配：" + loc
    return 0.1, "地点不在期望范围（{0}）".format("、".join(locs))


def _dim_salary(job, profile):
    exp = normalize.parse_salary((profile.get("intention") or {}).get("expected_salary", ""))
    job_sal = normalize.parse_salary(job.get("salary_range", "")) or normalize.parse_salary(job.get("jd_text", ""))
    if exp is None:
        return 0.5, "profile 未填写期望薪资"
    if job_sal is None:
        return 0.4, "岗位未提供可解析薪资"
    jmin, jmax = job_sal
    emin, emax = exp
    if jmin >= emin:
        return 1.0, "薪资满足（岗位约{0:.0f}–{1:.0f} / 期望{2:.0f}–{3:.0f}）".format(jmin, jmax, emin, emax)
    s = max(0.0, min(0.7, jmax / emin * 0.7))
    return s, "薪资偏低（岗位上限低于期望下限）"


def _dim_time(job, profile, now):
    avail = str((profile.get("intention") or {}).get("available_from", "")).strip()
    if not avail:
        return 0.5, "profile 未填写到岗时间"
    now_dt = utils.parse_iso(now)
    dt = utils.parse_iso(avail)
    if dt is None:
        dt = utils.parse_iso(avail + "-01T00:00:00+08:00")
    if dt is None:
        return 0.5, "到岗时间无法解析"
    days = (dt.timestamp() - now_dt.timestamp()) / 86400.0
    jd = normalize.nfkc(job.get("jd_text", ""))
    urgent = bool(re.search(r"尽快|立即|马上|急招|可实习", jd))
    if days <= 0:
        return (1.0 if urgent else 0.9), "可随时到岗"
    if days <= 30:
        return (1.0 if urgent else 0.85), "1 个月内可到岗"
    if days <= 90:
        return 0.7, "约 1–3 个月后可到岗"
    if days <= 180:
        return 0.5, "到岗时间在半年内"
    return 0.3, "到岗时间超过半年"


def _dim_direction(job, profile):
    role = str((profile.get("intention") or {}).get("role", "")).strip()
    if not role:
        return 0.4, "profile 未填写目标岗位方向"
    rn = normalize.only_words(role)
    tn = normalize.only_words(job.get("title", ""))
    if rn and (rn in tn or tn in rn):
        return 1.0, "方向匹配：" + role
    toks = [t for t in re.split(r"[\s,，/|]+", normalize.nfkc(role)) if len(t) >= 2]
    hay = normalize.nfkc(job.get("title", "") + " " + job.get("jd_text", ""))
    hits = [t for t in toks if t in hay]
    if toks and hits:
        return 0.6, "方向部分相关：" + "、".join(hits)
    return 0.1, "岗位方向与目标不一致"


def _dim_company_type(job, profile):
    prefs = profile.get("preferences") or {}
    targets = [str(x) for x in (prefs.get("target_company_types") or []) if str(x).strip()]
    if not targets:
        return 0.5, "未设置公司类型偏好（等权中性）"
    hay = normalize.nfkc(job.get("jd_text", "") + " " + job.get("company", ""))
    hits = [t for t in targets if normalize.nfkc(t) in hay]
    if hits:
        return 1.0, "公司类型命中：" + "、".join(hits)
    return 0.2, "公司类型不在偏好内"


def evaluate(job, profile, blacklist=None, recruiter=None, weights_cfg=None, threshold=None, now=None):
    """评估单个岗位（未入库）。返回评分决策。"""
    cfg = weights_cfg or load_weights()
    weights = cfg["weights"]
    threshold = int(threshold if threshold is not None else cfg.get("threshold", 70))
    now = now or utils.now_iso()

    hit = blaklist_hit(job, blacklist, recruiter)
    if hit:
        return {
            "score": 0, "reason": "黑名单命中（{0}:{1}）".format(hit.get("type"), hit.get("value")),
            "dims": {}, "hard_rejected": True, "blacklisted": True,
            "decision": "blacklist", "reject_reason": "黑名单命中",
        }

    req, req_name = required_degree(job.get("jd_text", ""))
    rank, label = highest_degree(profile)
    if req is not None and rank < req:
        return {
            "score": 0,
            "reason": "硬过滤：学历不符（岗位要求{0}，最高{1}）".format(req_name, label or "未填"),
            "dims": {}, "hard_rejected": True, "blacklisted": False,
            "decision": "skip", "reject_reason": "学历不符",
        }

    exp = normalize.parse_salary((profile.get("intention") or {}).get("expected_salary", ""))
    jsal = normalize.parse_salary(job.get("salary_range", "")) or normalize.parse_salary(job.get("jd_text", ""))
    if exp is not None and jsal is not None and jsal[1] < exp[0]:
        return {
            "score": 0,
            "reason": "硬过滤：薪资下限不符（岗位上约{0:.0f} 低于期望下限{1:.0f}）".format(jsal[1], exp[0]),
            "dims": {}, "hard_rejected": True, "blacklisted": False,
            "decision": "skip", "reject_reason": "薪资下限不符",
        }

    dims = {
        "skills": _dim_skills(job, profile),
        "experince": _dim_experience(job, profile, now),
        "education": _dim_education(job, profile),
        "location": _dim_location(job, profile),
        "salary": _dim_salary(job, profile),
        "time": _dim_time(job, profile, now),
        "direction": _dim_direction(job, profile),
        "company_type": _dim_company_type(job, profile),
    }
    total_w = sum(weights.get(k, 0.0) for k in dims) or 1.0
    total = sum(weights.get(k, 0.0) * (v[0] if type(v) is tuple else v) for k, v in dims.items())
    score = int(round(100.0 * total / total_w))
    score = max(0, min(100, score))
    formatted = {}
    hits = []
    gaps = []
    for key, val in dims.items():
        if type(val) is tuple:
            s, why = val
        else:
            s, why = val, ""
        formatted[key] = {"label": DIM_LABELS.get(key, key), "score": round(float(s), 2), "reason": why}
        if s >= 0.8:
            hits.append(DIM_LABELS.get(key, key) + "：" + why)
        elif s < 0.6:
            gaps.append(DIM_LABELS.get(key, key) + "：" + why)
    status = "apply" if score >= threshold else "skip"
    parts = ["匹配 {0}：".format(score) + ("；".join(hits) if hits else "无明显强命中")]
    if gaps:
        parts.append("需确认：" + "；".join(gaps[:3]))
    if status == "skip":
        parts.append("未达 H1 阈值 {0}，丢弃".format(threshold))
    return {
        "score": score,
        "reason": "。".join(parts),
        "dims": formatted,
        "hard_rejected": False,
        "blacklisted": False,
        "decision": status,
        "reject_reason": "" if status == "apply" else "分数低于阈值",
    }
