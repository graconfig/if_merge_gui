"""后端 Job phase 代码 → 人类可读中文描述(用于写入日志框)。

后端 phase 是机器代码(如 PHASE1_RUNNING / PHASE2_CHUNK_5_OF_10 /
MERGING_MODULE_AP_SCENARIO_INVOICE)。进度条右侧仍显示原始 phase,
但写入日志时翻译成描述,便于阅读。未知 phase 原样返回。
"""

import re

_STATIC = {
    "PENDING": "排队中,等待开始",
    "PHASE1_RUNNING": "Phase 1:开始解析(抽出字段定义)",
    "PHASE1_COMPLETED": "Phase 1:解析完成",
    "BUILDING_RESULT": "正在构建输出结果",
    "COMPLETED": "执行完成",
    # 合并
    "AGGREGATING": "合并:聚合记录",
    "CLASSIFYING": "合并:业务分类",
    "GENERATING_IF_INFO": "合并:生成 IF 信息",
    "SIMILARITY": "合并:计算相似度",
}

_CHUNK = re.compile(r"^PHASE2_CHUNK_(\d+)_OF_(\d+)$")
_MERGING = re.compile(r"^MERGING_MODULE_(.+?)_SCENARIO_(.+)$")


def describe_phase(phase: str) -> str:
    """把后端 phase 代码翻译为中文描述;未知则原样返回。"""
    if not phase:
        return ""
    if phase in _STATIC:
        return _STATIC[phase]
    m = _CHUNK.match(phase)
    if m:
        return f"Phase 2:处理数据块 {m.group(1)}/{m.group(2)}"
    m = _MERGING.match(phase)
    if m:
        return f"合并:模块 {m.group(1)} / 场景 {m.group(2)}"
    return phase
