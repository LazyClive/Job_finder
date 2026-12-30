"""简历生成器 CLI（PRD §6.2）。输入 profile.json → out/resume_base.html；不自动外发。"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from jobfinder import db, syncjobs


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    conn = db.connect()
    db.init_db(conn)
    try:
        version = None
        direction = ""
        for arg in argv:
            if arg.startswith("--version="):
                version = arg.split("=", 1)[1]
            if arg.startswith("--direction="):
                direction = arg.split("=", 1)[1]
        res = syncjobs.gen_resume(conn, dry_run=False, version=version, direction=direction)
        sys.stdout.write(json.dumps(res, ensure_ascii=False, indent=2) + "\n")
        return 0 if res.get("ok") else 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exitCode = main()
