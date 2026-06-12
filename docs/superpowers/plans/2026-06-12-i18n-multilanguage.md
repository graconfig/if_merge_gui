# 多语言 (i18n) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 给 IFmerge GUI 增加中文/日文/英文三语支持,界面、运行日志、phase 描述全覆盖,设置里实时切换,默认中文,语言选择持久化到用户配置文件。

**Architecture:** 新增 `i18n` 模块(Translator 单例 + JSON locale 文件 + 用户配置持久化)。所有用户可见字面量改为 `t("key", **kwargs)`。切换语言时 `IFMergeApp.set_language()` 重建侧栏+页面实现实时刷新(清空当前页面状态,已认可)。`phase_text` 与任务日志消息也走 `t()`。

**Tech Stack:** Python 3.12, CustomTkinter, JSON, pytest。无新增第三方依赖。

**环境说明:** 本环境未装 `customtkinter`/`pandas`/`xlrd`,UI 文件用 `py_compile` 校验,不做 import 验证;`i18n`/`phase_text` 纯逻辑单测可直接 `pytest` 运行(不 import 上述库)。

---

## File Structure

新增:
- `ifmerge_gui/i18n/__init__.py` — Translator 单例 + 模块级 `t()` + `translator`
- `ifmerge_gui/i18n/locales/zh.json` / `ja.json` / `en.json` — key→文本
- `tests/ui/test_i18n.py` — Translator 行为 + locale key 一致性

修改(字面量 → `t()`):
- `ifmerge_gui/__main__.py` — 启动时已由 Translator 自动读持久化语言(无需显式调用)
- `ifmerge_gui/ui/app.py` — title/sidebar + `set_language()` 重建
- `ifmerge_gui/ui/pages/base_page.py` — run 按钮、progress/日志保存消息
- `ifmerge_gui/ui/pages/analyze_page.py` / `merge_page.py` — 按钮文本 key
- `ifmerge_gui/ui/widgets/file_input.py` / `file_output.py` / `progress_log.py`
- `ifmerge_gui/ui/dialogs/settings_dialog.py` — 全部标签 + 语言下拉
- `ifmerge_gui/ui/dialogs/log_viewer.py`
- `ifmerge_gui/ui/tasks/analyze_task.py` / `merge_task.py` — 日志消息
- `ifmerge_gui/ui/utils/phase_text.py` — 用 `t()`
- `tests/ui/test_phase_text.py` — 按语言断言

**Key 命名空间:** `app.* sidebar.* page.* input.* output.* progress.* settings.* logviewer.* log.* phase.*`

---

## Task 1: i18n 模块 + Translator + zh.json + 测试

**Files:**
- Create: `ifmerge_gui/i18n/__init__.py`
- Create: `ifmerge_gui/i18n/locales/zh.json`
- Test: `tests/ui/test_i18n.py`

- [ ] **Step 1: 写失败测试**

Create `tests/ui/test_i18n.py`:

```python
import json
from pathlib import Path

from ifmerge_gui.i18n import Translator, _LOCALES_DIR


def _tr(tmp_path, lang="zh"):
    tr = Translator(config_path=tmp_path / "config.json")
    tr.set_language(lang)
    return tr


def test_default_language_is_zh(tmp_path):
    tr = Translator(config_path=tmp_path / "config.json")
    assert tr.current() == "zh"


def test_lookup_and_switch(tmp_path):
    tr = _tr(tmp_path, "zh")
    assert tr.t("sidebar.analyze") == "▶ 解析"
    tr.set_language("en")
    assert tr.t("sidebar.analyze") == "▶ Analyze"


def test_format_interpolation(tmp_path):
    tr = _tr(tmp_path, "zh")
    assert tr.t("log.start_file", name="a.xlsx") == "开始处理 a.xlsx"


def test_missing_key_falls_back_to_key(tmp_path):
    tr = _tr(tmp_path, "zh")
    assert tr.t("nonexistent.key") == "nonexistent.key"


def test_set_language_persists(tmp_path):
    cfg = tmp_path / "config.json"
    Translator(config_path=cfg).set_language("ja")
    assert Translator(config_path=cfg).current() == "ja"


def test_invalid_language_ignored(tmp_path):
    tr = _tr(tmp_path, "zh")
    tr.set_language("fr")  # 不支持
    assert tr.current() == "zh"


def test_all_locales_have_same_keys():
    locales = {}
    for lang in ("zh", "ja", "en"):
        locales[lang] = json.loads(
            (_LOCALES_DIR / f"{lang}.json").read_text(encoding="utf-8"))
    zh_keys = set(locales["zh"])
    for lang in ("ja", "en"):
        missing = zh_keys - set(locales[lang])
        extra = set(locales[lang]) - zh_keys
        assert not missing, f"{lang} 缺 key: {missing}"
        assert not extra, f"{lang} 多 key: {extra}"
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python3 -m pytest tests/ui/test_i18n.py -q`
Expected: FAIL — `ModuleNotFoundError: No module named 'ifmerge_gui.i18n'`

- [ ] **Step 3: 实现 i18n/__init__.py**

Create `ifmerge_gui/i18n/__init__.py`:

