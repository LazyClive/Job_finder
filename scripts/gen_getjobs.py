"""get_jobs 配置同步生成器 CLI（PRD §6.2/§6.4）。默认 dry-run 不写远程；加 --write 才经 REST 写入。"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from jobfinder import db, syncjobs


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    dry = "--write" not in argv
    base = None
    for arg in argv:
        if arg.startswith("--base="):
            base = arg.split("=", 1)[1]
    conn = db.connect()
    db.init_db(conn)
    try:
        res = syncjobs.gen_getjobs(conn, dry_run=dry, base_url=base)
        sys.stdout.write(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
        return 0 if res.get("ok") else 1
    except Exception as err:
        sys.stderr.write("同步失败：" + str(err) + "\n")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exitCode = main()
