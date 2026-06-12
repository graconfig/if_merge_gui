# IFMERGE-GUI 设计书

> 版本：v2.0
> 工程路径：`/data/HuangCX/ifmerge-gui/`
> 编写日期：2026-06-02 ・ 更新：2026-06-12（与 CustomTkinter 实现对齐）

---

## 1. 概述

本地桌面端,作为 IFmerge CAP 后端的客户端。一个程序内含**解析**与**合并**两大功能,通过左侧栏切换。

**职责**：
1. **解析**：选含 Excel 接口设计书的文件夹 → 本地读取/清洗 → 调 CAP `/analyze` LLM 解析 → 产出抽出結果 Excel + 新フォーマット。
2. **合并**：选抽出結果 Excel 所在文件夹 → 本地读取 → 调 CAP `/merge` → 产出グルーピング結果 / 類似度マトリックス / 合并模板。

**技术栈**：

| 项 | 选择 |
|---|---|
| 语言 | Python 3.10+ |
| UI 框架 | **CustomTkinter ≥ 5.2** |
| 后台并发 | **`threading.Thread` + 回调**(经 `widget.after()` 调度回主线程) |
| Excel 读写 | openpyxl ≥ 3.1（xlsx/xlsm）+ xlrd ≥ 1.2（xls）+ pandas |
| HTTP | requests |
| 数据模型 | pydantic |
| 配置 | python-dotenv |
| 多语言 | 自研轻量 i18n（JSON locale，中/日/英） |
| 打包 | PyInstaller（Windows .exe 单文件） |

> 历史：v1.0 为 PyQt6 实现,v2.0 迁移到 CustomTkinter。核心层(reader/cleaner/writer/formatter/grouping_writer/matrix_writer/template_filler)未变,仅 UI 层重写。

---

## 2. 项目结构

```
ifmerge-gui/
├── main.py                                ← 便捷入口(= python -m ifmerge_gui)
├── pyproject.toml / requirements.txt
├── .env / .env.example                    ← CAP URL、凭证、路径、算法默认(设置弹窗会写回这里)
│
├── ifmerge_gui/
│   ├── __main__.py                        ← 入口:Settings.load → setup_logger → IFMergeApp.mainloop
│   │
│   ├── i18n/                              ← 多语言
│   │   ├── __init__.py                    Translator 单例 + 模块级 t()
│   │   └── locales/{zh,ja,en}.json        key → 文本(三语 key 一致)
│   │
│   ├── ui/                                ← CustomTkinter 界面层
│   │   ├── app.py                         IFMergeApp:侧栏导航 + 页面切换 + 设置/日志入口 + set_language
│   │   ├── pages/
│   │   │   ├── base_page.py               通用页(四行块 + 线程回调经 after 调度 + 日志落盘)
│   │   │   ├── analyze_page.py            解析页
│   │   │   └── merge_page.py              合并页
│   │   ├── widgets/
│   │   │   ├── file_input.py              文件夹选择(递归找 Excel)
│   │   │   ├── file_output.py             输出路径 + 打开文件夹
│   │   │   └── progress_log.py            进度条(0–1) + 滚动日志框
│   │   ├── dialogs/
│   │   │   ├── settings_dialog.py         设置(CTkToplevel,精简 + 折叠高级 + 语言)
│   │   │   └── log_viewer.py              历史执行日志查看器
│   │   ├── tasks/
│   │   │   ├── analyze_task.py            解析后台任务(threading)
│   │   │   └── merge_task.py              合并后台任务(threading)
│   │   └── utils/
│   │       ├── fs.py                      递归扫描 Excel + 跨平台打开文件夹
│   │       └── phase_text.py              后端 phase 代码 → 当前语言描述
│   │
│   ├── core/                              ← 业务逻辑(框架无关)
│   │   ├── reader.py / cleaner.py         读取 + 清洗(删除线/对角叉/富文本)
│   │   ├── writer.py                      抽出結果 Excel
│   │   ├── formatter.py                   新フォーマット Excel
│   │   ├── grouping_writer.py             グルーピング結果 Excel
│   │   ├── matrix_writer.py               類似度マトリックス Excel
│   │   ├── template_filler.py             合并模板 xlsm
│   │   ├── data_loader.py                 读抽出結果 Excel → records(合并输入,见 §7.2)
│   │   └── models.py                      InterfaceRecord 等
│   │
│   ├── api/                               ← CAP API 客户端
│   │   ├── client.py / auth.py / models.py / exceptions.py
│   │
│   ├── config/settings.py                 ← .env 加载 + 写回(固定项目根 .env)
│   └── utils/logger.py
│
├── reference/                             ← 随分发的参考主数据(3 个)
├── output/                                ← 默认输出(按 parse/merge 分区,见 §8.3)
└── tests/
```