```python
"""多语言(i18n):Translator 单例 + JSON locale + 用户配置持久化。"""

import json
from pathlib import Path

_LOCALES_DIR = Path(__file__).parent / "locales"
_CONFIG_PATH = Path.home() / ".ifmerge" / "config.json"
_DEFAULT_LANG = "zh"
AVAILABLE = {"zh": "中文", "ja": "日本語", "en": "English"}


class Translator:
    def __init__(self, locales_dir=_LOCALES_DIR, config_path=_CONFIG_PATH,
                 default_lang=_DEFAULT_LANG):
        self._locales_dir = Path(locales_dir)
        self._config_path = Path(config_path)
        self._default = default_lang
        self._cache: dict[str, dict] = {}
        self._lang = self._load_saved_language()

    # ── 查询 ──
    def current(self) -> str:
        return self._lang

    def available(self) -> dict:
        return dict(AVAILABLE)

    def t(self, key: str, **kwargs) -> str:
        s = self._locale(self._lang).get(key)
        if s is None:
            s = self._locale(self._default).get(key, key)
        if kwargs:
            try:
                return s.format(**kwargs)
            except Exception:
                return s
        return s

    # ── 切换 + 持久化 ──
    def set_language(self, lang: str) -> None:
        if lang not in AVAILABLE:
            return
        self._lang = lang
        self._save_language(lang)

    # ── 内部 ──
    def _locale(self, lang: str) -> dict:
        if lang not in self._cache:
            path = self._locales_dir / f"{lang}.json"
            try:
                self._cache[lang] = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                self._cache[lang] = {}
        return self._cache[lang]

    def _load_saved_language(self) -> str:
        try:
            cfg = json.loads(self._config_path.read_text(encoding="utf-8"))
            if cfg.get("language") in AVAILABLE:
                return cfg["language"]
        except Exception:
            pass
        return self._default

    def _save_language(self, lang: str) -> None:
        try:
            self._config_path.parent.mkdir(parents=True, exist_ok=True)
            self._config_path.write_text(
                json.dumps({"language": lang}), encoding="utf-8")
        except Exception:
            pass


# 全局单例 + 便捷函数
translator = Translator()


def t(key: str, **kwargs) -> str:
    return translator.t(key, **kwargs)
```

- [ ] **Step 4: 实现 zh.json**

Create `ifmerge_gui/i18n/locales/zh.json`:

```json
{
  "app.title": "IFmerge — EBS 接口设计书 解析・合并工具",
  "sidebar.analyze": "▶ 解析",
  "sidebar.merge": "▶ 合并",
  "sidebar.logs": "📜 日志",
  "sidebar.settings": "⚙ 设置",
  "page.run_analyze": "▶ 开始解析",
  "page.run_merge": "▶ 开始合并",
  "page.cancel": "取消",
  "input.title": "文件输入",
  "input.choose_folder": "📁 选择文件夹",
  "input.unselected": "未选择",
  "input.folder_fmt": "📁 {path}",
  "output.title": "文件输出",
  "output.open": "📂 打开文件夹",
  "output.prefix": "输出: {dir}",
  "progress.title": "进度 / 日志",
  "progress.idle": "待机",
  "progress.done": "✓ 完成",
  "progress.failed": "✗ 失败",
  "settings.title": "设置",
  "settings.language": "语言 / Language",
  "settings.backend_url": "后端地址 (CAP URL)",
  "settings.test_conn": "测试连接",
  "settings.model": "大模型",
  "settings.advanced_show": "▸ 高级设置",
  "settings.advanced_hide": "▾ 高级设置",
  "settings.save": "保存",
  "settings.cancel": "取消",
  "settings.output_dir": "输出目录",
  "settings.reference": "参考主数据",
  "settings.template": "抽出模板",
  "settings.merged_template": "合并模板 xlsm",
  "settings.token_url": "XSUAA Token URL",
  "settings.client_id": "Client ID",
  "settings.client_secret": "Client Secret",
  "settings.threshold": "相似度阈值 (0.5–1.0)",
  "settings.mode": "相似度模式",
  "settings.phase1": "Phase1 头部行数",
  "settings.chunk": "Chunk 最大行数",
  "settings.timeout": "HTTP 超时(秒)",
  "settings.poll": "轮询间隔(秒)",
  "settings.log_level": "日志级别",
  "settings.test_ok": "✓ 连接成功",
  "settings.test_fail": "✗ 无法连接到 CAP。请检查 URL / 网络。",
  "logviewer.title": "执行日志",
  "logviewer.history": "历史日志(新→旧)",
  "logviewer.empty": "(暂无日志)",
  "logviewer.read_fail": "读取失败: {error}",
  "log.start_file": "开始处理 {name}",
  "log.empty_sheets": "{name}: 全 sheet 清洗后为空,跳过",
  "log.job_submitted": "{name}: Job {job} 提交成功",
  "log.extracted": "{name}: 抽出 {n} 条 records",
  "log.newformat_ok": "{name}: 新フォーマット 生成完成",
  "log.newformat_fail": "{name}: 新フォーマット 生成失败 {error}",
  "log.extracted_excel": "抽出結果 Excel: {path}",
  "log.cancelled": "用户取消",
  "log.no_records": "没有可合并的 records",
  "log.merge_submit": "合并任务提交:{n} records, threshold={threshold}, mode={mode}",
  "log.merge_job": "Merge Job {job} 提交成功",
  "log.merge_done": "合并完成: {groups} groups, {matrices} matrices",
  "log.grouping_ok": "グルーピング結果: {name}",
  "log.grouping_fail": "⚠ グルーピング結果 生成失败: {error}",
  "log.matrix_ok": "類似度マトリックス: {n} 个",
  "log.matrix_fail": "⚠ 類似度マトリックス 生成失败: {error}",
  "log.template_ok": "合并模板: {n} 个",
  "log.template_fail": "⚠ 合并模板 生成失败: {error}",
  "log.saved": "📜 日志已保存: {path}",
  "log.save_fail": "⚠ 日志保存失败: {error}",
  "log.failed": "✗ 失败: {type}: {error}",
  "phase.PENDING": "排队中,等待开始",
  "phase.PHASE1_RUNNING": "Phase 1:开始解析(抽出字段定义)",
  "phase.PHASE1_COMPLETED": "Phase 1:解析完成",
  "phase.BUILDING_RESULT": "正在构建输出结果",
  "phase.COMPLETED": "执行完成",
  "phase.AGGREGATING": "合并:聚合记录",
  "phase.CLASSIFYING": "合并:业务分类",
  "phase.GENERATING_IF_INFO": "合并:生成 IF 信息",
  "phase.SIMILARITY": "合并:计算相似度",
  "phase.PHASE2_CHUNK": "Phase 2:处理数据块 {i}/{n}",
  "phase.MERGING": "合并:模块 {module} / 场景 {scenario}"
}
```

