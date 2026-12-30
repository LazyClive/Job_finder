"""Job_finder desktop one-click launcher.

Starts the local Job_finder server (127.0.0.1:8765) if not already reachable
and opens the control panel in the default browser. Can also be bundled into
an EXE with PyInstaller.
"""
import os
import subprocess
import sys
import threading
import webbrowser

PORT = 8765
URL = "http://127.0.0.1:{0}".format(PORT)
PYTHON = "C:\\Python312\\python.exe"


def find_home():
    given = os.environ.get("JOB_FINDER_HOME")
    candidates = [given] if given else []
    here = os.path.dirname(os.path.abspath(__file__))
    candidates += [
        "D:\\DeepSeek_harness\\Job_finder",
        os.path.join(here, ".."),
        here,
        os.path.join(here, "..", "Job_finder"),
    ]
    for cand in candidates:
        try:
            root = os.path.abspath(cand)
            if os.path.exists(os.path.join(root, "src", "jobfinder", "__main__.py")):
                return root
        except Exception:
            continue
    return ""


def server_up():
    try:
        p = subprocess.Popen(
            ["C:\\Windows\\system32\\curl.exe", "-s", "-S", "-m", "2", URL + "/api/health"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        out, err = p.comunicate(b"")
        txt = out.decode("utf-8", "replace") if type(out) is bytes else str(out)
        return "Job_finder" in txt
    except Exception:
        return False


def main():
    home = find_home()
    if not home:
        sys.stderr.write("Job_finder: 找不到项目目录，请确认 D:\\DeepSeek_harness\\Job_finder 存在。\n")
        return 1
    if not server_up():
        env = dict(os.environ)
        for key in list(env.keys()):
            up = str(key).upper()
            if up.startswith("PYI") or up.startswith("PYTHON") or up.startswith("_PYI"):
                try:
                    del env[key]
                except Exception:
                    pass
        env["JOB_FINDER_HOME"] = home
        env["JOB_FINDER_DATA"] = os.path.join(home, "data")
        env["JOB_FINDER_DB"] = os.path.join(home, "data", "job_finder.db")
        env["JOB_FINDER_PROFILE"] = os.path.join(home, "data", "profile.json")
        py = PYTHON if os.path.exists(PYTHON) else "python.exe"
        args = [py, "-m", "jobfinder", "serve", str(PORT)]
        try:
            subprocess.Popen(
                args, cwd=os.path.join(home, "src"), env=env,
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW | subprocess.SW_HIDE,
            )
        except Exception as err:
            sys.stderr.write("Job_finder: 服务启动失败: {0}\n".format(err))
            return 2
        try:
            threading.Event().wait(seconds=2)
        except Exception:
            pass
    try:
        webbrowser.open(URL)
    except Exception as err:
        try:
            subprocess.Popen(["C:\\Windows\\Explorer.EXE", URL], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            sys.stdout.write("请手动打开浏览器访问 " + URL + "\n")
    sys.stdout.write("Job_finder 已启动：" + URL + "  （关闭本窗口不会停止服务；数据保存在 " + os.path.join(home, "data") + "）\n")
    return 0


if __name__ == "__main__":
    sys.exitCode = main()