> 与 v1.0 差异:删除 `ui/panels/`、`ui/workers/`、`config/paths.py`;新增 `i18n/`、`ui/pages/`、`ui/widgets/`、`ui/dialogs/`、`ui/tasks/`、`ui/utils/`、`core/data_loader.py`。

---

## 3. 布局

### 3.1 主窗口(侧栏导航 + 右侧四行块)

```
┌─────────────┬──────────────────────────────────────────────┐
│  IFmerge     │  ┌── 文件输入 ─────────────────────────────┐ │
│             │  │ 📁 选择文件夹    📁 C:\...\in              │ │
│  ▶ 解析 ◀高亮│  └─────────────────────────────────────────┘ │
│  ▶ 合并      │  ┌── 文件输出 ─────────────────────────────┐ │
│             │  │ 📂 打开文件夹   输出: output\parse         │ │
│             │  └─────────────────────────────────────────┘ │
│             │  ┌── 执行 ─────────────────────────────────┐ │
│             │  │ [▶ 开始解析]          [取消]               │ │
│             │  └─────────────────────────────────────────┘ │
│             │  ┌── 进度 / 日志 ──────────────────────────┐ │
│             │  │ ▓▓▓▓▓▓░░░░ 60%  [3/5] Phase 2:处理数据块  │ │
│  📜 日志     │  │ ──────────────────────────────────────── │ │
│  ⚙ 设置      │  │ 12:01 开始处理 a.xlsx ...                 │ │
│             │  └─────────────────────────────────────────┘ │
└─────────────┴──────────────────────────────────────────────┘
```

- **左侧栏**:品牌名 + 导航按钮「▶ 解析」「▶ 合并」(当前页高亮,蓝/灰自适应) + 底部「📜 日志」「⚙ 设置」。
- **右侧**:自上而下四个横向行块 —— 文件输入 / 文件输出 / 执行 / 进度·日志。解析页与合并页布局完全一致,仅绑定不同任务与默认输出目录。
- **无结果预览**:v1.0 的字段汇总 / 合并方案 / 相似度矩阵三 Tab 已移除;结果只落地为 Excel,用「打开文件夹」查看。

### 3.2 窗口尺寸

| 项 | 值 |
|---|---|
| 初始尺寸 | 1100 × 720 |
| 外观主题 | 跟随系统(亮/暗),文字颜色自适应 |

---

## 4. 界面组件设计

### 4.1 FileInput（widget,文件输入块）

| 控件 | 行为 |
|---|---|
| 「📁 选择文件夹」按钮 | `tkinter.filedialog.askdirectory` 选文件夹 |
| 路径标签 | 显示所选文件夹 |

选中后**递归扫描**该文件夹及子目录下全部 `*.xlsx/*.xls/*.xlsm`(跳过 `~$` 临时锁文件),归一为 `list[Path]` 通过回调上报页面。
> 注:tkinter 原生对话框无法在同一弹框同时选文件夹和文件,故只保留文件夹选择。

### 4.2 FileOutput（widget,文件输出块）

显示当前页对应输出目录(解析页 `output/parse`,合并页 `output/merge`)+「📂 打开文件夹」按钮(跨平台:Windows `os.startfile` / macOS `open` / Linux `xdg-open`)。

### 4.3 ProgressLog（widget,进度/日志块）

| 控件 | 说明 |
|---|---|
| 进度条 | `CTkProgressBar`,值域 **0.0–1.0**(后台传 0–100,除以 100) |
| 阶段标签 | 显示原始 phase 文本(如 `[3/5] PHASE2_CHUNK_2_OF_5`) |
| 日志框 | `CTkTextbox`,只追加,自动滚到底 |

### 4.4 SettingsDialog（CTkToplevel）