- [ ] **Step 5: 运行测试(parity 测试会因缺 ja/en 失败,其余应通过)**

Run: `python3 -m pytest tests/ui/test_i18n.py -q -k "not all_locales"`
Expected: PASS(6 passed)。`test_all_locales_have_same_keys` 暂跳过(Task 2 补 ja/en 后再全绿)。

- [ ] **Step 6: Commit**

```bash
git add ifmerge_gui/i18n/__init__.py ifmerge_gui/i18n/locales/zh.json tests/ui/test_i18n.py
git commit -m "feat: i18n Translator + zh.json + 测试"
```

---

## Task 2: ja.json + en.json(补齐三语,parity 全绿)

**Files:**
- Create: `ifmerge_gui/i18n/locales/ja.json`
- Create: `ifmerge_gui/i18n/locales/en.json`

- [ ] **Step 1: 实现 ja.json**

Create `ifmerge_gui/i18n/locales/ja.json`:

```json
{
  "app.title": "IFmerge — EBS インターフェース設計書 解析・マージツール",
  "sidebar.analyze": "▶ 解析",
  "sidebar.merge": "▶ マージ",
  "sidebar.logs": "📜 ログ",
  "sidebar.settings": "⚙ 設定",
  "page.run_analyze": "▶ 解析開始",
  "page.run_merge": "▶ マージ開始",
  "page.cancel": "キャンセル",
  "input.title": "ファイル入力",
  "input.choose_folder": "📁 フォルダを選択",
  "input.unselected": "未選択",
  "input.folder_fmt": "📁 {path}",
  "output.title": "ファイル出力",
  "output.open": "📂 フォルダを開く",
  "output.prefix": "出力: {dir}",
  "progress.title": "進捗 / ログ",
  "progress.idle": "待機",
  "progress.done": "✓ 完了",
  "progress.failed": "✗ 失敗",
  "settings.title": "設定",
  "settings.language": "言語 / Language",
  "settings.backend_url": "バックエンド URL (CAP)",
  "settings.test_conn": "接続テスト",
  "settings.model": "AIモデル",
  "settings.advanced_show": "▸ 詳細設定",
  "settings.advanced_hide": "▾ 詳細設定",
  "settings.save": "保存",
  "settings.cancel": "キャンセル",
  "settings.output_dir": "出力ディレクトリ",
  "settings.reference": "参照マスタ",
  "settings.template": "抽出テンプレート",
  "settings.merged_template": "マージテンプレート xlsm",
  "settings.token_url": "XSUAA Token URL",
  "settings.client_id": "Client ID",
  "settings.client_secret": "Client Secret",
  "settings.threshold": "類似度しきい値 (0.5–1.0)",
  "settings.mode": "類似度モード",
  "settings.phase1": "Phase1 ヘッダ行数",
  "settings.chunk": "Chunk 最大行数",
  "settings.timeout": "HTTP タイムアウト(秒)",
  "settings.poll": "ポーリング間隔(秒)",
  "settings.log_level": "ログレベル",
  "settings.test_ok": "✓ 接続成功",
  "settings.test_fail": "✗ CAP に接続できません。URL / ネットワークを確認してください。",
  "logviewer.title": "実行ログ",
  "logviewer.history": "履歴ログ(新→旧)",
  "logviewer.empty": "(ログなし)",
  "logviewer.read_fail": "読み込み失敗: {error}",
  "log.start_file": "{name} の処理を開始",
  "log.empty_sheets": "{name}: 全シートが空のためスキップ",
  "log.job_submitted": "{name}: ジョブ {job} を送信",
  "log.extracted": "{name}: {n} 件のレコードを抽出",
  "log.newformat_ok": "{name}: 新フォーマット 生成完了",
  "log.newformat_fail": "{name}: 新フォーマット 生成失敗 {error}",
  "log.extracted_excel": "抽出結果 Excel: {path}",
  "log.cancelled": "ユーザーがキャンセルしました",
  "log.no_records": "マージ可能なレコードがありません",
  "log.merge_submit": "マージ送信:{n} records, threshold={threshold}, mode={mode}",
  "log.merge_job": "マージジョブ {job} を送信",
  "log.merge_done": "マージ完了: {groups} groups, {matrices} matrices",
  "log.grouping_ok": "グルーピング結果: {name}",
  "log.grouping_fail": "⚠ グルーピング結果 生成失敗: {error}",
  "log.matrix_ok": "類似度マトリックス: {n} 件",
  "log.matrix_fail": "⚠ 類似度マトリックス 生成失敗: {error}",
  "log.template_ok": "マージテンプレート: {n} 件",
  "log.template_fail": "⚠ マージテンプレート 生成失敗: {error}",
  "log.saved": "📜 ログを保存しました: {path}",
  "log.save_fail": "⚠ ログ保存失敗: {error}",
  "log.failed": "✗ 失敗: {type}: {error}",
  "phase.PENDING": "待機中、開始待ち",
  "phase.PHASE1_RUNNING": "Phase 1:解析開始(項目定義の抽出)",
  "phase.PHASE1_COMPLETED": "Phase 1:解析完了",
  "phase.BUILDING_RESULT": "出力結果を構築中",
  "phase.COMPLETED": "実行完了",
  "phase.AGGREGATING": "マージ:レコード集約",
  "phase.CLASSIFYING": "マージ:業務分類",
  "phase.GENERATING_IF_INFO": "マージ:IF 情報生成",
  "phase.SIMILARITY": "マージ:類似度計算",
  "phase.PHASE2_CHUNK": "Phase 2:データブロック {i}/{n} を処理",
  "phase.MERGING": "マージ:モジュール {module} / シナリオ {scenario}"
}
```

