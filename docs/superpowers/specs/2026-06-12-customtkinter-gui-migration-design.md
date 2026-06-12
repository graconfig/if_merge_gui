# IFmerge GUI 迁移到 Python + CustomTkinter — 设计书

- 日期: 2026-06-12
- 状态: 已确认 (待写实现计划)
- 作者: 与用户协作 (brainstorming)

## 1. 背景与目标

当前 GUI 基于 **PyQt6**(`QMainWindow` + 信号槽 + `QThread`),业务核心
(`core/` `api/` `config/` `utils/`)是框架无关的纯 Python。

目标:把 GUI 层从 PyQt6 迁移到 **CustomTkinter**,并按新的布局重构界面。
核心/API/配置层零改动(仅 `Settings` 增加少量字段)。

### 范围

- **重写**:`ifmerge_gui/ui/` 整个目录,以及 `__main__.py`、依赖声明。
- **不动**:`ifmerge_gui/core/`、`ifmerge_gui/api/`、`ifmerge_gui/config/`(仅扩展)、
  `ifmerge_gui/utils/`。
- **删除**:旧的三 Tab 结果预览(`result_preview_panel.py`,含表格/树/相似度热力图)。

## 2. 整体布局

左侧栏 + 右侧内容区。左侧栏顶部「解析 / 合并」两个导航按钮切换右侧页面,
左下角齿轮 ⚙ 打开设置。右侧从上到下为**四个横向行块**,每块占满整行宽度。

```
┌─────────────┬──────────────────────────────────────────────┐
│  侧栏工具栏  │  ┌── 文件输入 ──────────────────────────────┐ │
│             │  │ 📁 [选择文件夹]   路径: C:\...\in          │ │
│  ▶ 解析     │  │ (递归 N 个 Excel)                          │ │
│  ▶ 合并     │  └────────────────────────────────────────────┘ │
│             │  ┌── 文件输出 ──────────────────────────────┐ │
│             │  │ 输出: output\extracted   [📂 打开文件夹]   │ │
│             │  └────────────────────────────────────────────┘ │
│             │  ┌── 执行 ──────────────────────────────────┐ │
│             │  │ [▶ 开始解析/合并]            [取消]         │ │
│             │  └────────────────────────────────────────────┘ │
│             │  ┌── 进度 / 日志 ───────────────────────────┐ │
│             │  │ ▓▓▓▓▓▓░░░░ 60%   [3/5] 正在解析 xxx.xlsx   │ │
│             │  │ ──────────────────────────────────────────│ │
│  ⚙ 设置     │  │ 12:01 开始处理 a.xlsx ...                  │ │
│             │  └────────────────────────────────────────────┘ │
└─────────────┴──────────────────────────────────────────────┘
```

- **解析页**与**合并页**布局完全一致,仅绑定不同的后台任务与默认输出目录。
- 点击侧栏「解析 / 合并」切换右侧页面(页面切换式导航,非弹窗)。

## 3. 行为规格

### 3.1 文件输入块

- 点击「选择文件夹」→ 调用系统资源管理器(`tkinter.filedialog.askdirectory`)让用户选文件夹。
- 选中后显示文件夹路径,并提示**递归扫描**到的 Excel 数量。
- **递归**扫描所选文件夹及其子目录下的 `*.xlsx` / `*.xls` / `*.xlsm`。

### 3.2 文件输出块

- 显示当前页对应的输出目录路径。
  - 解析页:`output/extracted`(及 `output/formatted`)。
  - 合并页:合并产物输出目录。
- 提供「📂 打开文件夹」按钮,用系统资源管理器打开该目录
  (Windows `os.startfile`,跨平台兼容 `xdg-open`/`open`)。

### 3.3 执行块

- 一个主执行按钮(解析页「开始解析」/合并页「开始合并」)+「取消」按钮。
- 运行中禁用执行按钮、启用取消按钮;完成/失败后恢复。

### 3.4 进度 / 日志块

- 进度条(`CTkProgressBar`,值域 **0.0–1.0**)+ 当前阶段文本。
- 滚动日志区(`CTkTextbox`)显示后台任务逐条日志。
- **取代**旧的字段汇总/合并方案/相似度矩阵三 Tab 预览 —— GUI 不再在界面内渲染表格或热力图,结果只落地为 Excel,用户通过「打开文件夹」查看。

### 3.5 数据流(重要决策)

解析页和合并页是**独立两页,不共享内存数据**:

- **解析页**:输入 = 原始设计书文件夹。流程沿用现有 worker 逻辑:
  `reader → cleaner → POST /analyze → poll → get result → writer + formatter`,
  输出抽出結果 Excel 与新フォーマット。
- **合并页**:输入 = **原始设计书文件夹**(与解析页一致,用户自己选)。
  点击合并后,后台**先解析拿到完整 records,再调 `/merge`**,一键完成。
  - 原因:抽出結果 Excel 只存 8 列
    (No/文書管理番号/IF名/EBSテーブル名/EBSテーブルID/項目ID/項目名/桁数),
    缺少合并接口需要的字段(itemDescription/dataType/digitDecimal/devType/isKey/
    required/remarks 等),**无法从抽出 Excel 读回**驱动合并。
  - 代价:合并会重新调用后端解析。可接受,换取两页彻底解耦、无内存共享、无有损往返。