| 区 | 项 | 控件 | 说明 |
|---|---|---|---|
| **主区** | 语言 / Language | `CTkOptionMenu` | 中文 / 日本語 / English,**选中即实时切换** |
|  | 后端地址 (CAP URL) | `CTkEntry` | |
|  | 测试连接 | `CTkButton` | 调 `health_check`,弹消息框 |
| **折叠「高级设置」** | 输出目录 / 参考主数据 / 抽出模板 / 合并模板 xlsm | `CTkEntry` | |
|  | XSUAA Token URL / Client ID / Client Secret | `CTkEntry`(密文) | |
|  | 相似度阈值 / 相似度模式(max·avg) | Entry / OptionMenu | |
|  | Phase1 头部行数 / Chunk 最大行数 / HTTP 超时 / 轮询间隔 / 日志级别 | Entry | |
| **底部** | 保存 / 取消 | `CTkButton` | |

- **保存即持久化**:`_save` → `Settings.save()` 用 `dotenv.set_key` 写回**项目根 `.env`**(固定路径,见 §9),重启保留。
- **日志级别即时生效**:保存后重调 `setup_logger(level=...)`。
- v1.0 的「大模型选择」已移除 —— 后端请求 DTO 无 model 字段,模型由后端 deployment 配置决定,前端选什么都无效(见 §7.4)。

### 4.5 LogViewerDialog（CTkToplevel,工具栏「📜 日志」）

扫描 `output/parse/logs/` 与 `output/merge/logs/` 下的 `*.log`,按修改时间倒序在左列列出,点击在右侧查看内容。每次执行结束(成功/失败)自动把本次完整日志写入对应 `logs/` 目录(`parse_YYYYmmdd_HHMMSS.log` / `merge_…`)。

---

## 5. 线程模型

### 5.1 总体结构

CustomTkinter / tkinter **非线程安全**,后台线程不得直接操作控件。

```
┌────────── Main UI Thread (Tk mainloop) ──────────┐
│  渲染界面 / 响应操作 / 经 after() 应用回调结果       │
└──────────────┬─────────────────────────────────────┘
               │ task.start()
               ▼
   ┌──────────────────────────────────────────┐
   │  AnalyzeTask / MergeTask (threading.Thread)│
   │  ────────────────────────────────────────  │
   │  执行 IO(Excel + HTTP),通过回调上报:        │
   │   on_progress(percent, phase)              │
   │   on_log(msg)                              │
   │   on_done(result) / on_failed(exc)         │
   └──────────────────────────────────────────┘
```

- **回调封送**:`BasePage` 注册的 `_cb_*` 回调内部统一 `self.after(0, lambda: …)`,把所有 UI 更新调度回主线程。
- **取消**:任务持有 `_cancel` 标志,`cancel()` 置位;`client.wait_for_job(should_cancel=…)` 周期检查。轮询阶段取消立即停止,但 **CAP 端 Job 仍会跑完**(无法终止远端)。
- **进度换算**:`CTkProgressBar` 值域 0.0–1.0;后台传 0–100,`ProgressLog.set_progress` 除以 100。
- **phase 描述**:每次轮询 phase 变化时,`phase_text.describe_phase()` 把后端代码翻译成当前语言写入日志框(进度条仍显示原始 phase)。

### 5.2 任务回调

| 回调 | 参数 | 用途 |
|---|---|---|
| `on_progress` | `(int percent, str phase)` | 进度条 + 阶段标签 |
| `on_log` | `(str message)` | 日志框追加(并累积,结束时落盘) |
| `on_done` | `(list / dict result)` | 标记完成、保存日志、恢复按钮 |
| `on_failed` | `(Exception)` | 标记失败、记录错误、保存日志 |

### 5.3 并发控制

| 规则 | 实现 |
|---|---|
| 运行中禁用执行按钮、启用取消 | `BasePage._set_running` |
| 主线程不阻塞 | 所有 Excel/HTTP 在 Thread 内 |
| 切换语言会重建 UI | 清空当前页已选文件/进度(已知取舍) |

---

## 6. 错误处理

### 6.1 错误分类与 UI 行为