- [ ] **Step 2: 实现 en.json**

Create `ifmerge_gui/i18n/locales/en.json`:

```json
{
  "app.title": "IFmerge — EBS Interface Spec Parse & Merge Tool",
  "sidebar.analyze": "▶ Analyze",
  "sidebar.merge": "▶ Merge",
  "sidebar.logs": "📜 Logs",
  "sidebar.settings": "⚙ Settings",
  "page.run_analyze": "▶ Start Analyze",
  "page.run_merge": "▶ Start Merge",
  "page.cancel": "Cancel",
  "input.title": "Input",
  "input.choose_folder": "📁 Choose Folder",
  "input.unselected": "Not selected",
  "input.folder_fmt": "📁 {path}",
  "output.title": "Output",
  "output.open": "📂 Open Folder",
  "output.prefix": "Output: {dir}",
  "progress.title": "Progress / Log",
  "progress.idle": "Idle",
  "progress.done": "✓ Done",
  "progress.failed": "✗ Failed",
  "settings.title": "Settings",
  "settings.language": "Language / 语言",
  "settings.backend_url": "Backend URL (CAP)",
  "settings.test_conn": "Test Connection",
  "settings.model": "LLM Model",
  "settings.advanced_show": "▸ Advanced",
  "settings.advanced_hide": "▾ Advanced",
  "settings.save": "Save",
  "settings.cancel": "Cancel",
  "settings.output_dir": "Output Dir",
  "settings.reference": "Reference Master",
  "settings.template": "Extract Template",
  "settings.merged_template": "Merge Template xlsm",
  "settings.token_url": "XSUAA Token URL",
  "settings.client_id": "Client ID",
  "settings.client_secret": "Client Secret",
  "settings.threshold": "Similarity Threshold (0.5–1.0)",
  "settings.mode": "Similarity Mode",
  "settings.phase1": "Phase1 Head Rows",
  "settings.chunk": "Max Chunk Rows",
  "settings.timeout": "HTTP Timeout (s)",
  "settings.poll": "Poll Interval (s)",
  "settings.log_level": "Log Level",
  "settings.test_ok": "✓ Connected",
  "settings.test_fail": "✗ Cannot connect to CAP. Check URL / network.",
  "logviewer.title": "Execution Logs",
  "logviewer.history": "History (new→old)",
  "logviewer.empty": "(No logs)",
  "logviewer.read_fail": "Read failed: {error}",
  "log.start_file": "Processing {name}",
  "log.empty_sheets": "{name}: all sheets empty after cleaning, skipped",
  "log.job_submitted": "{name}: job {job} submitted",
  "log.extracted": "{name}: extracted {n} records",
  "log.newformat_ok": "{name}: new format generated",
  "log.newformat_fail": "{name}: new format generation failed {error}",
  "log.extracted_excel": "Extract result Excel: {path}",
  "log.cancelled": "Cancelled by user",
  "log.no_records": "No records to merge",
  "log.merge_submit": "Merge submitted: {n} records, threshold={threshold}, mode={mode}",
  "log.merge_job": "Merge job {job} submitted",
  "log.merge_done": "Merge done: {groups} groups, {matrices} matrices",
  "log.grouping_ok": "Grouping result: {name}",
  "log.grouping_fail": "⚠ Grouping result generation failed: {error}",
  "log.matrix_ok": "Similarity matrices: {n}",
  "log.matrix_fail": "⚠ Similarity matrix generation failed: {error}",
  "log.template_ok": "Merge templates: {n}",
  "log.template_fail": "⚠ Merge template generation failed: {error}",
  "log.saved": "📜 Log saved: {path}",
  "log.save_fail": "⚠ Log save failed: {error}",
  "log.failed": "✗ Failed: {type}: {error}",
  "phase.PENDING": "Pending, waiting to start",
  "phase.PHASE1_RUNNING": "Phase 1: parsing (extracting field definitions)",
  "phase.PHASE1_COMPLETED": "Phase 1: parsing done",
  "phase.BUILDING_RESULT": "Building output result",
  "phase.COMPLETED": "Completed",
  "phase.AGGREGATING": "Merge: aggregating records",
  "phase.CLASSIFYING": "Merge: classifying",
  "phase.GENERATING_IF_INFO": "Merge: generating IF info",
  "phase.SIMILARITY": "Merge: computing similarity",
  "phase.PHASE2_CHUNK": "Phase 2: processing chunk {i}/{n}",
  "phase.MERGING": "Merge: module {module} / scenario {scenario}"
}
```

