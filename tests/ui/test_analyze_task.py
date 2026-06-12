from pathlib import Path
from unittest.mock import MagicMock

from ifmerge_gui.ui.tasks.analyze_task import AnalyzeTask


def _make_callbacks():
    return {
        "on_progress": MagicMock(),
        "on_log": MagicMock(),
        "on_done": MagicMock(),
        "on_failed": MagicMock(),
    }


def test_analyze_task_no_files_reports_done_empty(tmp_path, monkeypatch):
    # 空文件列表:不应崩溃,on_done 收到空 records,从不调 client
    client = MagicMock()
    settings = MagicMock(output_dir=str(tmp_path))
    cbs = _make_callbacks()

    task = AnalyzeTask(files=[], output_dir=tmp_path, client=client,
                       settings=settings, **cbs)
    task.run()  # 同步跑 run(),不起线程

    cbs["on_failed"].assert_not_called()
    cbs["on_done"].assert_called_once()
    assert cbs["on_done"].call_args.args[0] == []
    client.submit_analyze.assert_not_called()


def test_analyze_task_cancel_flag_stops_before_client(tmp_path):
    client = MagicMock()
    settings = MagicMock(output_dir=str(tmp_path))
    cbs = _make_callbacks()

    task = AnalyzeTask(files=[tmp_path / "a.xlsx"], output_dir=tmp_path,
                       client=client, settings=settings, **cbs)
    task.cancel()
    task.run()

    client.submit_analyze.assert_not_called()
    cbs["on_log"].assert_any_call("用户取消")
