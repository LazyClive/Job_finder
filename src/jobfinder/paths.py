"""集中路径常量。所有运行期文件都在 Job_finder 内。"""
import os

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))          # src/jobfinder
SRC_DIR = os.path.dirname(PACKAGE_DIR)                            # src
ROOT = os.path.dirname(SRC_DIR)                                   # Job_finder
DATA_DIR = os.environ.get("JOB_FINDER_DATA") or os.path.join(ROOT, "data")
DB_PATH = os.environ.get("JOB_FINDER_DB") or os.path.join(DATA_DIR, "job_finder.db")
PROFILE_PATH = os.environ.get("JOB_FINDER_PROFILE") or os.path.join(DATA_DIR, "profile.json")
PROFILE_TEMPLATE = os.path.join(ROOT, "config", "profile.template.json")
PROFILE_EXAMPLE = os.path.join(ROOT, "config", "profile.example.json")
WEIGHTS_PATH = os.path.join(ROOT, "config", "scoring_weights.json")
OUT_DIR = os.path.join(ROOT, "out")
BACKUP_DIR = os.path.join(ROOT, "backups")
WEB_DIR = os.path.join(ROOT, "app", "web")
UPSTREAM_DIR = os.path.join(ROOT, "upstream")
CONFIG_DIR = os.path.join(ROOT, "config")


def ensure_dir(directory):
    if not os.path.exists(directory):
        os.makedirs(directory, exist_ok=True)


def rel(pathname):
    """展示用：相对 Job_finder 的路径。"""
    try:
        return os.path.normpath(os.path.abspath(pathname))[len(os.path.abspath(ROOT)):].lstrip("\\/") or pathname
    except Exception:
        return pathname