- [ ] **Step 3: 运行全部 i18n 测试(parity 全绿)**

Run: `python3 -m pytest tests/ui/test_i18n.py -q`
Expected: PASS(7 passed,含 `test_all_locales_have_same_keys`)

- [ ] **Step 4: Commit**

```bash
git add ifmerge_gui/i18n/locales/ja.json ifmerge_gui/i18n/locales/en.json
git commit -m "feat: i18n 补齐 ja/en locale(三语 key 一致)"
```

---

## Task 3: phase_text 用 t()

**Files:**
- Modify: `ifmerge_gui/ui/utils/phase_text.py`
- Test: `tests/ui/test_phase_text.py`

- [ ] **Step 1: 改写 test_phase_text.py(按语言断言)**

替换 `tests/ui/test_phase_text.py` 全文:

```python
from ifmerge_gui.i18n import translator
from ifmerge_gui.ui.utils.phase_text import describe_phase


def test_static_phase_zh():
    translator.set_language("zh")
    assert describe_phase("PHASE1_RUNNING") == "Phase 1:开始解析(抽出字段定义)"
    assert describe_phase("BUILDING_RESULT") == "正在构建输出结果"


def test_chunk_phase_zh():
    translator.set_language("zh")
    assert describe_phase("PHASE2_CHUNK_5_OF_10") == "Phase 2:处理数据块 5/10"


def test_merging_phase_zh():
    translator.set_language("zh")
    assert describe_phase("MERGING_MODULE_AP_SCENARIO_INVOICE") == \
        "合并:模块 AP / 场景 INVOICE"


def test_phase_switches_language():
    translator.set_language("en")
    assert describe_phase("PHASE1_RUNNING") == \
        "Phase 1: parsing (extracting field definitions)"
    translator.set_language("zh")  # 复位,避免污染其它测试


def test_unknown_passthrough():
    assert describe_phase("WEIRD_X") == "WEIRD_X"
    assert describe_phase("") == ""
    assert describe_phase(None) == ""
```

- [ ] **Step 2: 运行测试确认失败**

Run: `python3 -m pytest tests/ui/test_phase_text.py -q`
Expected: FAIL(describe_phase 仍返回硬编码中文,en 断言失败)

- [ ] **Step 3: 改写 phase_text.py 全文**

替换 `ifmerge_gui/ui/utils/phase_text.py` 全文:

```python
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
```

- [ ] **Step 4: 运行测试确认通过**

Run: `python3 -m pytest tests/ui/test_phase_text.py -q`
Expected: PASS(5 passed)

- [ ] **Step 5: Commit**

```bash
git add ifmerge_gui/ui/utils/phase_text.py tests/ui/test_phase_text.py
git commit -m "feat: phase_text 走 i18n t()"
```

---

## Task 4: 任务日志消息走 t()

**Files:**
- Modify: `ifmerge_gui/ui/tasks/analyze_task.py`
- Modify: `ifmerge_gui/ui/tasks/merge_task.py`

- [ ] **Step 1: analyze_task.py 加 import 并替换日志字面量**

在 `ifmerge_gui/ui/tasks/analyze_task.py` 顶部 import 区加入:

```python
from ifmerge_gui.i18n import t
```

逐处替换(`self.on_log(...)`):

| 原 | 新 |
|---|---|
| `self.on_log(f"开始处理 {file_path.name}")` | `self.on_log(t("log.start_file", name=file_path.name))` |
| `self.on_log(f"{file_path.name}: 全 sheet 清洗后为空,跳过")` | `self.on_log(t("log.empty_sheets", name=file_path.name))` |
| `self.on_log(f"{file_path.name}: Job {job.id} 提交成功")` | `self.on_log(t("log.job_submitted", name=file_path.name, job=job.id))` |
| `self.on_log(f"{file_path.name}: 抽出 {len(records)} 条 records")` | `self.on_log(t("log.extracted", name=file_path.name, n=len(records)))` |
| `self.on_log(f"{file_path.name}: 新フォーマット 生成完成")` | `self.on_log(t("log.newformat_ok", name=file_path.name))` |
| `self.on_log(f"{file_path.name}: 新フォーマット 生成失败 {e}")` | `self.on_log(t("log.newformat_fail", name=file_path.name, error=e))` |
| `self.on_log(f"抽出結果 Excel: {path}")` | `self.on_log(t("log.extracted_excel", path=path))` |
| `self.on_log("用户取消")` | `self.on_log(t("log.cancelled"))` |

