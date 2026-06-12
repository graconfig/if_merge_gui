from pathlib import Path

from ifmerge_gui.ui.utils.fs import find_excel_files


def test_find_excel_recursive(tmp_path):
    (tmp_path / "a.xlsx").write_text("x")
    (tmp_path / "b.xls").write_text("x")
    (tmp_path / "c.txt").write_text("x")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "d.xlsm").write_text("x")

    found = find_excel_files(tmp_path)

    names = sorted(p.name for p in found)
    assert names == ["a.xlsx", "b.xls", "d.xlsm"]


def test_find_excel_empty(tmp_path):
    assert find_excel_files(tmp_path) == []


def test_find_excel_skips_temp_lock_files(tmp_path):
    (tmp_path / "good.xlsx").write_text("x")
    (tmp_path / "~$good.xlsx").write_text("x")  # Excel 临时锁文件

    found = find_excel_files(tmp_path)

    assert [p.name for p in found] == ["good.xlsx"]
