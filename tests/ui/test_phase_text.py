from ifmerge_gui.ui.utils.phase_text import describe_phase


def test_static_phase():
    assert describe_phase("PHASE1_RUNNING") == "Phase 1:开始解析(抽出字段定义)"
    assert describe_phase("BUILDING_RESULT") == "正在构建输出结果"


def test_chunk_phase():
    assert describe_phase("PHASE2_CHUNK_5_OF_10") == "Phase 2:处理数据块 5/10"


def test_merging_phase():
    assert describe_phase("MERGING_MODULE_AP_SCENARIO_INVOICE") == \
        "合并:模块 AP / 场景 INVOICE"


def test_unknown_passthrough():
    assert describe_phase("WEIRD_X") == "WEIRD_X"
    assert describe_phase("") == ""
    assert describe_phase(None) == ""