- [ ] **Step 2: merge_task.py 加 import 并替换日志字面量**

在 `ifmerge_gui/ui/tasks/merge_task.py` 顶部 import 区加入:

```python
from ifmerge_gui.i18n import t
```

逐处替换:

| 原 | 新 |
|---|---|
| `self.on_log("用户取消")` | `self.on_log(t("log.cancelled"))` |
| `self.on_log("没有可合并的 records")` | `self.on_log(t("log.no_records"))` |
| `self.on_log(f"合并任务提交:{len(records)} records, "` `f"threshold={self.threshold}, mode={self.mode}")` | `self.on_log(t("log.merge_submit", n=len(records), threshold=self.threshold, mode=self.mode))` |
| `self.on_log(f"Merge Job {job.id} 提交成功")` | `self.on_log(t("log.merge_job", job=job.id))` |
| `self.on_log(f"合并完成: {len(result.groups)} groups, "` `f"{len(result.similarityMatrices)} matrices")` | `self.on_log(t("log.merge_done", groups=len(result.groups), matrices=len(result.similarityMatrices)))` |
| `self.on_log(f"グルーピング結果: {p.name}")` | `self.on_log(t("log.grouping_ok", name=p.name))` |
| `self.on_log(f"⚠ グルーピング結果 生成失败: {e}")` | `self.on_log(t("log.grouping_fail", error=e))` |
| `self.on_log(f"類似度マトリックス: {len(paths)} 个")` | `self.on_log(t("log.matrix_ok", n=len(paths)))` |
| `self.on_log(f"⚠ 類似度マトリックス 生成失败: {e}")` | `self.on_log(t("log.matrix_fail", error=e))` |
| `self.on_log(f"合并模板: {len(tpl)} 个")` | `self.on_log(t("log.template_ok", n=len(tpl)))` |
| `self.on_log(f"⚠ 合并模板 生成失败: {e}")` | `self.on_log(t("log.template_fail", error=e))` |

- [ ] **Step 3: 编译检查**

Run: `python3 -m py_compile ifmerge_gui/ui/tasks/analyze_task.py ifmerge_gui/ui/tasks/merge_task.py`
Expected: 无输出(成功)

- [ ] **Step 4: 任务单测仍通过(若环境装了 pandas/xlrd)**

Run: `python3 -m pytest tests/ui/test_analyze_task.py tests/ui/test_merge_task.py -q`
Expected: PASS(若缺 pandas/xlrd 则 collection error,属环境限制;此时仅以 py_compile 为准)。
注:`test_analyze_task` 里 `cbs["on_log"].assert_any_call("用户取消")` 需同步改为 `assert_any_call(t("log.cancelled"))` —— 在文件顶部 `from ifmerge_gui.i18n import t` 并把该断言替换。

- [ ] **Step 5: Commit**

```bash
git add ifmerge_gui/ui/tasks/ tests/ui/test_analyze_task.py
git commit -m "feat: 任务日志消息走 i18n t()"
```

---

## Task 5: widgets 走 t()

**Files:**
- Modify: `ifmerge_gui/ui/widgets/file_input.py`
- Modify: `ifmerge_gui/ui/widgets/file_output.py`
- Modify: `ifmerge_gui/ui/widgets/progress_log.py`

- [ ] **Step 1: file_input.py**

顶部加 `from ifmerge_gui.i18n import t`。替换:
- `text="文件输入"` → `text=t("input.title")`
- `text="📁 选择文件夹"` → `text=t("input.choose_folder")`
- `text="未选择"` → `text=t("input.unselected")`
- `self.lbl_path.configure(text=f"📁 {folder}")` → `self.lbl_path.configure(text=t("input.folder_fmt", path=folder))`

- [ ] **Step 2: file_output.py**

顶部加 `from ifmerge_gui.i18n import t`。替换:
- `text="文件输出"` → `text=t("output.title")`
- `text=f"输出: {self._output_dir}"`(两处:`__init__` 与 `set_output_dir`)→ `text=t("output.prefix", dir=self._output_dir)`
- `text="📂 打开文件夹"` → `text=t("output.open")`

- [ ] **Step 3: progress_log.py**

顶部加 `from ifmerge_gui.i18n import t`。替换:
- `text="进度 / 日志"` → `text=t("progress.title")`
- `text="待机"`(两处:`__init__` 的 lbl_phase 初值、`reset()`)→ `text=t("progress.idle")`
- `self.lbl_phase.configure(text="✓ 完成")` → `text=t("progress.done")`
- `self.lbl_phase.configure(text="✗ 失败")` → `text=t("progress.failed")`

- [ ] **Step 4: 编译检查**

Run: `python3 -m py_compile ifmerge_gui/ui/widgets/file_input.py ifmerge_gui/ui/widgets/file_output.py ifmerge_gui/ui/widgets/progress_log.py`
Expected: 成功

- [ ] **Step 5: Commit**

```bash
git add ifmerge_gui/ui/widgets/
git commit -m "feat: widgets 走 i18n t()"
```

---

## Task 6: pages 走 t()

**Files:**
- Modify: `ifmerge_gui/ui/pages/base_page.py`
- Modify: `ifmerge_gui/ui/pages/analyze_page.py`
- Modify: `ifmerge_gui/ui/pages/merge_page.py`

