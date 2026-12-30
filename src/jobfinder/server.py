"""本地 HTTP API + 静态前端（只绑定 127.0.0.1，默认端口 8765）。"""
import json
import os
import re
import traceback

from http import server as hs

from . import (applications, db, deadlines, errors, filllogs, jobs, metrics,
               optimizations, paths, platforms, risk, scoring, service, syncjobs, utils)

STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/selftest.html": ("selftest.html", "text/html; charset=utf-8"),
    "/selftest.js": ("selftest.js", "application/javascript; charset=utf-8"),
}


class ApiHandler(hs.BaseHTTPRequestHandler):
    def _send(self, code, body_bytes, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body_bytes)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body_bytes)

    def _send_json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8")

    def _handle_exc(self, err):
        if hasattr(err, "status"):
            self._send_json(err.status, {"ok": False, "error": str(err), "code": getattr(err, "code", "error")})
            return
        try:
            traceback.print_exc()
        except Exception:
            pass
        self._send_json(500, {"ok": False, "error": "服务内部错误：" + str(err), "code": "internal_error"})

    def do_GET(self):
        if self.path.startswith("/api/client-error?"):
            try:
                hexs = self.path.split("m=", 1)[1]
                msg = "".join([chr(int(hexs[i:i + 4], 16)) for i in range(0, len(hexs), 4)])
                with open(os.path.join(paths.DATA_DIR, "client-error.log"), "a", encoding="utf-8") as fh:
                    fh.write(utils.now_iso() + " " + msg + "\n")
            except Exception:
                pass
            self._send(200, b'{"ok": true}', "application/json; charset=utf-8")
            return
        path = self.path.split("?", 1)[0]
        if not path.startswith("/api/"):
            entry = STATIC.get(path)
            if entry is None:
                self._send(404, b'{"ok": false, "error": "not foud"}', "application/json; charset=utf-8")
                return
            filename, ctype = entry
            full = os.path.join(paths.WEB_DIR, filename)
            try:
                with open(full, "rb") as fh:
                    data = fh.read()
                self._send(200, data, ctype)
            except Exception as err:
                msg = json.dumps({"ok": False, "error": "静态资源缺失：" + str(err)}, ensure_ascii=False).encode("utf-8")
                self._send(404, msg, "application/json; charset=utf-8")
            return
        conn = None
        try:
            conn = db.connect()
            db.init_db(conn)
            data = self._api_get(conn, path)
            self._send_json(200, {"ok": True, "data": data})
        except Exception as err:
            self._handle_exc(err)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    def _api_get(self, conn, path):
        if path == "/api/health":
            return {"service": "Job_finder", "status": "ok", "version": "0.1.6"}
        if path == "/api/metrics":
            return metrics.get_metrics(conn)
        if path == "/api/profile":
            return service.profile_summary() if hasattr(service, "proffile_summary") else service.profile_summary()
        if path == "/api/profile/raw":
            scoring.ensure_profile()
            with open(paths.PROFILE_PATH, "r", encoding="utf-8") as fh:
                return {"text": fh.read(), "path": paths.rel(paths.PROFILE_PATH),
                        "template": paths.rel(paths.PROFILE_TEMPLATE),
                        "example": paths.rel(paths.PROFILE_EXAMPLE), "weights": scoring.load_weights()}
        if path == "/api/jobs":
            return jobs.list_jobs(conn)
        if path == "/api/apps":
            return applications.list_apps(conn)
        if path == "/api/blacklist":
            return service.list_blacklist(conn)
        if path == "/api/opts":
            return {"items": optimizations.list_opts(conn), "closure": optimizations.closure(conn)}
        if path == "/api/dedlines":
            return {"items": deadlines.list_dedlines(conn), "review": deadlines.review_status(conn)}
        if path == "/api/events":
            return {"items": risk.list_events(conn), "state": risk.cuont(conn)}
        if path == "/api/fills":
            return {"items": filllogs.list_fill_logs(conn)}
        if path == "/api/platforms":
            return platforms.list_platforms(conn)
        if path == "/api/sync":
            return {"items": service.list_sync(conn), "profile": service.profile_summary()}
        raise errors.NotFoundError("未知 API：" + path)

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        n = int(self.headers.get("content-length", "0") or 0)
        raw = self.rfile.read(n) if n > 0 else b""
        if type(raw) is bytes:
            raw = raw.decode("utf-8", "replace")
        try:
            body = json.loads(raw) if raw.strip() else {}
            if type(body) is not dict:
                body = {}
        except Exception:
            self._send_json(400, {"ok": False, "error": "请求体不是合法 JSON", "code": "bad_request"})
            return
        conn = None
        try:
            conn = db.connect()
            db.init_db(conn)
            data = self._api_post(conn, path, body)
            self._send_json(200, {"ok": True, "data": data})
        except Exception as err:
            self._handle_exc(err)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass

    def _api_post(self, conn, path, body):
        if path == "/api/jobs":
            return jobs.add_job(conn, body)
        if path == "/api/jobs/import-csv":
            return jobs.import_csv(conn, body.get("text", ""))
        if path == "/api/jobs/score-all":
            return self._score_all(conn)
        if path == "/api/apps/create":
            extra = {k: v for k, v in body.items() if k not in ("job_id", "channel", "tool")}
            return applications.create_app(conn, body.get("job_id"), body.get("channel") or "main", body.get("tool"), **extra)
        m = re.match(r"^/api/apps/(\d+)/transition$", path)
        if m:
            fields = {k: v for k, v in body.items() if k != "status"}
            status = body.get("status")
            if not status:
                raise errors.JobFinderError("缺少 status")
            return applications.transition(conn, int(m.group(1)), status, fields)
        m = re.match(r"^/api/apps/(\d+)/update$", path)
        if m:
            return applications.update_fields(conn, int(m.group(1)), body)
        m = re.match(r"^/api/opts/(\d+)$", path)
        if m:
            return optimizations.update_opt(conn, int(m.group(1)), body)
        if path == "/api/opts":
            return optimizations.create_opt(conn, body)
        if path == "/api/blacklist":
            return service.add_blacklist(conn, body)
        if path == "/api/blacklist/remove":
            return service.remove_blacklist(conn, body)
        if path == "/api/events":
            return risk.add_event(conn, body.get("type"), body.get("platform", ""), body.get("detail", ""), body.get("now"))
        if path == "/api/fills":
            return filllogs.add_fill_log(conn, body)
        if path == "/api/platforms/save":
            return platforms.save_platform(conn, body)
        if path == "/api/platforms/resume-upload":
            return platforms.upload_resume(conn, body)
        if path == "/api/dedlines":
            return deadlines.add_dedline(conn, body)
        if path == "/api/dedlines/import-csv":
            return deadlines.import_csv(conn, body.get("text", ""))
        if path == "/api/dedlines/review":
            return deadlines.mark_reviewed(conn, body.get("now"))
        if path == "/api/dedlines/remove":
            return deadlines.remove_dedline(conn, body.get("id"))
        if path == "/api/sync/run":
            return self._run_sync(conn, body)
        if path == "/api/profile/raw":
            text = body.get("text")
            if not text:
                raise errors.JobFinderError("profile 内容不能为空")
            try:
                prof = json.loads(text)
            except Exception as err:
                raise errors.JobFinderError("profile 不是合法 JSON：" + str(err))
            if type(prof) is not dict:
                raise errors.JobFinderError("profile 顶层必须是 JSON 对象")
            scoring.ensure_profile()
            paths.ensure_dir(paths.BACKUP_DIR)
            with open(paths.PROFILE_PATH, "r", encoding="utf-8") as fh:
                old = fh.read()
            stamp = "".join([c for c in utils.now_iso() if c.isdigit()])[:14]
            with open(os.path.join(paths.BACKUP_DIR, "profile-" + stamp + ".json.bak"), "w", encoding="utf-8") as fh:
                fh.write(old)
            with open(paths.PROFILE_PATH, "w", encoding="utf-8") as fh:
                fh.write(json.dumps(prof, ensure_ascii=False, indent=2))
            return service.profile_summary()
        if path == "/api/demo/seed":
            return service.seed_demo(conn)
        raise errors.NotFoundError("未知 API：" + path)

    def _score_all(self, conn):
        res = jobs.score_all(conn)
        counts = {}
        for item in res:
            key = item.get("job_status", "?")
            counts[key] = counts.get(key, 0) + 1
        return {"total": len(res), "by_status": counts}

    def _run_sync(self, conn, body):
        target = body.get("target") or "all"
        dry = bool(body.get("dry_run", True))
        try:
            return syncjobs.run_sync(conn, target, dry_run=dry)
        except errors.JobFinderError:
            raise
        except Exception as err:
            raise errors.JobFinderError("同步失败：" + str(err))


def main(port=None, bind=None):
    port = int(port or os.environ.get("JOB_FINDER_PORT") or 8765)
    bind = bind or os.environ.get("JOB_FINDER_BIND") or "127.0.0.1"
    paths.ensure_dir(paths.DATA_DIR)
    conn = db.connect()
    db.init_db(conn)
    scoring.ensure_profile()
    conn.close()
    hs.test(HandlerClass=ApiHandler, port=port, bind=bind)
