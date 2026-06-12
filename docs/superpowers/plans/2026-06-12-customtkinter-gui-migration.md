# CustomTkinter GUI 迁移 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 把 IFmerge GUI 层从 PyQt6 迁移到 CustomTkinter,新增侧栏导航(解析/合并两页)、行排版的文件输入/输出/执行/进度日志区,以及精简+折叠的设置对话框;业务核心层零改动。

**Architecture:** 纯 UI 层替换。`core/`/`api/`/`utils/` 不动,`config/settings.py` 仅扩展字段。后台改用 `threading.Thread` + 回调,所有 UI 更新经 `widget.after(0, ...)` 调度回主线程(tkinter 非线程安全)。PyQt 信号槽改为回调注入。删除旧的三 Tab 结果预览。

**Tech Stack:** Python 3.12, CustomTkinter, threading, tkinter.filedialog, pytest, responses(API mock)。

参考设计书:`docs/superpowers/specs/2026-06-12-customtkinter-gui-migration-design.md`

---

## File Structure

新增/重写:

- `ifmerge_gui/ui/app.py` — CTk 主应用:窗口、侧栏、页面切换容器(取代 `main_window.py`)
- `ifmerge_gui/ui/pages/__init__.py`
- `ifmerge_gui/ui/pages/base_page.py` — 抽象基类:输入块+输出块+执行+进度日志通用页
- `ifmerge_gui/ui/pages/analyze_page.py` — 解析页
- `ifmerge_gui/ui/pages/merge_page.py` — 合并页
- `ifmerge_gui/ui/widgets/__init__.py`
- `ifmerge_gui/ui/widgets/file_input.py` — 文件夹选择块(递归计数)
- `ifmerge_gui/ui/widgets/file_output.py` — 输出路径 + 打开文件夹按钮
- `ifmerge_gui/ui/widgets/progress_log.py` — 进度条 + 滚动日志
- `ifmerge_gui/ui/dialogs/__init__.py`
- `ifmerge_gui/ui/dialogs/settings_dialog.py` — CTkToplevel 设置(精简+折叠高级)
- `ifmerge_gui/ui/tasks/__init__.py`
- `ifmerge_gui/ui/tasks/analyze_task.py` — threading 版解析任务
- `ifmerge_gui/ui/tasks/merge_task.py` — threading 版"解析→合并"任务
- `ifmerge_gui/ui/utils/__init__.py`
- `ifmerge_gui/ui/utils/fs.py` — 递归扫描 Excel、跨平台打开文件夹

修改:
- `ifmerge_gui/__main__.py` — 入口改 CTk
- `ifmerge_gui/config/settings.py` — 新增 `llm_model`、`llm_models`
- `pyproject.toml` / `requirements.txt` — 依赖替换

删除:
- `ifmerge_gui/ui/main_window.py`
- `ifmerge_gui/ui/panels/`(整个目录:`file_selection_panel.py`/`progress_panel.py`/`result_preview_panel.py`/`settings_dialog.py`)
- `ifmerge_gui/ui/workers/`(整个目录:`analysis_worker.py`/`merge_worker.py`)

新增测试:
- `tests/ui/__init__.py`
- `tests/ui/test_fs.py`
- `tests/ui/test_settings.py`
- `tests/ui/test_analyze_task.py`
- `tests/ui/test_merge_task.py`

**测试策略说明:** 纯逻辑单元(`fs.py`、`Settings`、`tasks/`)用 pytest + responses 充分单测。CustomTkinter widget/页面布局无 `pytest-qt` 等价物,以手动冒烟测试为主(Task 13)。

---

## Task 1: 依赖替换

**Files:**
- Modify: `pyproject.toml`
- Modify: `requirements.txt`

- [ ] **Step 1: 改 pyproject.toml dependencies**

把 `pyproject.toml` 的 `dependencies` 中 `"PyQt6>=6.6.0",` 一行替换为 `"customtkinter>=5.2.0",`。
把 `[project.optional-dependencies]` 的 dev 列表中 `"pytest-qt>=4.2",` 一行删除。

- [ ] **Step 2: 改 requirements.txt**

把 `requirements.txt` 第一行 `PyQt6>=6.6.0` 替换为 `customtkinter>=5.2.0`。

- [ ] **Step 3: 安装**

Run: `pip install customtkinter>=5.2.0`
Expected: 安装成功(含依赖 darkdetect 等)。

- [ ] **Step 4: 验证可导入**

Run: `python3 -c "import customtkinter; print(customtkinter.__version__)"`
Expected: 打印版本号(如 `5.2.2`),无 ImportError。

- [ ] **Step 5: Commit**

```bash
git add pyproject.toml requirements.txt
git commit -m "build: 用 customtkinter 替换 PyQt6 依赖"
```

---

## Task 2: Settings 增加大模型字段

**Files:**
- Modify: `ifmerge_gui/config/settings.py`
- Test: `tests/ui/test_settings.py`

- [ ] **Step 1: 建 tests/ui 包并写失败测试**

Create `tests/ui/__init__.py`(空文件)。
Create `tests/ui/test_settings.py`:

```python
from ifmerge_gui.config.settings import Settings


def test_settings_has_llm_defaults():
    s = Settings()
    # 默认选中模型在候选列表里
    assert s.llm_model in s.llm_models
    assert len(s.llm_models) >= 2


def test_settings_load_llm_model_from_env(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "claude-opus-4")
    s = Settings.load()
    assert s.llm_model == "claude-opus-4"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_settings.py -v`
Expected: FAIL — `AttributeError: 'Settings' object has no attribute 'llm_model'`

- [ ] **Step 3: 给 Settings 加字段**

在 `ifmerge_gui/config/settings.py` 的 `@dataclass class Settings` 内,`# 运行` 区块之前加入:

```python
    # 大模型(前端写死候选列表)
    llm_models: tuple = (
        "gpt-4o", "gpt-4o-mini", "claude-opus-4", "claude-sonnet-4", "通义千问-max",
    )
    llm_model: str = "gpt-4o"
```

在 `load()` 的 `return cls(` 参数中加入:

```python
            llm_model=os.getenv("LLM_MODEL", "gpt-4o"),
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/ui/test_settings.py -v`
Expected: PASS(2 passed)

- [ ] **Step 5: Commit**

```bash
git add ifmerge_gui/config/settings.py tests/ui/__init__.py tests/ui/test_settings.py
git commit -m "feat: Settings 增加大模型 llm_model/llm_models 字段"
```

---

## Task 3: 文件系统工具(递归扫描 + 打开文件夹)