- [ ] **Step 1: base_page.py**

顶部加 `from ifmerge_gui.i18n import t`。替换 `btn_cancel` 文本与日志保存消息:
- `ctk.CTkButton(exec_frame, text="取消", ...)` → `text=t("page.cancel")`
- `_save_log()` 中 `self.progress_log.append_log(f"📜 日志已保存: {path}")` → `append_log(t("log.saved", path=path))`
- `_save_log()` 中 `self.progress_log.append_log(f"⚠ 日志保存失败: {e}")` → `append_log(t("log.save_fail", error=e))`
- `_cb_failed` 中两处 `f"✗ 失败: {type(exc).__name__}: {exc}"` → `t("log.failed", type=type(exc).__name__, error=exc)`(同时用于 `self._log_lines.append(...)` 与 `append_log(...)`)

- [ ] **Step 2: analyze_page.py / merge_page.py**

各自顶部加 `from ifmerge_gui.i18n import t`,把 `run_button_text` 改为:
- analyze:`return t("page.run_analyze")`
- merge:`return t("page.run_merge")`

- [ ] **Step 3: 编译检查**

Run: `python3 -m py_compile ifmerge_gui/ui/pages/base_page.py ifmerge_gui/ui/pages/analyze_page.py ifmerge_gui/ui/pages/merge_page.py`
Expected: 成功

- [ ] **Step 4: Commit**

```bash
git add ifmerge_gui/ui/pages/
git commit -m "feat: pages 走 i18n t()"
```

---

## Task 7: settings_dialog 走 t() + 语言下拉

**Files:**
- Modify: `ifmerge_gui/ui/dialogs/settings_dialog.py`

- [ ] **Step 1: 顶部 import**

加入:

```python
from ifmerge_gui.i18n import t, translator, AVAILABLE
```

- [ ] **Step 2: 标题与所有标签替换**

- `self.title("设置")` → `self.title(t("settings.title"))`
- `self._row(scroll, "后端地址 (CAP URL)", ...)` → 第二参数用 `t("settings.backend_url")`
- `text="测试连接"`(按钮)→ `t("settings.test_conn")`
- `text="大模型"` → `t("settings.model")`
- `text="▸ 高级设置"` → `t("settings.advanced_show")`
- `_toggle_advanced` 里 `text="▾ 高级设置"` → `t("settings.advanced_hide")`;`text="▸ 高级设置"` → `t("settings.advanced_show")`
- adv 各 `_row` 标签:`"输出目录"`→`t("settings.output_dir")`、`"参考主数据"`→`t("settings.reference")`、`"抽出模板"`→`t("settings.template")`、`"合并模板 xlsm"`→`t("settings.merged_template")`、`"XSUAA Token URL"`→`t("settings.token_url")`、`"Client ID"`→`t("settings.client_id")`、`"Client Secret"`→`t("settings.client_secret")`、`"相似度阈值 (0.5–1.0)"`→`t("settings.threshold")`、`"Phase1 头部行数"`→`t("settings.phase1")`、`"Chunk 最大行数"`→`t("settings.chunk")`、`"HTTP 超时(秒)"`→`t("settings.timeout")`、`"轮询间隔(秒)"`→`t("settings.poll")`、`"日志级别"`→`t("settings.log_level")`
- 相似度模式标签 `text="相似度模式"` → `t("settings.mode")`
- 保存/取消按钮 `text="保存"`→`t("settings.save")`、`text="取消"`→`t("settings.cancel")`
- `_test` 里 `messagebox.showinfo("测试连接", "✓ 连接成功")` → `messagebox.showinfo(t("settings.test_conn"), t("settings.test_ok"))`;`messagebox.showwarning("测试连接", "✗ 无法连接到 CAP。请检查 URL / 网络。")` → `messagebox.showwarning(t("settings.test_conn"), t("settings.test_fail"))`

- [ ] **Step 3: 在主区顶部加语言下拉**

在 `_build` 里、`self.ed_url = self._row(...)` **之前**插入语言选择(放最上方):

```python
        # 语言(改动即实时切换整个 UI)
        ctk.CTkLabel(scroll, text=t("settings.language"), anchor="w",
                     text_color=("gray10", "gray90")).pack(fill="x", padx=12, pady=(8, 0))
        self._lang_codes = list(AVAILABLE.keys())          # ["zh","ja","en"]
        self._lang_names = list(AVAILABLE.values())        # ["中文","日本語","English"]
        self.opt_lang = ctk.CTkOptionMenu(
            scroll, values=self._lang_names, command=self._on_language_change)
        self.opt_lang.set(AVAILABLE[translator.current()])
        self.opt_lang.pack(fill="x", padx=12)
```

并新增方法(放 `_save` 附近):

```python
    def _on_language_change(self, display_name: str):
        # 显示名 → 语言码
        code = self._lang_codes[self._lang_names.index(display_name)]
        self.destroy()                 # 关闭当前设置框
        self.master.set_language(code) # 触发主 UI 实时重建
```

> 注:`self.master` 即 `IFMergeApp`(SettingsDialog 由 app 创建,master 为 app)。`set_language` 在 Task 8 实现。

- [ ] **Step 4: 编译检查**

