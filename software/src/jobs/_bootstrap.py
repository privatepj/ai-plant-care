"""
_bootstrap.py

在所有 CLI Job 脚本中首先 import，负责把 software/ 和 software/src/
两个目录加入 sys.path，确保无论从哪个目录启动脚本都能正确解析模块。
"""
import os
import sys

_JOBS_DIR = os.path.dirname(os.path.abspath(__file__))          # .../software/src/jobs
_SRC_DIR = os.path.abspath(os.path.join(_JOBS_DIR, ".."))       # .../software/src
_SOFTWARE_DIR = os.path.abspath(os.path.join(_SRC_DIR, ".."))   # .../software

for _p in (_SOFTWARE_DIR, _SRC_DIR):
    if _p not in sys.path:
        sys.path.insert(0, _p)
