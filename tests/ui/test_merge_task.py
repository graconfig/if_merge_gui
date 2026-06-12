from pathlib import Path
from unittest.mock import MagicMock

from ifmerge_gui.ui.tasks.merge_task import MergeTask


def _make_callbacks():
    return {
        "on_progress": MagicMock(),
        "on_log": MagicMock(),
        "on_done": MagicMock(),
        "on_failed": MagicMock(),
    }


def test_merge_task_no_records_skips_merge(tmp_path):
    # 空文件列表 → 解析得 0 records → 不调 submit_merge,on_done({})
    client = MagicMock()
    settings = MagicMock(output_dir=str(tmp_path), default_threshold=0.8,
                         default_mode="max", merged_template_path="x.xlsm")
    cbs = _make_callbacks()

    task = MergeTask(files=[], output_dir=tmp_path, threshold=0.8, mode="max",
                     client=client, settings=settings, **cbs)
    task.run()

    client.submit_merge.assert_not_called()
    cbs["on_failed"].assert_not_called()
    cbs["on_done"].assert_called_once()


def test_merge_task_to_camel_maps_fields():
    from ifmerge_gui.ui.tasks.merge_task import to_camel
    out = to_camel({"document_number": "D1", "if_name": "IF", "item_id": "I"})
    assert out == {"documentNumber": "D1", "ifName": "IF", "itemId": "I"}
