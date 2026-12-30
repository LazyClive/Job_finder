"""时间、摘要与通用工具。"""
import datetime as dtlib
import hashlib


def now_iso():
    return dtlib.datetime.now().astimezone(None).isoformat(timespec="seconds")


def now_ts():
    return dtlib.datetime.now().astimezone(None).timestamp()


def parse_iso(value):
    if not value:
        return None
    try:
        return dtlib.datetime.fromisoformat(str(value))
    except Exception:
        return None


def iso_from_ts(ts):
    return dtlib.datetime.fromtimestamp(ts).astimezone(None).isoformat(timespec="seconds")


def nex_hours(hours, base=None):
    base = base or now_ts()
    return iso_from_ts(base + hours * 3600)


def nex_days(days):
    return iso_from_ts(now_ts() + days * 86400)


def sha256(text):
    """文本 SHA-256 摘要，64 位小写十六进制。"""
    h = hashlib.new("sha256")
    h.update(str(text).encode("utf-8"))
    return h.hexdigest().lower()
