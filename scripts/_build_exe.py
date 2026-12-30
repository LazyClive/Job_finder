import sys
root = r"D:\DeepSeek_harness\Job_finder"
sys.argv = [
    "pyinstaller", "-F", "-y",
    "--distpath", root + r"\dist",
    "--workpath", root + r"\build",
    "-n", "Job_finder",
    "--log-level", "INFO",
    root + r"\scripts\desktop_launcher.py",
]
from PyInstaller.__main__ import _console_script_run
_console_script_run()
