"""Job_finder 命令行入口。

用法（在 Job_finder 目录下，设置 PYTHONPATH 指向 src 或用 src 内运行）：
  python -m jobfinder init
  python -m jobfinder serve [port]
  python -m jobfinder score-all
  python -m jobfinder stats
  python -m jobfinder seed-demo
  python -m jobfinder sync [form-pilot|resume|get_jobs|all] [--dry-run]
"""
import json
import os
import sys

from . import db, jobs, metrics, paths, scoring, service, syncjobs


def _print(obj):
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    sys.stdout.write(text + "\n")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "help"
    if cmd in ("help", "-h", "--help"):
        sys.stdout.write(__doc__ + "\n")
        return 0
    if cmd == "init":
        paths.ensure_dir(paths.DATA_DIR)
        prof = scoring.ensure_profile()
        conn = db.connect()
        db.init_db(conn)
        conn.close()
        _print({"ok": True, "profile": prof, "db": paths.DB_PATH, "note": "请编辑 data/profile.json（加入 .gitignore，不外发）"})
        return 0
    conn = db.connect()
    db.init_db(conn)
    scoring.ensure_profile()
    try:
        if cmd == "serve":
            from . import server
            port = argv[1] if len(argv) > 1 else None
            server.main(port=port)
            return 0
        if cmd == "score-all":
            res = jobs.score_all(conn)
            counts = {}
            for item in res:
                key = item.get("job_status", "?")
                counts[key] = counts.get(key, 0) + 1
            _print({"ok": True, "total": len(res), "by_status": counts})
            return 0
        if cmd == "add-job":
            # 从标准输入或文件读 JSON 载荷
            raw = sys.stdin.read()
            _print(jobs.add_job(conn, json.loads(raw)))
            return 0
        if cmd == "import-csv":
            with open(argv[1], "r", encoding="utf-8") as fh:
                _print(jobs.import_csv(conn, fh.read()))
            return 0
        if cmd == "stats":
            _print(metrics.get_metrics(conn))
            return 0
        if cmd == "profile":
            _print(service.profile_summary() if hasattr(service, "proffile_summary") else service.profile_summary())
            return 0
        if cmd == "seed-demo":
            _print(service.seed_demo(conn))
            return 0
        if cmd == "sync":
            target = argv[1] if len(argv) > 1 and not argv[1].startswith("--") else "all"
            dry = "--dry-run" in argv or "--dry" in argv
            _print(syncjobs.run_sync(conn, target, dry_run=dry))
            return 0
        _print({"error": "未知命令：" + cmd})
        return 2
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exitCode = main()