**Files:**
- Create: `ifmerge_gui/ui/utils/__init__.py`
- Create: `ifmerge_gui/ui/utils/fs.py`
- Test: `tests/ui/test_fs.py`

- [ ] **Step 1: 写失败测试**

Create `tests/ui/test_fs.py`:

```python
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
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_fs.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'ifmerge_gui.ui.utils'`

- [ ] **Step 3: 实现 fs.py**

Create `ifmerge_gui/ui/utils/__init__.py`(空文件)。
Create `ifmerge_gui/ui/utils/fs.py`:

```python
"""文件系统工具:递归扫描 Excel、跨平台打开文件夹。"""

import os
import subprocess
import sys
from pathlib import Path

EXCEL_SUFFIXES = {".xlsx", ".xls", ".xlsm"}


def find_excel_files(folder: Path) -> list[Path]:
    """递归扫描文件夹下所有 Excel 文件,跳过 Excel 临时锁文件(~$ 前缀)。"""
    folder = Path(folder)
    result = []
    for p in sorted(folder.rglob("*")):
        if (p.is_file()
                and p.suffix.lower() in EXCEL_SUFFIXES
                and not p.name.startswith("~$")):
            result.append(p)
    return result


def open_folder(folder: Path) -> None:
    """用系统资源管理器打开文件夹(跨平台)。"""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform.startswith("win"):
        os.startfile(str(folder))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.run(["open", str(folder)], check=False)
    else:
        subprocess.run(["xdg-open", str(folder)], check=False)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/ui/test_fs.py -v`
Expected: PASS(3 passed)

- [ ] **Step 5: Commit**

```bash
git add ifmerge_gui/ui/utils/ tests/ui/test_fs.py
git commit -m "feat: ui/utils/fs 递归扫描 Excel + 跨平台打开文件夹"
```

---

## Task 4: 解析任务(threading 版)

**Files:**
- Create: `ifmerge_gui/ui/tasks/__init__.py`
- Create: `ifmerge_gui/ui/tasks/analyze_task.py`
- Test: `tests/ui/test_analyze_task.py`

任务类不依赖任何 UI 控件,只通过回调上报。逻辑迁移自旧 `workers/analysis_worker.py`,但输入是**文件夹**(用 `find_excel_files` 递归),`QThread`→`threading.Thread`,`pyqtSignal`→构造时注入的回调。

- [ ] **Step 1: 写失败测试**

Create `tests/ui/test_analyze_task.py`:

```python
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
    # 空文件夹:不应崩溃,on_done 收到空 records,从不调 client
    client = MagicMock()
    settings = MagicMock(output_dir=str(tmp_path))
    cbs = _make_callbacks()

    task = AnalyzeTask(folder=tmp_path, client=client, settings=settings, **cbs)
    task.run()  # 同步跑 run(),不起线程

    cbs["on_failed"].assert_not_called()
    cbs["on_done"].assert_called_once()
    assert cbs["on_done"].call_args.args[0] == []
    client.submit_analyze.assert_not_called()


def test_analyze_task_cancel_flag_stops_before_client(tmp_path):
    (tmp_path / "a.xlsx").write_text("x")
    client = MagicMock()
    settings = MagicMock(output_dir=str(tmp_path))
    cbs = _make_callbacks()

    task = AnalyzeTask(folder=tmp_path, client=client, settings=settings, **cbs)
    task.cancel()
    task.run()

    client.submit_analyze.assert_not_called()
    cbs["on_log"].assert_any_call("用户取消")
```

- [ ] **Step 2: 运行测试确认失败**

Run: `pytest tests/ui/test_analyze_task.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'ifmerge_gui.ui.tasks'`

- [ ] **Step 3: 实现 analyze_task.py**

Create `ifmerge_gui/ui/tasks/__init__.py`(空文件)。
Create `ifmerge_gui/ui/tasks/analyze_task.py`:

```python
"""解析后台任务(threading)。

流程:递归扫描文件夹 → reader → cleaner → POST /analyze → poll
       → get result → writer + formatter
逻辑迁移自旧 workers/analysis_worker.py;输入改为文件夹,回调代替 pyqtSignal。
"""

import logging
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from ifmerge_gui.api.client import CapApiClient
from ifmerge_gui.api.exceptions import ApiException
from ifmerge_gui.config.settings import Settings
from ifmerge_gui.core.cleaner import clean_sheet_data
from ifmerge_gui.core.formatter import write_new_format
from ifmerge_gui.core.models import records_from_json, InterfaceRecord
from ifmerge_gui.core.reader import read_excel
from ifmerge_gui.core.writer import write_output_excel
from ifmerge_gui.ui.utils.fs import find_excel_files

logger = logging.getLogger('ifmerge_gui.ui.tasks.analyze')


class AnalyzeTask(threading.Thread):

    def __init__(self, folder: Path, client: CapApiClient, settings: Settings,
                 on_progress: Callable[[int, str], None],
                 on_log: Callable[[str], None],
                 on_done: Callable[[list], None],
                 on_failed: Callable[[Exception], None]):
        super().__init__(daemon=True)
        self.folder = Path(folder)
        self.client = client
        self.settings = settings
        self.on_progress = on_progress
        self.on_log = on_log
        self.on_done = on_done
        self.on_failed = on_failed
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True

    def run(self) -> None:
        try:
            files = find_excel_files(self.folder)
            all_records: list[InterfaceRecord] = []
            total = len(files)

            for idx, file_path in enumerate(files, 1):
                if self._cancel:
                    self.on_log("用户取消")
                    return

                base_percent = int((idx - 1) / total * 100) if total else 0
                self.on_progress(base_percent, f"[{idx}/{total}] 读取 {file_path.name}")
                self.on_log(f"开始处理 {file_path.name}")

                sheets = read_excel(file_path)
                cleaned = [c for c in (clean_sheet_data(s) for s in sheets) if c is not None]
                if not cleaned:
                    self.on_log(f"{file_path.name}: 全 sheet 清洗后为空,跳过")
                    continue

                sheets_json = [
                    {"name": c.name, "headers": c.headers, "rows": c.rows}
                    for c in cleaned
                ]
                job = self.client.submit_analyze(
                    file_name=file_path.name,
                    sheets=sheets_json,
                    options={
                        "phase1HeadRows": self.settings.phase1_head_rows,
                        "maxChunkRows": self.settings.max_chunk_rows,
                        "model": self.settings.llm_model,
                    },
                )
                self.on_log(f"{file_path.name}: Job {job.id} 提交成功")

                def on_poll(p, phase, _bp=base_percent):
                    overall = _bp + int(p / total) if total else p
                    self.on_progress(min(overall, 99), f"[{idx}/{total}] {phase}")

                self.client.wait_for_job(
                    job_id=job.id, service="analyses", on_progress=on_poll,
                    timeout_seconds=600, should_cancel=lambda: self._cancel,
                )

                result = self.client.get_analyze_result(job.id)
                records_json = (result.result or {}).get("records", [])
                records = records_from_json(records_json)
                all_records.extend(records)
                self.on_log(f"{file_path.name}: 抽出 {len(records)} 条 records")

                try:
                    write_new_format(
                        records=[asdict(r) for r in records],
                        if_name=(result.result or {}).get("ifName", ""),
                        input_filename=file_path.name,
                        template_path=Path(self.settings.template_path),
                        reference_path=Path(self.settings.reference_path),
                        output_dir=Path(self.settings.output_dir),
                    )
                    self.on_log(f"{file_path.name}: 新フォーマット 生成完成")
                except Exception as e:
                    self.on_log(f"{file_path.name}: 新フォーマット 生成失败 {e}")

            if all_records:
                path = write_output_excel(all_records, self.settings.output_dir)
                self.on_log(f"抽出結果 Excel: {path}")

            self.on_progress(100, "完成")
            self.on_done(all_records)

        except ApiException as e:
            logger.exception("Analyze API failed")
            self.on_failed(e)
        except Exception as e:
            logger.exception("Analyze task failed")
            self.on_failed(e)
```

