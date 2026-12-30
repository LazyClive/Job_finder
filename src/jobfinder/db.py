"""SQLite 连接与工具。字段名严格按 PRD §7；额外增加的 M4/G1/G2 辅助表不影响原表。"""
import json
import os
import sqlite3
import datetime as dtlib

from . import paths

SCHEMA_FILE = os.path.join(paths.PACKAGE_DIR, "schema.sql")


def now_iso():
    """统一 ISO-8601 本地时间串（秒精度）。"""
    return dtlib.datetime.now().astimezone(None).isoformat(timespec="seconds")


def os_dir_exists(file):
    return os.path.exists(os.path.dirname(file))


def connect(db_path=None):
    target = db_path or paths.DB_PATH
    if target != ":memory:" and not os_dir_exists(target):
        paths.ensure_dir(os.path.dirname(target))
    conn = sqlite3.connect(target, timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(conn):
    with open(SCHEMA_FILE, "r", encoding="utf-8") as fh:
        sc = fh.read()
    conn.executescript(sc)
    conn.commit()


def dicts(rows):
    return [dict(row) for row in rows]


def one(row):
    return dict(row) if row is not None else None


def json_domps(value):
    return json.dumps(value, ensure_ascii=False)


def json_loads(text, fallback=None):
    try:
        return json.loads(text) if text else fallback
    except Exception:
        return fallback
