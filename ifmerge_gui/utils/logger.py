"""日志器封装。"""

import logging
import sys
from pathlib import Path


def setup_logger(level: str = "INFO", log_file: str = "output/ifmerge_gui.log"):
    """初始化全局 logger。控制台 + 文件双输出。"""
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    fmt = "%(asctime)s [%(levelname)s] %(name)s - %(message)s"
    formatter = logging.Formatter(fmt)

    root = logging.getLogger("ifmerge_gui")
    root.setLevel(level)

    # 清空已有 handler（多次调用时）
    for h in list(root.handlers):
        root.removeHandler(h)

    # 控制台
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(formatter)
    root.addHandler(sh)

    # 文件
    fh = logging.FileHandler(log_file, encoding="utf-8")
    fh.setFormatter(formatter)
    root.addHandler(fh)

    return root