- [ ] **Step 4: 运行测试确认通过**

Run: `pytest tests/ui/test_analyze_task.py -v`
Expected: PASS(2 passed)

- [ ] **Step 5: Commit**

```bash
git add ifmerge_gui/ui/tasks/__init__.py ifmerge_gui/ui/tasks/analyze_task.py tests/ui/test_analyze_task.py
git commit -m "feat: AnalyzeTask threading 版解析任务(文件夹输入+回调)"
```

---

## Task 5: 合并任务(threading 版,先解析后合并)

**Files:**
- Create: `ifmerge_gui/ui/tasks/merge_task.py`
- Test: `tests/ui/test_merge_task.py`

合并页输入也是**原始 Excel 文件夹**:先复用解析逻辑拿到完整 records,再调 `/merge`。
为避免重复代码,把"文件夹 → records"抽成 `AnalyzeTask` 上的可复用静态/实例方法。

- [ ] **Step 1: 给 AnalyzeTask 抽出可复用的 extract 方法**

在 `ifmerge_gui/ui/tasks/analyze_task.py` 的 `AnalyzeTask` 类中新增一个方法(供 MergeTask 复用解析逻辑),并让 `run()` 调用它。把 `run()` 中"逐文件解析得到 records"的主循环抽到:

```python
    def _extract_records(self, files: list[Path]) -> list[InterfaceRecord]:
        """对 files 逐个 解析 + 落地新フォーマット,返回全部 records。"""
        all_records: list[InterfaceRecord] = []
        total = len(files)
        for idx, file_path in enumerate(files, 1):
            if self._cancel:
                self.on_log("用户取消")
                return all_records
            base_percent = int((idx - 1) / total * 100) if total else 0
            self.on_progress(base_percent, f"[{idx}/{total}] 读取 {file_path.name}")
            self.on_log(f"开始处理 {file_path.name}")
            sheets = read_excel(file_path)
            cleaned = [c for c in (clean_sheet_data(s) for s in sheets) if c is not None]
            if not cleaned:
                self.on_log(f"{file_path.name}: 全 sheet 清洗后为空,跳过")
                continue
            sheets_json = [
                {"name": c.name, "headers": c.headers, "rows": c.rows} for c in cleaned
            ]
            job = self.client.submit_analyze(
                file_name=file_path.name, sheets=sheets_json,
                options={
                    "phase1HeadRows": self.settings.phase1_head_rows,
                    "maxChunkRows": self.settings.max_chunk_rows,
                    "model": self.settings.llm_model,
                },
            )
            self.on_log(f"{file_path.name}: Job {job.id} 提交成功")

            def on_poll(p, phase, _bp=base_percent):
                overall = _bp + int(p / total) if total else p
                self.on_progress(min(overall, 99), f"[{idx}/{total}] {phase}")

            self.client.wait_for_job(
                job_id=job.id, service="analyses", on_progress=on_poll,
                timeout_seconds=600, should_cancel=lambda: self._cancel,
            )
            result = self.client.get_analyze_result(job.id)
            records_json = (result.result or {}).get("records", [])
            records = records_from_json(records_json)
            all_records.extend(records)
            self.on_log(f"{file_path.name}: 抽出 {len(records)} 条 records")
            try:
                write_new_format(
                    records=[asdict(r) for r in records],
                    if_name=(result.result or {}).get("ifName", ""),
                    input_filename=file_path.name,
                    template_path=Path(self.settings.template_path),
                    reference_path=Path(self.settings.reference_path),
                    output_dir=Path(self.settings.output_dir),
                )
                self.on_log(f"{file_path.name}: 新フォーマット 生成完成")
            except Exception as e:
                self.on_log(f"{file_path.name}: 新フォーマット 生成失败 {e}")
        return all_records
```

并把 `run()` 中对应内联代码替换为:

```python
            files = find_excel_files(self.folder)
            all_records = self._extract_records(files)
            if self._cancel:
                return
            if all_records:
                path = write_output_excel(all_records, self.settings.output_dir)
                self.on_log(f"抽出結果 Excel: {path}")
            self.on_progress(100, "完成")
            self.on_done(all_records)
```

运行 `pytest tests/ui/test_analyze_task.py -v` 确认仍 PASS(2 passed)后再继续。

- [ ] **Step 2: 写 MergeTask 失败测试**

Create `tests/ui/test_merge_task.py`:

```python
from pathlib import Path
from unittest.mock import MagicMock, patch

from ifmerge_gui.ui.tasks.merge_task import MergeTask


def _make_callbacks():
    return {
        "on_progress": MagicMock(),
        "on_log": MagicMock(),
        "on_done": MagicMock(),
        "on_failed": MagicMock(),
    }


def test_merge_task_no_records_skips_merge(tmp_path):
    # 文件夹无 Excel → 解析得 0 records → 不调 submit_merge,on_done([])
    client = MagicMock()
    settings = MagicMock(output_dir=str(tmp_path), default_threshold=0.8,
                         default_mode="max", merged_template_path="x.xlsm")
    cbs = _make_callbacks()

    task = MergeTask(folder=tmp_path, threshold=0.8, mode="max",
                     client=client, settings=settings, **cbs)
    task.run()

    client.submit_merge.assert_not_called()
    cbs["on_failed"].assert_not_called()
    cbs["on_done"].assert_called_once()


def test_merge_task_to_camel_maps_fields():
    from ifmerge_gui.ui.tasks.merge_task import to_camel
    out = to_camel({"document_number": "D1", "if_name": "IF", "item_id": "I"})
    assert out == {"documentNumber": "D1", "ifName": "IF", "itemId": "I"}
```