## 4. 组件结构(`ui/` 重写)

| 新文件 | 职责 | 取代旧的 |
|---|---|---|
| `ui/app.py` (CTk 主应用) | 窗口 + 侧栏 + 页面切换容器 | `main_window.py` |
| `ui/pages/base_page.py` | 抽象基类:文件输入块+输出块+执行+进度日志的通用页 | — |
| `ui/pages/analyze_page.py` | 解析页(绑定解析任务) | — |
| `ui/pages/merge_page.py` | 合并页(绑定"解析→合并"任务) | — |
| `ui/widgets/file_input.py` | 文件夹选择块(`filedialog.askdirectory` + 递归计数) | `panels/file_selection_panel.py` |
| `ui/widgets/file_output.py` | 输出路径显示 + 打开文件夹按钮 | — |
| `ui/widgets/progress_log.py` | 进度条 + 滚动日志框 | `panels/progress_panel.py` |
| `ui/dialogs/settings_dialog.py` | `CTkToplevel`:精简项 + 折叠高级设置 | `panels/settings_dialog.py` |
| `ui/tasks/analyze_task.py` | `threading.Thread` 版解析(逻辑复用旧 worker) | `workers/analysis_worker.py` |
| `ui/tasks/merge_task.py` | `threading.Thread` 版"解析→合并" | `workers/merge_worker.py` |

> `core/`、`api/`、`utils/` 零改动。`config/settings.py` 仅新增 `llm_model` 等字段。
> 旧 `panels/result_preview_panel.py` 整块删除。

每个单元职责单一、通过明确接口通信、可独立理解和测试:
- 页面只负责布局与把 UI 事件转交回调,不含业务逻辑。
- 任务类只负责后台执行 + 通过回调上报进度/日志/结果,不直接触碰 UI 控件。
- widget 只负责自己那一块的展示与用户交互。

## 5. 线程模型(关键)

CustomTkinter / tkinter **非线程安全**,后台线程不得直接操作 UI 控件。

- `QThread` → `threading.Thread`;`pyqtSignal` → **回调 + `widget.after(0, ...)`**
  把更新调度回主线程。
- 任务类暴露回调:`on_progress(percent, phase)`、`on_log(msg)`、
  `on_done(result)`、`on_failed(exc)`;页面在注册回调时统一包一层
  `self.after(0, lambda: ...)`,确保所有 UI 更新都在主线程执行。
- **取消**:复用现有 `_cancel` 标志 / `threading.Event`;后端
  `wait_for_job(should_cancel=...)` 已支持取消回调。
- **进度换算**:`CTkProgressBar` 值域 0.0–1.0,后台仍用 0–100,设置时除以 100。

## 6. 设置对话框(`CTkToplevel`)

- **主区(精简)**:
  - 后端地址(CAP URL)+「测试连接」按钮(复用 `CapApiClient.health_check`)。
  - **大模型选择**:`CTkOptionMenu`,候选列表**前端写死**(如
    `gpt-4o` / `claude-...` / `通义...`)。选中模型随解析/合并请求的
    `options.model` 传给后端。
- **折叠「高级设置」**(按钮展开/收起):输出目录、参考/模板路径、
  相似度阈值/模式、Phase1 头部行数、Chunk 最大行数、HTTP 超时、
  轮询间隔、日志级别、XSUAA Token URL / Client ID / Client Secret。
- `Settings` 新增字段:`llm_model`(以及若有需要的默认值)。

## 7. 依赖与入口变更

- `pyproject.toml` / `requirements.txt`:
  - 移除 `PyQt6`、dev 依赖 `pytest-qt`。
  - 加入 `customtkinter`。
- `__main__.py`:`QApplication(...) / app.exec()` → `app = IFMergeApp(); app.mainloop()`。
- 不再需要菜单栏(`QAction` / `menuBar`):设置入口改为侧栏左下角齿轮按钮。

## 8. 测试

- 业务核心层既有测试不受影响(纯 Python,未改动)。
- UI 层:
  - 任务类(`tasks/`)可脱离 UI 单测 —— 注入假回调,mock `CapApiClient`,
    验证回调序列(progress/log/done/failed)与取消行为(沿用 `responses` mock)。
  - widget / 页面布局以手动冒烟测试为主(CustomTkinter 无 `pytest-qt` 等价物)。
- 回归基准:解析一组样例 Excel,产物 Excel 与迁移前一致;合并一键流程产物一致。

## 9. 非目标(YAGNI)

- 不在 GUI 内渲染表格、树、相似度热力图(改为只生成 Excel)。
- 不做模型列表的后端动态拉取(前端写死)。
- 不引入第三方表格/消息框库(`CTkTable` / `CTkMessagebox`)—— 删除预览后用不到。
