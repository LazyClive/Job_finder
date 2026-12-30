"""form-pilot 备份生成器 CLI（PRD §6.2）。输入 profile.json + 已有 form-pilot 备份。"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from jobfinder import db, paths, syncjobs


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    conn = db.connect()
    db.init_db(conn)
    try:
        dry = "--write" not in argv
        out = None
        existing = None
        for arg in argv:
            if arg.startswith("--out="):
                out = arg.split("=", 1)[1]
            if arg.startswith("--existing="):
                existing = arg.split("=", 1)[1]
        res = syncjobs.gen_formpilot(conn, dry_run=dry, existing_path=existing, out_path=out)
        sys.stdout.write(res["note"] + "\n")
        return 0 if res.get("ok") else 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exitCode = main()