- [ ] **Step 3: 运行测试确认失败**

Run: `pytest tests/ui/test_merge_task.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'ifmerge_gui.ui.tasks.merge_task'`

- [ ] **Step 4: 实现 merge_task.py**

Create `ifmerge_gui/ui/tasks/merge_task.py`:

```python
"""合并后台任务(threading)。

流程:递归扫描原始 Excel → (复用解析)得到完整 records → POST /merge → poll
       → get result → 生成 グルーピング結果 / 矩阵 / 模板
逻辑迁移自旧 workers/merge_worker.py;输入改为原始 Excel 文件夹。
"""

import logging
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from ifmerge_gui.api.client import CapApiClient
from ifmerge_gui.api.exceptions import ApiException
from ifmerge_gui.config.settings import Settings
from ifmerge_gui.core.grouping_writer import write_grouping_result
from ifmerge_gui.core.matrix_writer import write_matrices_from_json
from ifmerge_gui.core.template_filler import fill_groups_from_json
from ifmerge_gui.ui.tasks.analyze_task import AnalyzeTask
from ifmerge_gui.ui.utils.fs import find_excel_files

logger = logging.getLogger('ifmerge_gui.ui.tasks.merge')

_CAMEL = {
    'document_number': 'documentNumber', 'if_name': 'ifName',
    'ebs_table_name': 'ebsTableName', 'ebs_table_id': 'ebsTableId',
    'item_id': 'itemId', 'item_name': 'itemName', 'digit_count': 'digitCount',
    'item_description': 'itemDescription', 'data_type': 'dataType',
    'digit_decimal': 'digitDecimal', 'dev_type': 'devType', 'is_key': 'isKey',
    'required': 'required', 'remarks': 'remarks',
}


def to_camel(d: dict) -> dict:
    """snake_case dataclass → camelCase JSON。"""
    return {_CAMEL.get(k, k): v for k, v in d.items()}


class MergeTask(threading.Thread):

    def __init__(self, folder: Path, threshold: float, mode: str,
                 client: CapApiClient, settings: Settings,
                 on_progress: Callable[[int, str], None],
                 on_log: Callable[[str], None],
                 on_done: Callable[[dict], None],
                 on_failed: Callable[[Exception], None]):
        super().__init__(daemon=True)
        self.folder = Path(folder)
        self.threshold = threshold
        self.mode = mode
        self.client = client
        self.settings = settings
        self.on_progress = on_progress
        self.on_log = on_log
        self.on_done = on_done
        self.on_failed = on_failed
        self._cancel = False
        self._extractor = None

    def cancel(self) -> None:
        self._cancel = True
        if self._extractor is not None:
            self._extractor.cancel()  # 传播取消到正在跑的解析阶段

    def run(self) -> None:
        try:
            # ① 复用解析逻辑:原始 Excel 文件夹 → 完整 records
            self._extractor = AnalyzeTask(
                folder=self.folder, client=self.client, settings=self.settings,
                on_progress=self.on_progress, on_log=self.on_log,
                on_done=lambda *_: None, on_failed=lambda *_: None,
            )
            extractor = self._extractor
            if self._cancel:  # 已在 start 前取消
                extractor.cancel()
            files = find_excel_files(self.folder)
            records = extractor._extract_records(files)
            if self._cancel:
                self.on_log("用户取消")
                self.on_done({})
                return
            if not records:
                self.on_log("没有可合并的 records")
                self.on_progress(100, "完成")
                self.on_done({})
                return

            # ② 提交 merge
            self.on_log(f"合并任务提交:{len(records)} records, "
                        f"threshold={self.threshold}, mode={self.mode}")
            records_json = [to_camel(asdict(r)) for r in records]
            job = self.client.submit_merge(
                records=records_json,
                options={"threshold": self.threshold, "mode": self.mode,
                         "model": self.settings.llm_model},
            )
            self.on_log(f"Merge Job {job.id} 提交成功")

            self.client.wait_for_job(
                job_id=job.id, service="merges",
                on_progress=lambda p, phase: self.on_progress(p, phase),
                timeout_seconds=600, should_cancel=lambda: self._cancel,
            )

            # ③ 取结果
            result = self.client.get_merge_result(job.id)
            self.on_log(f"合并完成: {len(result.groups)} groups, "
                        f"{len(result.similarityMatrices)} matrices")
            result_dict = result.model_dump()
            output_dir = Path(self.settings.output_dir)

            try:
                p = write_grouping_result(result_dict, output_dir)
                self.on_log(f"グルーピング結果: {p.name}")
            except Exception as e:
                self.on_log(f"⚠ グルーピング結果 生成失败: {e}")
            try:
                paths = write_matrices_from_json(
                    result_dict.get('similarityMatrices', []), output_dir)
                self.on_log(f"類似度マトリックス: {len(paths)} 个")
            except Exception as e:
                self.on_log(f"⚠ 類似度マトリックス 生成失败: {e}")
            try:
                tpl = fill_groups_from_json(
                    result_dict.get('groups', []),
                    template_path=self.settings.merged_template_path,
                    output_dir=output_dir)
                self.on_log(f"合并模板: {len(tpl)} 个")
            except Exception as e:
                self.on_log(f"⚠ 合并模板 生成失败: {e}")

            self.on_progress(100, "完成")
            self.on_done(result_dict)

        except ApiException as e:
            logger.exception("Merge API failed")
            self.on_failed(e)
        except Exception as e:
            logger.exception("Merge task failed")
            self.on_failed(e)
```

- [ ] **Step 5: 运行测试确认通过**

Run: `pytest tests/ui/test_merge_task.py tests/ui/test_analyze_task.py -v`
Expected: PASS(4 passed)

- [ ] **Step 6: Commit**

```bash
git add ifmerge_gui/ui/tasks/ tests/ui/test_merge_task.py
git commit -m "feat: MergeTask threading 版(先解析后合并)+ AnalyzeTask 抽出 _extract_records"
```

---

## Task 6: file_input widget

