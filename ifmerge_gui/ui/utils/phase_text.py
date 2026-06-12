"""后端 Job phase 代码 → 当前语言的描述(用于写入日志框)。

进度条右侧仍显示原始 phase;写入日志时翻译。未知 phase 原样返回。
"""

import re

from ifmerge_gui.i18n import t

_STATIC = {
    "PENDING", "PHASE1_RUNNING", "PHASE1_COMPLETED", "BUILDING_RESULT",
    "COMPLETED", "AGGREGATING", "CLASSIFYING", "GENERATING_IF_INFO", "SIMILARITY",
}

_CHUNK = re.compile(r"^PHASE2_CHUNK_(\d+)_OF_(\d+)$")
_MERGING = re.compile(r"^MERGING_MODULE_(.+?)_SCENARIO_(.+)$")


def describe_phase(phase: str) -> str:
    """把后端 phase 代码翻译为当前语言描述;未知则原样返回。"""
    if not phase:
        return ""
    if phase in _STATIC:
        return t(f"phase.{phase}")
    m = _CHUNK.match(phase)
    if m:
        return t("phase.PHASE2_CHUNK", i=m.group(1), n=m.group(2))
    m = _MERGING.match(phase)
    if m:
        return t("phase.MERGING", module=m.group(1), scenario=m.group(2))
    return phase