| 错误类型 | 触发 | UI 行为 |
|---|---|---|
| **文件错误** | Excel 损坏 / 缺必需列 | 任务 `on_failed` → 日志框红字 + 保存日志 |
| **合并输入列不符** | 选的不是抽出結果 Excel | `data_loader` 抛"缺少必需列",清晰提示 |
| **网络错误** | 连不上 CAP | `on_failed` 显示异常 |
| **认证/权限(401/403)** | 凭证/scope | API 异常 → 日志 |
| **入力错误(400)** | CAP 拒绝 JSON | 显示 CAP message |
| **Job 失败** | LLM/解析失败 | `JobFailedException`(code+message) |
| **Job 超时** | 600 秒未完成 | `JobTimeoutException` |
| **参考主数据缺失** | reference/*.xlsx 不存在 | 新フォーマット 降级,日志告警 |

### 6.2 重试 / 取消

- 轮询走 `client.wait_for_job`,网络错误内部容错;取消经 `should_cancel` 回调。
- 任务失败统一走 `on_failed` → 日志框追加 `✗ 失败: <类型>: <消息>` 并落盘。

---

## 7. CAP API 映射

### 7.1 用户操作 → CAP 端点

| GUI 动作 | HTTP 调用 |
|---|---|
| 测试连接 | `GET /actuator/health`(`health_check`) |
| 解析每个文件 | `POST /api/v1/analyze` |
| 轮询解析 | `GET /api/v1/analyses/{id}`(每 `poll_interval` 秒) |
| 取解析结果 | `GET /api/v1/analyses/{id}/result` |
| 合并 | `POST /api/v1/merge` |
| 轮询合并 | `GET /api/v1/merges/{id}` |
| 取合并结果 | `GET /api/v1/merges/{id}/result` |

### 7.2 解析与合并的数据流（重要）

**解析(AnalyzeTask)**：文件夹递归 Excel → `reader.read_excel` → `cleaner.clean_sheet_data` → `POST /analyze` → 轮询 → `get_analyze_result` → `records_from_json`(全 14 字段)→ `writer.write_output_excel`(抽出結果)+ `formatter.write_new_format`(新フォーマット)。

**合并(MergeTask)**：选**抽出結果 Excel** 文件夹 → `core/data_loader.load_records` 读 8 列 → `InterfaceRecord`(**仅 7 个字段**:文書管理番号/IF名/EBSテーブル名/EBSテーブルID/項目ID/項目名/桁数)→ `to_camel` → `POST /merge` → 轮询 → 写グルーピング結果/矩阵/模板。

> **合并不重新解析**。与参考工程 `ifmerge-merge-gui` 对齐:合并只喂抽出結果的 7 个字段。若喂全 14 字段(重新解析的产物),后端相似度/分组会算错。所以合并页输入应指向解析产物 `output/parse/extracted/*.xlsx`(或同列结构的抽出 Excel)。

### 7.3 请求构造

**POST /api/v1/analyze**：
```python
body = {
  "fileName": file_path.name,
  "sheets": [{"name": s.name, "headers": s.headers, "rows": s.rows} for s in cleaned],
  "options": {"phase1HeadRows": settings.phase1_head_rows,
              "maxChunkRows": settings.max_chunk_rows},
}
```

**POST /api/v1/merge**：
```python
body = {
  "records": [to_camel(asdict(r)) for r in load_records(files)],
  "options": {"threshold": threshold, "mode": mode},   # mode: "max"/"avg"
}
```

### 7.4 后端 options 实际解析范围（与前端对齐）

后端请求 DTO 只解析:
- analyze:`phase1HeadRows`、`maxChunkRows`
- merge:`threshold`、`mode`

**没有 `model` 字段** —— 模型由后端 `DeploymentResolver`(配置 `ifmerge.ai.deployment-id` / `model-name`,走 SAP AI Core)决定。故前端不发送、不暴露模型选择。

### 7.5 鉴权

`api/auth.py` 的 `OAuth2Auth`：`client_credentials` 取 token,缓存到过期前刷新;每请求带 `Authorization: Bearer`。XSUAA/Client 凭证来自设置(.env)。

---

## 8. Excel 格式

### 8.1 输入

| 项 | 要求 |
|---|---|
| 扩展名 | `.xlsx` / `.xls` / `.xlsm` |
| 解析页输入 | 含接口设计书的文件夹(递归) |
| 合并页输入 | 含**抽出結果 Excel**(8 列)的文件夹 |
| 删除标记 | 删除线 / 对角划叉 / 富文本部分删除 自动跳过 |

### 8.2 输出产物（5 类）

| # | 产物 | 阶段 | 文件 | 复用代码 |
|---|---|---|---|---|
| ① | 抽出結果 Excel | 解析 | `output/parse/extracted/EBS定義書_抽出結果_<ts>.xlsx`(汇总 1 个) | `writer.py` |
| ② | 新フォーマット Excel | 解析 | `output/parse/formatted/IF抽出_<源文件名>.xlsx`(每文件 1 个) | `formatter.py` |
| ③ | グルーピング結果 Excel | 合并 | `output/merge/グルーピング結果.xlsx`(1 个,12 列) | `grouping_writer.py` |
| ④ | 類似度マトリックス Excel | 合并 | `output/merge/<module>/類似度マトリックス_<module>.xlsx`(每模块 1 个) | `matrix_writer.py` |
| ⑤ | 合并模板 xlsm | 合并 | `output/merge/<module>/<groupingId>_<合并名>.xlsm`(每合并组 1 个) | `template_filler.py` |

- ① 列：`No., 文書管理番号, IF名, EBSテーブル名, EBSテーブルID, 項目ID, 項目名, 桁数`(= 合并输入读取的列,见 §7.2)。
- ③ `マージ要否`：`○`(合并)/`×`(独立),由 `mergeRequired` 转换。
- ⑤ 依赖 `reference/IF_Template.xlsm`(含 VBA,`load_workbook(keep_vba=True)`);第 11 个字段起复制第 10 个字段行格式。

### 8.3 输出目录布局（按 parse / merge 分区）

```
output/
├── parse/                         ← 解析页产物
│   ├── extracted/EBS定義書_抽出結果_<ts>.xlsx
│   ├── formatted/IF抽出_<源文件名>.xlsx
│   └── logs/parse_<ts>.log        ← 每次解析执行日志
└── merge/                         ← 合并页产物
    ├── グルーピング結果.xlsx
    ├── <module>/類似度マトリックス_<module>.xlsx
    ├── <module>/<groupingId>_<合并名>.xlsm
    └── logs/merge_<ts>.log        ← 每次合并执行日志
```

### 8.4 参考主数据（随分发,3 个）

| 文件 | 用途 | 依赖产物 |
|---|---|---|
| `reference/IF抽出_新フォーマット.xlsx` | 新フォーマット 模板 | ② |
| `reference/本社EBS現行IF一覧.xlsx` | 文档号↔收发系统 主数据 | ② |
| `reference/IF_Template.xlsm` | 合并模板(VBA) | ⑤ |

---

## 9. 配置与持久化

- **加载**：`Settings.load()` 用 `load_dotenv(_ENV_PATH, override=True)`,`_ENV_PATH = <项目根>/.env`(基于 `settings.py` 文件位置,**与当前工作目录无关**)。`override=True` 让 `.env` 成为权威来源,覆盖残留的系统环境变量。
- **写回**：`Settings.save()` 用 `dotenv.set_key` 把全部字段写回**同一个** `_ENV_PATH`,逐键更新、保留其它内容。设置弹窗保存即调用,重启保留。
- **优先级**：`.env` 文件 > 系统环境变量 > 代码默认。
- **`.env` 键**：`CAP_BASE_URL / XSUAA_TOKEN_URL / CLIENT_ID / CLIENT_SECRET / OUTPUT_DIR / REFERENCE_DIR / TEMPLATE_PATH / REFERENCE_PATH / MERGED_TEMPLATE_PATH / DEFAULT_THRESHOLD / DEFAULT_MODE / PHASE1_HEAD_ROWS / MAX_CHUNK_ROWS / HTTP_TIMEOUT / POLL_INTERVAL / LOG_LEVEL`。

---

## 10. 多语言（i18n）

- **存储**：`i18n/locales/{zh,ja,en}.json`,key→文本,三语 key 一致(约 79 个 key)。
- **API**：`Translator` 单例 + 模块级 `t(key, **kwargs)`(支持 `str.format` 插值);缺 key 回退默认语言(zh)再回退 key 本身。
- **持久化**：选中语言写到 `~/.ifmerge/config.json`,启动时读取,默认中文。
- **实时切换**：设置里选语言 → `app.set_language()` 持久化 + 重建侧栏/页面(无需重启;会清空当前页状态)。
- **覆盖范围**：界面文字、运行日志消息、phase 描述全部走 `t()`。