**Files:**
- Create: `ifmerge_gui/ui/widgets/__init__.py`
- Create: `ifmerge_gui/ui/widgets/file_input.py`

CustomTkinter widget,无单测(冒烟测试见 Task 13)。职责单一:展示「选择文件夹」按钮 + 路径 + 递归 Excel 计数,选中后回调通知页面。

- [ ] **Step 1: 实现 file_input.py**

Create `ifmerge_gui/ui/widgets/__init__.py`(空文件)。
Create `ifmerge_gui/ui/widgets/file_input.py`:

```python
"""文件输入块:选择文件夹 + 显示路径 + 递归 Excel 计数。"""

from pathlib import Path
from tkinter import filedialog
from typing import Callable, Optional

import customtkinter as ctk

from ifmerge_gui.ui.utils.fs import find_excel_files


class FileInput(ctk.CTkFrame):

    def __init__(self, master, on_change: Callable[[Optional[Path]], None]):
        super().__init__(master)
        self._on_change = on_change
        self._folder: Optional[Path] = None

        ctk.CTkLabel(self, text="文件输入", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", padx=8, pady=(6, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=6)
        self.btn = ctk.CTkButton(row, text="📁 选择文件夹", width=120,
                                 command=self._choose)
        self.btn.pack(side="left")
        self.lbl_path = ctk.CTkLabel(row, text="未选择", anchor="w")
        self.lbl_path.pack(side="left", fill="x", expand=True, padx=8)
        self.lbl_count = ctk.CTkLabel(self, text="", anchor="w", text_color="gray")
        self.lbl_count.pack(fill="x", padx=8, pady=(0, 6))

    def _choose(self):
        path = filedialog.askdirectory(title="选择 EBS 接口设计书文件夹")
        if not path:
            return
        self._folder = Path(path)
        n = len(find_excel_files(self._folder))
        self.lbl_path.configure(text=str(self._folder))
        self.lbl_count.configure(text=f"递归找到 {n} 个 Excel")
        self._on_change(self._folder)

    def folder(self) -> Optional[Path]:
        return self._folder

    def set_enabled(self, enabled: bool):
        self.btn.configure(state="normal" if enabled else "disabled")
```

- [ ] **Step 2: 验证可导入(需要显示环境时跳过实例化)**

Run: `python3 -c "import ifmerge_gui.ui.widgets.file_input"`
Expected: 无 ImportError(仅导入,不实例化,无需显示器)。

- [ ] **Step 3: Commit**

```bash
git add ifmerge_gui/ui/widgets/__init__.py ifmerge_gui/ui/widgets/file_input.py
git commit -m "feat: FileInput widget 文件夹选择+递归计数"
```

---

## Task 7: file_output widget

**Files:**
- Create: `ifmerge_gui/ui/widgets/file_output.py`

- [ ] **Step 1: 实现 file_output.py**

Create `ifmerge_gui/ui/widgets/file_output.py`:

```python
"""文件输出块:显示输出目录路径 + 打开文件夹按钮。"""

from pathlib import Path

import customtkinter as ctk

from ifmerge_gui.ui.utils.fs import open_folder


class FileOutput(ctk.CTkFrame):

    def __init__(self, master, output_dir: Path):
        super().__init__(master)
        self._output_dir = Path(output_dir)

        ctk.CTkLabel(self, text="文件输出", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", padx=8, pady=(6, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=6)
        self.lbl = ctk.CTkLabel(row, text=f"输出: {self._output_dir}", anchor="w")
        self.lbl.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(row, text="📂 打开文件夹", width=120,
                      command=self._open).pack(side="right")

    def _open(self):
        open_folder(self._output_dir)

    def set_output_dir(self, output_dir: Path):
        self._output_dir = Path(output_dir)
        self.lbl.configure(text=f"输出: {self._output_dir}")
```

- [ ] **Step 2: 验证可导入**

Run: `python3 -c "import ifmerge_gui.ui.widgets.file_output"`
Expected: 无 ImportError。

- [ ] **Step 3: Commit**

```bash
git add ifmerge_gui/ui/widgets/file_output.py
git commit -m "feat: FileOutput widget 输出路径+打开文件夹"
```

---

## Task 8: progress_log widget

**Files:**
- Create: `ifmerge_gui/ui/widgets/progress_log.py`

进度条值域 0.0–1.0(后台传 0–100,这里除以 100)。日志框只追加。

- [ ] **Step 1: 实现 progress_log.py**

Create `ifmerge_gui/ui/widgets/progress_log.py`:

```python
"""进度 / 日志块:进度条 + 阶段文本 + 滚动日志。"""

import customtkinter as ctk


class ProgressLog(ctk.CTkFrame):

    def __init__(self, master):
        super().__init__(master)
        ctk.CTkLabel(self, text="进度 / 日志", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", padx=8, pady=(6, 0))

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=8, pady=4)
        self.bar = ctk.CTkProgressBar(top)
        self.bar.set(0)
        self.bar.pack(side="left", fill="x", expand=True)
        self.lbl_phase = ctk.CTkLabel(top, text="待机", width=180, anchor="w")
        self.lbl_phase.pack(side="left", padx=8)

        self.log = ctk.CTkTextbox(self, height=160)
        self.log.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        self.log.configure(state="disabled")

    def reset(self):
        self.bar.set(0)
        self.lbl_phase.configure(text="待机")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")

    def set_progress(self, percent: int, phase: str):
        self.bar.set(max(0.0, min(1.0, percent / 100.0)))
        if phase:
            self.lbl_phase.configure(text=phase)

    def append_log(self, msg: str):
        self.log.configure(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def set_finished(self):
        self.bar.set(1.0)
        self.lbl_phase.configure(text="✓ 完成")

    def set_failed(self):
        self.lbl_phase.configure(text="✗ 失败")
```

- [ ] **Step 2: 验证可导入**

Run: `python3 -c "import ifmerge_gui.ui.widgets.progress_log"`
Expected: 无 ImportError。

- [ ] **Step 3: Commit**

```bash
git add ifmerge_gui/ui/widgets/progress_log.py
git commit -m "feat: ProgressLog widget 进度条(0-1)+滚动日志"
```

---

## Task 9: base_page(通用页:输入+输出+执行+进度日志 + 线程编排)

**Files:**
- Create: `ifmerge_gui/ui/pages/__init__.py`
- Create: `ifmerge_gui/ui/pages/base_page.py`

抽象基类:组装四个行块,统一线程回调经 `self.after(0, ...)` 调度回主线程。
子类只需实现 `_create_task(folder)`(返回一个已注入回调的 Thread 任务)和提供输出目录、执行按钮文案。