Run: `python3 -m py_compile ifmerge_gui/ui/dialogs/settings_dialog.py`
Expected: 成功

- [ ] **Step 5: Commit**

```bash
git add ifmerge_gui/ui/dialogs/settings_dialog.py
git commit -m "feat: 设置对话框走 i18n + 语言下拉(实时切换)"
```

---

## Task 8: log_viewer + app + set_language 实时重建

**Files:**
- Modify: `ifmerge_gui/ui/dialogs/log_viewer.py`
- Modify: `ifmerge_gui/ui/app.py`

- [ ] **Step 1: log_viewer.py 走 t()**

顶部加 `from ifmerge_gui.i18n import t`。替换:
- `self.title("执行日志")` → `self.title(t("logviewer.title"))`
- `label_text="历史日志(新→旧)"` → `label_text=t("logviewer.history")`
- `text="(暂无日志)"` → `text=t("logviewer.empty")`
- `content = f"读取失败: {e}"` → `content = t("logviewer.read_fail", error=e)`

- [ ] **Step 2: app.py 顶部 import**

加入:

```python
from ifmerge_gui.i18n import t
```

- [ ] **Step 3: app.py 标题/侧栏/页面记忆当前页 + set_language**

- `self.title("IFmerge — ...")` → `self.title(t("app.title"))`
- 侧栏品牌 label `text="IFmerge"` 保持不变(品牌名)。
- 侧栏按钮:`text="▶ 解析"`→`t("sidebar.analyze")`、`text="▶ 合并"`→`t("sidebar.merge")`、`text="📜 日志"`→`t("sidebar.logs")`、`text="⚙ 设置"`→`t("sidebar.settings")`
- `show_page` 记住当前页:在方法体开头加 `self._current_page = name`,并在 `__init__` 里 `self._current_page = "analyze"`(在 `show_page("analyze")` 之前)。
- 新增 `set_language`:

```python
    def set_language(self, lang: str):
        from ifmerge_gui.i18n import translator
        translator.set_language(lang)
        # 销毁并重建侧栏 + 页面(实时刷新;当前选择/进度会清空)
        for child in self.winfo_children():
            child.destroy()
        self.title(t("app.title"))
        self._build_sidebar()
        self._build_pages()
        self.show_page(self._current_page)
```

> `_build_sidebar` 已用 `self.grid` 把 bar 放在 column 0;`_build_pages` 重建 `self.pages`;`show_page` 重新 grid。销毁所有子组件后重建即完成切换。`self.client`/`self.settings` 不受影响(是实例属性,非子组件)。

- [ ] **Step 4: 编译检查**

Run: `python3 -m py_compile ifmerge_gui/ui/dialogs/log_viewer.py ifmerge_gui/ui/app.py`
Expected: 成功

- [ ] **Step 5: Commit**

```bash
git add ifmerge_gui/ui/dialogs/log_viewer.py ifmerge_gui/ui/app.py
git commit -m "feat: log_viewer 走 i18n + app set_language 实时重建"
```

---

## Task 9: 全量校验 + 冒烟清单

**Files:** 无(验证)

- [ ] **Step 1: 残留中文字面量扫描(应只剩 locale JSON 与品牌名)**

Run:
```bash
grep -rn 'text="[^"]*[一-龥]' ifmerge_gui/ui/ ; \
grep -rn 'on_log("[^"]*[一-龥]\|on_log(f"[^"]*[一-龥]' ifmerge_gui/ui/ ; \
echo "---扫描完成---"
```
Expected: 除品牌名 `IFmerge` 外无中文 `text=`/`on_log` 字面量(都已 t() 化)。若有残留,补 key 并替换。

- [ ] **Step 2: 全量 dep-free 单测**

Run: `python3 -m pytest tests/ui/test_i18n.py tests/ui/test_phase_text.py tests/ui/test_settings.py tests/ui/test_fs.py -q`
Expected: 全 PASS。

- [ ] **Step 3: 全文件编译**

Run: `python3 -m py_compile $(git ls-files 'ifmerge_gui/**/*.py')`
Expected: 成功无报错。

- [ ] **Step 4: 手动冒烟(需图形环境 + customtkinter)**

Run: `python3 -m ifmerge_gui`
逐项确认:
1. 默认中文界面;`~/.ifmerge/config.json` 不存在时默认 zh。
2. 设置 → 顶部「语言 / Language」下拉,选 `English`:设置框关闭,主窗口标题/侧栏/页面**立即变英文**,无需重启。
3. 再开设置选 `日本語`:整体变日文。
4. 重启 `python3 -m ifmerge_gui`:仍是上次选的语言(读 `~/.ifmerge/config.json`)。
5. 跑一次解析:进度日志里的 phase 描述与日志消息为当前语言;`output/parse/logs/*.log` 内容为当前语言。

- [ ] **Step 5: Commit(若 Step 1 有补漏)**

```bash
git add -A
git commit -m "chore: i18n 残留字面量补漏 + 校验"
```

---

## 完成标准

- `tests/ui/test_i18n.py` 三语 key 一致性通过;`test_phase_text.py` 多语言断言通过。
- `ifmerge_gui/ui/` 下无未翻译的中文 `text=`/`on_log` 字面量(品牌名除外)。
- 设置里切换语言,主 UI 实时刷新;重启后语言保留。
- 解析/合并的运行日志与 phase 描述随语言变化。