- [ ] **Step 1: 实现 base_page.py**

Create `ifmerge_gui/ui/pages/__init__.py`(空文件)。
Create `ifmerge_gui/ui/pages/base_page.py`:

```python
"""页面抽象基类:文件输入 + 文件输出 + 执行 + 进度日志,统一线程编排。"""

from pathlib import Path
from typing import Optional

import customtkinter as ctk

from ifmerge_gui.ui.widgets.file_input import FileInput
from ifmerge_gui.ui.widgets.file_output import FileOutput
from ifmerge_gui.ui.widgets.progress_log import ProgressLog


class BasePage(ctk.CTkFrame):
    """子类需重写 run_button_text() 和 create_task(folder)。"""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self._task = None
        self._folder: Optional[Path] = None

        self.file_input = FileInput(self, on_change=self._on_folder_change)
        self.file_input.pack(fill="x", padx=10, pady=(10, 4))

        self.file_output = FileOutput(self, output_dir=self.output_dir())
        self.file_output.pack(fill="x", padx=10, pady=4)

        exec_frame = ctk.CTkFrame(self)
        exec_frame.pack(fill="x", padx=10, pady=4)
        self.btn_run = ctk.CTkButton(exec_frame, text=self.run_button_text(),
                                     command=self._start, state="disabled")
        self.btn_run.pack(side="left", padx=8, pady=8)
        self.btn_cancel = ctk.CTkButton(exec_frame, text="取消", width=80,
                                        command=self._cancel, state="disabled")
        self.btn_cancel.pack(side="left", pady=8)

        self.progress_log = ProgressLog(self)
        self.progress_log.pack(fill="both", expand=True, padx=10, pady=(4, 10))

    # ── 子类重写 ──
    def run_button_text(self) -> str:
        raise NotImplementedError

    def output_dir(self) -> Path:
        raise NotImplementedError

    def create_task(self, folder: Path):
        """返回一个未 start 的 Thread 任务;回调用 self._cb_* 系列。"""
        raise NotImplementedError

    # ── 内部 ──
    def _on_folder_change(self, folder: Optional[Path]):
        self._folder = folder
        self.btn_run.configure(state="normal" if folder else "disabled")

    def _start(self):
        if not self._folder:
            return
        self.progress_log.reset()
        self._set_running(True)
        self._task = self.create_task(self._folder)
        self._task.start()

    def _cancel(self):
        if self._task is not None:
            self._task.cancel()

    def _set_running(self, running: bool):
        self.btn_run.configure(state="disabled" if running else "normal")
        self.btn_cancel.configure(state="normal" if running else "disabled")
        self.file_input.set_enabled(not running)

    # ── 线程安全回调(经 after 调度回主线程)──
    def _cb_progress(self, percent: int, phase: str):
        self.after(0, lambda: self.progress_log.set_progress(percent, phase))

    def _cb_log(self, msg: str):
        self.after(0, lambda: self.progress_log.append_log(msg))

    def _cb_done(self, result):
        def finish():
            self.progress_log.set_finished()
            self._set_running(False)
        self.after(0, finish)

    def _cb_failed(self, exc: Exception):
        def fail():
            self.progress_log.set_failed()
            self.progress_log.append_log(f"✗ 失败: {type(exc).__name__}: {exc}")
            self._set_running(False)
        self.after(0, fail)
```

- [ ] **Step 2: 验证可导入**

Run: `python3 -c "import ifmerge_gui.ui.pages.base_page"`
Expected: 无 ImportError。

- [ ] **Step 3: Commit**

```bash
git add ifmerge_gui/ui/pages/__init__.py ifmerge_gui/ui/pages/base_page.py
git commit -m "feat: BasePage 通用页(四行块+线程 after 调度)"
```

---

## Task 10: analyze_page 与 merge_page

**Files:**
- Create: `ifmerge_gui/ui/pages/analyze_page.py`
- Create: `ifmerge_gui/ui/pages/merge_page.py`

- [ ] **Step 1: 实现 analyze_page.py**

Create `ifmerge_gui/ui/pages/analyze_page.py`:

```python
"""解析页。"""

from pathlib import Path

from ifmerge_gui.ui.pages.base_page import BasePage
from ifmerge_gui.ui.tasks.analyze_task import AnalyzeTask


class AnalyzePage(BasePage):

    def run_button_text(self) -> str:
        return "▶ 开始解析"

    def output_dir(self) -> Path:
        return Path(self.app.settings.output_dir) / "extracted"

    def create_task(self, folder: Path):
        return AnalyzeTask(
            folder=folder, client=self.app.client, settings=self.app.settings,
            on_progress=self._cb_progress, on_log=self._cb_log,
            on_done=self._cb_done, on_failed=self._cb_failed,
        )
```

- [ ] **Step 2: 实现 merge_page.py**

Create `ifmerge_gui/ui/pages/merge_page.py`:

```python
"""合并页。"""

from pathlib import Path

from ifmerge_gui.ui.pages.base_page import BasePage
from ifmerge_gui.ui.tasks.merge_task import MergeTask


class MergePage(BasePage):

    def run_button_text(self) -> str:
        return "▶ 开始合并"

    def output_dir(self) -> Path:
        return Path(self.app.settings.output_dir)

    def create_task(self, folder: Path):
        return MergeTask(
            folder=folder,
            threshold=self.app.settings.default_threshold,
            mode=self.app.settings.default_mode,
            client=self.app.client, settings=self.app.settings,
            on_progress=self._cb_progress, on_log=self._cb_log,
            on_done=self._cb_done, on_failed=self._cb_failed,
        )
```

- [ ] **Step 3: 验证可导入**

Run: `python3 -c "import ifmerge_gui.ui.pages.analyze_page, ifmerge_gui.ui.pages.merge_page"`
Expected: 无 ImportError。

- [ ] **Step 4: Commit**

```bash
git add ifmerge_gui/ui/pages/analyze_page.py ifmerge_gui/ui/pages/merge_page.py
git commit -m "feat: AnalyzePage / MergePage"
```

---

## Task 11: 设置对话框(CTkToplevel,精简+折叠高级)

**Files:**
- Create: `ifmerge_gui/ui/dialogs/__init__.py`
- Create: `ifmerge_gui/ui/dialogs/settings_dialog.py`

- [ ] **Step 1: 实现 settings_dialog.py**

Create `ifmerge_gui/ui/dialogs/__init__.py`(空文件)。
Create `ifmerge_gui/ui/dialogs/settings_dialog.py`:

```python
"""设置对话框(CTkToplevel):精简项 + 折叠高级设置。"""

from tkinter import messagebox

import customtkinter as ctk

from ifmerge_gui.config.settings import Settings


class SettingsDialog(ctk.CTkToplevel):

    def __init__(self, master, settings: Settings, on_saved):
        super().__init__(master)
        self.settings = settings
        self._on_saved = on_saved
        self.title("设置")
        self.geometry("560x520")
        self.grab_set()  # 模态
        self._advanced_visible = False
        self._build()

    def _row(self, parent, label, value, show=None):
        ctk.CTkLabel(parent, text=label, anchor="w").pack(fill="x", padx=12, pady=(8, 0))
        entry = ctk.CTkEntry(parent, show=show)
        entry.insert(0, value or "")
        entry.pack(fill="x", padx=12)
        return entry

    def _build(self):
        scroll = ctk.CTkScrollableFrame(self)
        scroll.pack(fill="both", expand=True, padx=8, pady=8)

        # ── 精简主区 ──
        self.ed_url = self._row(scroll, "后端地址 (CAP URL)", self.settings.cap_base_url)
        ctk.CTkButton(scroll, text="测试连接", command=self._test).pack(
            anchor="w", padx=12, pady=6)

        ctk.CTkLabel(scroll, text="大模型", anchor="w").pack(fill="x", padx=12, pady=(8, 0))
        self.opt_model = ctk.CTkOptionMenu(scroll, values=list(self.settings.llm_models))
        self.opt_model.set(self.settings.llm_model)
        self.opt_model.pack(fill="x", padx=12)

        # ── 折叠高级 ──
        self.btn_adv = ctk.CTkButton(scroll, text="▸ 高级设置",
                                     fg_color="transparent", anchor="w",
                                     command=self._toggle_advanced)
        self.btn_adv.pack(fill="x", padx=12, pady=(12, 0))
        self.adv = ctk.CTkFrame(scroll)
        self.ed_output = self._row(self.adv, "输出目录", self.settings.output_dir)
        self.ed_ref = self._row(self.adv, "参考主数据", self.settings.reference_path)
        self.ed_tpl = self._row(self.adv, "抽出模板", self.settings.template_path)
        self.ed_merged = self._row(self.adv, "合并模板 xlsm", self.settings.merged_template_path)
        self.ed_token = self._row(self.adv, "XSUAA Token URL", self.settings.xsuaa_token_url)
        self.ed_cid = self._row(self.adv, "Client ID", self.settings.client_id)
        self.ed_secret = self._row(self.adv, "Client Secret", self.settings.client_secret, show="*")
        self.ed_threshold = self._row(self.adv, "相似度阈值", str(self.settings.default_threshold))
        self.ed_mode = self._row(self.adv, "相似度模式 (max/avg)", self.settings.default_mode)
        self.ed_phase1 = self._row(self.adv, "Phase1 头部行数", str(self.settings.phase1_head_rows))
        self.ed_chunk = self._row(self.adv, "Chunk 最大行数", str(self.settings.max_chunk_rows))
        self.ed_timeout = self._row(self.adv, "HTTP 超时(秒)", str(self.settings.http_timeout))
        self.ed_poll = self._row(self.adv, "轮询间隔(秒)", str(self.settings.poll_interval))
        self.ed_log = self._row(self.adv, "日志级别", self.settings.log_level)

        # ── 按钮 ──
        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=12, pady=8)
        ctk.CTkButton(btns, text="保存", command=self._save).pack(side="right", padx=4)
        ctk.CTkButton(btns, text="取消", command=self.destroy,
                      fg_color="gray").pack(side="right", padx=4)

    def _toggle_advanced(self):
        self._advanced_visible = not self._advanced_visible
        if self._advanced_visible:
            self.adv.pack(fill="x", padx=12, pady=6)
            self.btn_adv.configure(text="▾ 高级设置")
        else:
            self.adv.pack_forget()
            self.btn_adv.configure(text="▸ 高级设置")

    def _test(self):
        from ifmerge_gui.api.client import CapApiClient
        client = CapApiClient(self.ed_url.get(), timeout=5)
        if client.health_check():
            messagebox.showinfo("测试连接", "✓ 连接成功")
        else:
            messagebox.showwarning("测试连接", "✗ 无法连接到 CAP。请检查 URL / 网络。")

    def _save(self):
        s = self.settings
        s.cap_base_url = self.ed_url.get()
        s.llm_model = self.opt_model.get()
        s.output_dir = self.ed_output.get()
        s.reference_path = self.ed_ref.get()
        s.template_path = self.ed_tpl.get()
        s.merged_template_path = self.ed_merged.get()
        s.xsuaa_token_url = self.ed_token.get()
        s.client_id = self.ed_cid.get()
        s.client_secret = self.ed_secret.get()
        s.default_threshold = float(self.ed_threshold.get())
        s.default_mode = self.ed_mode.get()
        s.phase1_head_rows = int(self.ed_phase1.get())
        s.max_chunk_rows = int(self.ed_chunk.get())
        s.http_timeout = int(self.ed_timeout.get())
        s.poll_interval = float(self.ed_poll.get())
        s.log_level = self.ed_log.get()
        self._on_saved(s)
        self.destroy()
```

- [ ] **Step 2: 验证可导入**

Run: `python3 -c "import ifmerge_gui.ui.dialogs.settings_dialog"`
Expected: 无 ImportError。

- [ ] **Step 3: Commit**

```bash
git add ifmerge_gui/ui/dialogs/
git commit -m "feat: SettingsDialog(CTkToplevel,精简项+折叠高级+大模型)"
```

---

## Task 12: 主应用 app.py + 入口 __main__.py

**Files:**
- Create: `ifmerge_gui/ui/app.py`
- Modify: `ifmerge_gui/__main__.py`

- [ ] **Step 1: 实现 app.py**

Create `ifmerge_gui/ui/app.py`:

```python
"""CTk 主应用:侧栏导航(解析/合并)+ 页面切换 + 设置入口。"""

import logging

import customtkinter as ctk

from ifmerge_gui.api.auth import OAuth2Auth
from ifmerge_gui.api.client import CapApiClient
from ifmerge_gui.config.settings import Settings
from ifmerge_gui.ui.dialogs.settings_dialog import SettingsDialog
from ifmerge_gui.ui.pages.analyze_page import AnalyzePage
from ifmerge_gui.ui.pages.merge_page import MergePage

logger = logging.getLogger('ifmerge_gui.ui.app')


class IFMergeApp(ctk.CTk):

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.client = self._build_client()

        self.title("IFmerge — EBS 接口设计书 解析・合并工具")
        self.geometry("1100x720")
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_pages()
        self.show_page("analyze")

    def _build_client(self) -> CapApiClient:
        auth = OAuth2Auth(
            token_url=self.settings.xsuaa_token_url,
            client_id=self.settings.client_id,
            client_secret=self.settings.client_secret,
        )
        return CapApiClient(
            base_url=self.settings.cap_base_url, auth=auth,
            timeout=self.settings.http_timeout,
            poll_interval=self.settings.poll_interval,
        )

    def _build_sidebar(self):
        bar = ctk.CTkFrame(self, width=160, corner_radius=0)
        bar.grid(row=0, column=0, sticky="nsew")
        bar.grid_rowconfigure(3, weight=1)  # 把设置推到底部

        ctk.CTkLabel(bar, text="IFmerge", font=ctk.CTkFont(size=18, weight="bold")
                     ).grid(row=0, column=0, padx=16, pady=(16, 12))
        self.btn_analyze = ctk.CTkButton(bar, text="▶ 解析",
                                         command=lambda: self.show_page("analyze"))
        self.btn_analyze.grid(row=1, column=0, padx=16, pady=6, sticky="ew")
        self.btn_merge = ctk.CTkButton(bar, text="▶ 合并",
                                       command=lambda: self.show_page("merge"))
        self.btn_merge.grid(row=2, column=0, padx=16, pady=6, sticky="ew")

        ctk.CTkButton(bar, text="⚙ 设置", fg_color="gray",
                      command=self._open_settings
                      ).grid(row=4, column=0, padx=16, pady=16, sticky="ew")

    def _build_pages(self):
        self.pages = {
            "analyze": AnalyzePage(self, self),
            "merge": MergePage(self, self),
        }

    def show_page(self, name: str):
        for p in self.pages.values():
            p.grid_forget()
        self.pages[name].grid(row=0, column=1, sticky="nsew")

    def _open_settings(self):
        SettingsDialog(self, self.settings, on_saved=self._on_settings_saved)

    def _on_settings_saved(self, settings: Settings):
        self.settings = settings
        self.client = self._build_client()
        # 刷新各页输出目录显示
        self.pages["analyze"].file_output.set_output_dir(
            self.pages["analyze"].output_dir())
        self.pages["merge"].file_output.set_output_dir(
            self.pages["merge"].output_dir())
```

- [ ] **Step 2: 改写 __main__.py**

替换 `ifmerge_gui/__main__.py` 全文为:

```python
"""IFmerge GUI 程序入口。

启动方式:
    python -m ifmerge_gui
    或:
    ifmerge-gui   (通过 pyproject scripts)
"""

from ifmerge_gui.config.settings import Settings
from ifmerge_gui.ui.app import IFMergeApp
from ifmerge_gui.utils.logger import setup_logger


def main():
    settings = Settings.load()
    setup_logger(level=settings.log_level)
    app = IFMergeApp(settings)
    app.mainloop()


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: 验证可导入(无显示器时只导入不实例化)**

Run: `python3 -c "import ifmerge_gui.ui.app; import ifmerge_gui.__main__"`
Expected: 无 ImportError。

- [ ] **Step 4: Commit**

```bash
git add ifmerge_gui/ui/app.py ifmerge_gui/__main__.py
git commit -m "feat: IFMergeApp 侧栏导航主应用 + 入口改 CTk"
```

---

## Task 13: 删除旧 PyQt6 UI 并冒烟测试

**Files:**
- Delete: `ifmerge_gui/ui/main_window.py`
- Delete: `ifmerge_gui/ui/panels/`(整个目录)
- Delete: `ifmerge_gui/ui/workers/`(整个目录)

- [ ] **Step 1: 删除旧文件**

```bash
git rm ifmerge_gui/ui/main_window.py
git rm -r ifmerge_gui/ui/panels ifmerge_gui/ui/workers
```

- [ ] **Step 2: 确认无残留 PyQt6 引用**

Run: `grep -rn "PyQt6\|pyqtSignal\|QThread\|QWidget" ifmerge_gui/ || echo "CLEAN"`
Expected: 打印 `CLEAN`(无任何残留)。

- [ ] **Step 3: 跑全部单测**

Run: `pytest tests/ -v`
Expected: 全部 PASS(Task 2–5 的 ui 测试 + 既有 core 测试),无 PyQt6 相关 import 错误。

- [ ] **Step 4: 手动冒烟测试(需图形环境)**

Run: `python3 -m ifmerge_gui`
逐项确认:
1. 窗口打开,左侧栏有「解析」「合并」按钮,左下角有「⚙ 设置」。
2. 默认显示解析页;点「合并」切换到合并页;布局为上下四行块(文件输入/文件输出/执行/进度日志)。
3. 解析页点「📁 选择文件夹」弹出资源管理器;选含 Excel 的文件夹后显示路径与「递归找到 N 个 Excel」,执行按钮变可用。
4. 文件输出块点「📂 打开文件夹」能打开对应输出目录。
5. 点「⚙ 设置」弹出对话框:主区有后端地址+测试连接+大模型下拉;点「▸ 高级设置」展开路径/算法/认证等;保存后输出目录显示同步刷新。
6. (后端可用时)点「开始解析」进度条与日志实时滚动,完成后显示「✓ 完成」;「取消」按钮在运行中可用。

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "chore: 删除旧 PyQt6 UI(main_window/panels/workers)"
```

---

## Task 14: 文档与收尾

**Files:**
- Modify: `README.md`(如提及 PyQt6 则更新为 CustomTkinter)
- Modify: `.env.example`(如需,补充 `LLM_MODEL`)

- [ ] **Step 1: 更新 README 技术栈描述**

检查 `README.md`,把任何 "PyQt6" 字样改为 "CustomTkinter";若有界面截图/功能描述,更新为侧栏导航 + 解析/合并两页。

- [ ] **Step 2: 补充 .env.example**

在 `.env.example` 末尾追加一行(若尚无):

```
LLM_MODEL=gpt-4o
```

- [ ] **Step 3: Commit**

```bash
git add README.md .env.example
git commit -m "docs: 更新 README/.env.example 为 CustomTkinter"
```

---

## 完成标准

- `grep -rn "PyQt6" ifmerge_gui/` 无结果。
- `pytest tests/ -v` 全绿。
- `python3 -m ifmerge_gui` 能启动,侧栏切换、文件夹选择、设置对话框、解析/合并流程冒烟通过。
