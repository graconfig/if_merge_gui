# IFMERGE-GUI 设计书

> 版本：v1.0
> 工程路径：`/data/HuangCX/ifmerge-gui/`
> 编写日期：2026-06-02

---

## 1. 概述

本地桌面端，作为 IFmerge CAP 后端的客户端。

**职责**：
1. 用户选择 Excel 接口设计书
2. 本地解析 Excel（删除线 / 对角叉 / 富文本识别 + 数据清洗）
3. 调用 CAP REST API 完成 LLM 解析与合并分析
4. 本地把 JSON 结果渲染为 5 类 Excel 产物

**技术栈**：

| 项 | 选择 |
|---|---|
| 语言 | Python 3.10+ |
| UI 框架 | PyQt6 |
| Excel 读写 | openpyxl ≥ 3.1（xlsx/xlsm）+ xlrd ≥ 1.2（xls） |
| HTTP | requests |
| 数据模型 | pydantic |
| 配置 | python-dotenv |
| 打包 | PyInstaller（Windows .exe 单文件） |

**代码复用**：原 IFmerge_1 / IFmerge Python 工程的 reader / cleaner / writer / formatter / matrix_exporter / template_filler 全部直接搬过来（约 1400 行无需重写）。

---

## 2. 项目结构

```
ifmerge-gui/
├── main.py                                ← 程序入口
├── pyproject.toml
├── requirements.txt
├── .env / .env.example                    ← CAP URL、凭证
│
├── ifmerge_gui/
│   ├── ui/                                ← PyQt6 界面层
│   │   ├── main_window.py
│   │   ├── panels/
│   │   │   ├── file_selection_panel.py
│   │   │   ├── progress_panel.py
│   │   │   ├── result_preview_panel.py
│   │   │   └── settings_dialog.py
│   │   ├── workers/                       ← QThread 异步任务
│   │   │   ├── analysis_worker.py
│   │   │   └── merge_worker.py
│   │   └── resources/                     ← 图标、qss 样式
│   │
│   ├── core/                              ← 业务逻辑（复用原 Python）
│   │   ├── reader.py                      ★ 复用 IFmerge_1/analyzer/reader.py
│   │   ├── cleaner.py                     ★ 复用 IFmerge_1/analyzer/cleaner.py
│   │   ├── writer.py                      ★ 复用 IFmerge_1/analyzer/writer.py
│   │   ├── formatter.py                   ★ 复用 IFmerge_1/analyzer/formatter.py
│   │   ├── grouping_writer.py             新增（替代 result_generator.py）
│   │   ├── matrix_writer.py               ★ 复用 IFmerge/ebs_merger/matrix_exporter.py
│   │   └── template_filler.py             ★ 复用 IFmerge/ebs_merger/template_filler.py
│   │
│   ├── api/                               ← CAP API 客户端（新增）
│   │   ├── client.py                      主客户端
│   │   ├── auth.py                        OAuth2 client_credentials
│   │   ├── models.py                      pydantic DTO
│   │   └── exceptions.py
│   │
│   ├── config/
│   │   ├── settings.py                    .env 加载
│   │   └── paths.py                       output/、reference/ 路径
│   │
│   └── utils/
│       ├── logger.py
│       └── progress.py
│
├── reference/                             ← 随分发的参考主数据
│   ├── IF抽出_新フォーマット.xlsx
│   ├── 本社EBS現行IF一覧.xlsx
│   └── IF_Template.xlsm
│
├── output/                                ← 默认输出目录
│   ├── extracted/
│   ├── formatted/
│   └── （合并产物按 module 分目录）
│
├── tests/
│
└── build/
    ├── pyinstaller.spec                   ← 打包配置
    └── installer.iss                      ← Inno Setup 安装包（可选）
```

---

## 3. 布局

### 3.1 主窗口

```
┌──────────────────────────────────────────────────────────────────────────┐
│  IFmerge — EBS 接口设计书 解析・合并工具    [设置]  [帮助]  [─][□][×]  │
├──────────────────────────────────────────────────────────────────────────┤
│  ┌─ FileSelectionPanel ────────────────┐  ┌─ ProgressPanel ─────────┐  │
│  │  [选择文件]   已选 3 个：             │  │  [████░░░░░░] 35%       │  │
│  │  ☑ BDN-EPD-OF-093.xlsx              │  │  Job: abc-123           │  │
│  │  ☑ BDN-EPD-OF-094.xlsx              │  │  Phase: PHASE2_CHUNK_2  │  │
│  │  ☑ BDN-EPD-OF-095.xlsx              │  │  [取消]                  │  │
│  │  [清空]                              │  │                          │  │
│  │                                      │  │                          │  │
│  │  [▶ 开始解析]  [▶ 开始合并]          │  │                          │  │
│  └──────────────────────────────────────┘  └──────────────────────────┘  │
│                                                                          │
│  ┌─ ResultPreviewPanel ──────────────────────────────────────────────┐  │
│  │  Tabs: [字段汇总] [合并方案] [相似度矩阵]                          │  │
│  │  ┌──┬──────────┬──────────┬──────────┬──────────┬──────────┐    │  │
│  │  │No│文档管理号 │ IF 名     │ 表名     │ 字段 ID  │ 字段名   │    │  │
│  │  ├──┼──────────┼──────────┼──────────┼──────────┼──────────┤    │  │
│  │  │ 1│BDN-...   │受注ヘッダ │OE_ORDER  │ORDER_NO │ 注文番号  │    │  │
│  │  └──┴──────────┴──────────┴──────────┴──────────┴──────────┘    │  │
│  │  [打开输出目录]  [导出当前视图]                                    │  │
│  └────────────────────────────────────────────────────────────────────┘  │
├──────────────────────────────────────────────────────────────────────────┤
│  Status: 解析完成（3 文件 / 80 字段 / 35 秒） | CAP: 已连接 | v1.0     │
└──────────────────────────────────────────────────────────────────────────┘
```

### 3.2 区域分配

| 区域 | 占比 | 控件 |
|---|---|---|
| 标题栏 | 固定 高 | Logo + 设置 + 帮助 |
| 左侧文件选择区 | 宽 35% × 高 40% | 文件列表 + 操作按钮 |
| 右侧进度区 | 宽 65% × 高 40% | 进度条 + 阶段 + 取消 |
| 中部结果预览区 | 全宽 × 高 50% | Tabs + 表格 |
| 状态栏 | 固定 高 | 日志摘要 + 连接状态 + 版本 |

### 3.3 窗口尺寸

| 项 | 值 |
|---|---|
| 初始尺寸 | 1280 × 800 |
| 最小尺寸 | 960 × 600 |
| 可缩放 | ✅（控件按比例自适应） |

---

## 4. 各面板设计

### 4.1 FileSelectionPanel

| 控件 | 类型 | 行为 |
|---|---|---|
| [选择文件] 按钮 | `QPushButton` | 弹 `QFileDialog`，多选 `.xlsx/.xls/.xlsm` |
| 文件列表 | `QListWidget` | 显示已选文件 + checkbox（默认勾选） |
| [清空] 按钮 | `QPushButton` | 清空列表 |
| [▶ 开始解析] | `QPushButton`（primary） | 选中 ≥1 文件后激活，触发 `AnalysisWorker` |
| [▶ 开始合并] | `QPushButton` | 解析完成后激活；弹合并设置对话框 |

**校验**：
- 单文件大小 ≤ 20MB（超过提示拒绝）
- 文件总数 ≤ 10（建议分批）
- 文件可读性预检（无法打开的文件直接标红 + 提示）

### 4.2 ProgressPanel

| 控件 | 类型 | 数据源 |
|---|---|---|
| 进度条 | `QProgressBar`（0-100） | 轮询 Job.progress |
| 阶段标签 | `QLabel` | Job.phase 显示文本 |
| Job ID | `QLabel`（small） | 当前 Job UUID（前 8 位） |
| 处理日志 | `QPlainTextEdit`（可选） | 每秒追加一行轮询结果 |
| [取消] 按钮 | `QPushButton` | 终止 worker（注：CAP 侧 Job 仍会跑完） |

**进度阶段对应**：

| Job.phase | UI 显示文本 |
|---|---|
| `PENDING` | 等待中... |
| `PHASE1_RUNNING` | 识别接口结构... |
| `PHASE1_COMPLETED` | 结构识别完成 |
| `PHASE2_CHUNK_i_OF_N` | 抽取字段 i/N... |
| `BUILDING_RESULT` | 整理结果... |
| `AGGREGATING` | 集约接口... |
| `CLASSIFYING` | AI 分类... |
| `SIMILARITY` | 计算相似度... |
| `MERGING_*` | 合并 {模块} {场景}... |
| `COMPLETED` | ✅ 完成 |

### 4.3 ResultPreviewPanel

三个 Tab，按时机激活：

| Tab | 激活时机 | 数据源 | 控件 |
|---|---|---|---|
| 字段汇总 | 解析完成 | `aggregated records[]` | `QTableView` + 列排序 |
| 合并方案 | 合并完成 | `groups[]` | `QTreeView`（按 module → group → members） |
| 相似度矩阵 | 合并完成 | `similarityMatrices[]` | 自定义 SVG 热力图 + 模块切换下拉 |

**字段汇总 Tab** 8 列：`No / 文档管理号 / IF名 / 表名 / 表ID / 字段ID / 字段名 / 桁数`。

**合并方案 Tab** 树状结构：
```
▼ SD（销售）
   ▼ SD001 受注情報統合連携IF（3 个原接口 → 50 字段）
     ├─ 受注ヘッダ連携（BDN-093, 42 字段）
     ├─ 受注明細連携（BDN-094, 38 字段）
     └─ [展开字段集] → 弹窗显示 mergedFields
```

**相似度矩阵 Tab**：每模块一张热力图，颜色由 0%（白）→ 100%（深红）渐变；hover 显示具体数值。

底部操作栏：
| 按钮 | 行为 |
|---|---|
| [打开输出目录] | `os.startfile(output_dir)` |
| [导出当前视图] | 当前 Tab 的内容导出为 Excel |

### 4.4 SettingsDialog

模态对话框，菜单 `[设置]` 触发：

| 分组 | 项 | 类型 | 默认 |
|---|---|---|---|
| **连接** | CAP URL | `QLineEdit` | 从 .env 读 |
|  | XSUAA Token URL | `QLineEdit` | — |
|  | Client ID | `QLineEdit` | — |
|  | Client Secret | `QLineEdit`（密码模式） | — |
|  | [测试连接] | `QPushButton` | 调 `GET /actuator/health` |
| **路径** | 输出目录 | `QLineEdit` + [选择] | `./output` |
|  | 参考主数据 | `QLineEdit` + [选择] | `./reference/本社EBS現行IF一覧.xlsx` |
|  | 抽出模板 | 同上 | `./reference/IF抽出_新フォーマット.xlsx` |
|  | 合并模板 | 同上 | `./reference/IF_Template.xlsm` |
| **算法默认** | 相似度阈值 | `QDoubleSpinBox`（0.5–1.0） | 0.80 |
|  | 相似度模式 | `QComboBox`（max/avg） | max |
| **运行** | HTTP 超时（秒） | `QSpinBox` | 30 |
|  | 轮询间隔（秒） | `QSpinBox` | 2 |
|  | 日志级别 | `QComboBox` | INFO |
| **底部** | [确定] / [取消] / [恢复默认] | — | — |

配置写回 `.env` 文件。

### 4.5 合并设置弹窗

[▶ 开始合并] 时弹出：

```
┌──────────── 合并设置 ────────────┐
│ 相似度阈值：                       │
│ [───────●──────] 0.80              │
│  0.5            1.0                │
│                                    │
│ 计算模式：                         │
│  ◉ max（严格、推荐）               │
│  ○ avg（宽松）                     │
│                                    │
│        [取消]    [开始合并]         │
└────────────────────────────────────┘
```

---

## 5. 线程模型

### 5.1 总体结构

```
┌────────── Main UI Thread ──────────┐
│  PyQt 事件循环                       │
│  - 渲染界面                          │
│  - 响应用户操作                       │
│  - 处理 signal → 更新 UI             │
└──────────────┬───────────────────────┘
               │ start() / signal
               ▼
   ┌─────────────────────────────────┐
   │  AnalysisWorker (QThread)       │
   │  ─────────────────────────────  │
   │  for each file:                 │
   │    reader.read_excel()          │
   │    cleaner.clean()              │
   │    api.analyze() → jobId        │
   │    poll → status                │
   │      emit progress signal       │
   │    api.get_result() → records   │
   │    writer.write_output()        │
   │    formatter.write_new_format() │
   │  emit completed signal          │
   └─────────────────────────────────┘

   ┌─────────────────────────────────┐
   │  MergeWorker (QThread)          │
   │  ─────────────────────────────  │
   │  api.merge(records) → jobId     │
   │  poll → status                  │
   │  api.get_result() → groups      │
   │  grouping_writer.write()        │
   │  matrix_writer.write()          │
   │  template_filler.fill()         │
   │  emit completed signal          │
   └─────────────────────────────────┘
```

### 5.2 Signal / Slot 设计

每个 Worker 暴露 4 个 signal：

| Signal | 参数 | 用途 |
|---|---|---|
| `started` | — | UI 切换到"运行中" |
| `progress` | `(int progress, str phase)` | 更新进度条 |
| `log` | `(str message)` | 状态栏追加 |
| `completed` | `(dict result)` | UI 切到结果 Tab |
| `failed` | `(Exception e)` | 弹错误对话框 |

UI 侧通过 `worker.progress.connect(self.on_progress)` 接收。

### 5.3 并发控制

| 规则 | 实现 |
|---|---|
| 同一时刻只有一个 Worker 在跑 | UI 在 worker 启动时禁用所有触发按钮 |
| 用户点 [取消]：终止 worker | `worker.requestInterruption()` + worker 内部周期检查 |
| 主线程绝不阻塞 | 所有 IO（Excel 读写 + HTTP）都在 QThread |
| 进度更新合并 | 多个 progress signal 在 100ms 内合并为一个 |

### 5.4 取消语义

| 时机 | 行为 |
|---|---|
| Excel 读取 / 清洗阶段取消 | Worker 立即退出，无副作用 |
| HTTP 提交阶段取消 | 等当前请求完成（数毫秒）后退出 |
| 轮询阶段取消 | 立即停止轮询；**CAP 端 Job 仍会继续跑**（无法终止远端） |
| Excel 写出阶段取消 | 当前文件写完后停止，已生成的文件保留 |

---

## 6. 错误处理

### 6.1 错误分类与 UI 行为

| 错误类型 | 触发 | UI 行为 |
|---|---|---|
| **文件错误** | Excel 损坏 / 格式不支持 | 该文件标红 + 跳过 + 状态栏提示，其他文件继续 |
| **本地权限错误** | output 目录无写权限 | 弹窗 + 引导改设置 |
| **网络错误** | 连不上 CAP（DNS / 拒绝） | 状态栏红色 + 提示检查 VPN/URL；不进 worker |
| **认证错误（401）** | client_id/secret 错 | 弹窗"凭证错误，请检查设置" |
| **权限错误（403）** | scope 不足 | 弹窗"无权访问，请联系管理员" |
| **入力错误（400）** | CAP 拒绝 JSON | 状态栏显示 CAP 返回 message |
| **服务器错误（500）** | CAP 内部异常 | 状态栏 + 提示用户查看 CAP 日志 |
| **Job 失败** | LLM 失败 / 解析失败 | 弹窗显示 `job.error.code + message` + 重试按钮 |
| **Job 超时** | 60 秒内未完成 | 状态栏提示"长时间无响应，是否继续等待" |
| **Job TTL 过期** | 404 NOT_FOUND on poll | 自动重新提交（最多 1 次） |
| **参考主数据缺失** | reference/*.xlsx 不存在 | 启动时检查 + 警告（不阻塞，但新フォーマット 会缺送受信系统） |
| **磁盘空间不足** | 写 Excel 抛 OSError | 弹窗提示用户释放空间 |

### 6.2 重试策略

| 操作 | 重试 |
|---|---|
| HTTP 提交（POST /analyze, /merge） | 网络错误时重试 2 次（5 秒间隔） |
| 轮询（GET /jobs/{id}） | 网络错误时持续重试，每 2 秒一次（最多 60 秒） |
| 取结果（GET /result） | 重试 2 次 |
| 文件级 Excel 读取 | 失败即跳过，不重试 |

### 6.3 错误对话框格式

```
┌──── ⚠ 错误 ────────────────────────────┐
│                                        │
│  解析任务失败                            │
│                                        │
│  错误码：LLM_RETRY_EXHAUSTED            │
│  原因：SAP AI Core 调用 3 次后仍失败     │
│  时间：2026-06-02 13:45:12              │
│                                        │
│  详细信息：                              │
│  Connection timeout after 30s          │
│                                        │
│  [复制错误]  [重试]  [关闭]              │
└────────────────────────────────────────┘
```

---

## 7. CAP API 映射

### 7.1 用户操作 → CAP 端点

| GUI 动作 | HTTP 调用 | 触发时机 |
|---|---|---|
| 启动时测试连接 | `GET /actuator/health` | App 启动 + 设置对话框 [测试连接] |
| [▶ 开始解析] 每个文件 | `POST /api/v1/analyze` | AnalysisWorker 逐文件触发 |
| 轮询解析状态 | `GET /api/v1/analyses/{id}` | 每 2 秒，直到 SUCCEEDED / FAILED |
| 取解析结果 | `GET /api/v1/analyses/{id}/result` | 状态变 SUCCEEDED 后立即 |
| [▶ 开始合并] | `POST /api/v1/merge` | 合并设置弹窗 [开始合并] |
| 轮询合并状态 | `GET /api/v1/merges/{id}` | 同上 |
| 取合并结果 | `GET /api/v1/merges/{id}/result` | 同上 |

### 7.2 请求构造

**POST /api/v1/analyze**：

```python
body = {
    "fileName": file_path.name,
    "sheets": [
        {
            "name": s.name,
            "headers": s.headers,
            "rows": s.rows
        }
        for s in cleaned_sheets
    ],
    "options": {
        "phase1HeadRows": settings.phase1_head_rows,
        "maxChunkRows": settings.max_chunk_rows
    }
}
```

**POST /api/v1/merge**：

```python
body = {
    "records": all_records,        # 多次 analyze 累积的 records
    "options": {
        "threshold": settings.threshold,
        "mode": settings.mode      # "max" or "avg"
    }
}
```

### 7.3 鉴权

```python
# 启动时取一次 token，缓存到过期前刷新
def get_token():
    if cached_token and now < expires_at - 60:
        return cached_token
    resp = requests.post(
        f"{xsuaa_url}/oauth/token",
        auth=(client_id, client_secret),
        data={"grant_type": "client_credentials"}
    )
    data = resp.json()
    cached_token = data["access_token"]
    expires_at = now + data["expires_in"]
    return cached_token

# 每个请求带 token
headers = {"Authorization": f"Bearer {get_token()}"}
```

### 7.4 错误响应处理

| HTTP 状态 | 处理 |
|---|---|
| 201 / 200 | 正常，解析 JSON |
| 400 | 解析 `ErrorResponseDto.message`，状态栏显示 |
| 401 | 清空 token 缓存 + 重试一次；仍失败则弹窗 |
| 403 | 弹窗，不重试 |
| 404 | 看上下文：getJob → "Job 过期"，其他 → 弹窗 |
| 409 | 仅 getResult，提示"Job 未完成" |
| 5xx | 网络重试逻辑 + 状态栏 |

---

## 8. Excel 格式

### 8.1 输入格式

| 项 | 要求 |
|---|---|
| 扩展名 | `.xlsx` / `.xls` / `.xlsm` |
| 单文件大小 | ≤ 20 MB |
| 单次提交 | ≤ 10 文件（建议） |
| Sheet 结构 | 至少有一张含字段表的 Sheet（含表名 / 表ID / 字段ID / 字段名 / 桁数） |
| 删除标记识别 | 删除线 / 对角划叉 / 富文本部分删除 自动跳过 |
| 文件命名 | 建议含文档管理号（如 `BDN-EPD-OF-093.xlsx`），便于 新フォーマット ファジーマッチ |

### 8.2 输出产物（5 类）

#### ① 抽出結果 Excel（解析阶段产出）

| 项 | 值 |
|---|---|
| 文件名 | `output/extracted/EBS定義書_抽出結果_YYYYMMDD_HHMMSS.xlsx` |
| 数量 | 1 个（所有输入文件汇总） |
| Sheet 名 | `抽出結果` |
| 列 | `No., 文書管理番号, IF名, EBSテーブル名, EBSテーブルID, 項目ID, 項目名, 桁数` |
| 模板依赖 | 无（程序生成） |
| 复用代码 | `core/writer.py` |

#### ② 新フォーマット Excel（解析阶段产出）

| 项 | 值 |
|---|---|
| 文件名 | `output/formatted/IF抽出_{源文件名}.xlsx` |
| 数量 | N 个（每输入文件一份） |
| Sheet | 4 张（表紙 / 改訂履歴 / 対象IF / IFマッピング定義） |
| 模板依赖 | `reference/IF抽出_新フォーマット.xlsx` |
| 数据来源 | records + 参考主数据 `本社EBS現行IF一覧.xlsx` ファジーマッチ |
| 复用代码 | `core/formatter.py` |

#### ③ グルーピング結果 Excel（合并阶段产出）

| 项 | 值 |
|---|---|
| 文件名 | `output/グルーピング結果.xlsx` |
| 数量 | 1 个 |
| Sheet | 1 张 |
| 列（12 列） | `No., 文書管理番号, IF名, モジュール, 業務内容, 項目数, IF概要, 代表項目名, グルーピングID, マージ要否, グルーピング後のIF名, グルーピングの根拠` |
| `マージ要否` 值 | `○`（合并）/ `×`（独立） — 由 JSON `mergeRequired` boolean 转换 |
| 模板依赖 | 无 |
| 复用代码 | `core/grouping_writer.py`（新增，替代原 result_generator） |

#### ④ 類似度マトリックス Excel（合并阶段产出）

| 项 | 值 |
|---|---|
| 文件名 | `output/{module}/類似度マトリックス_{module}.xlsx` |
| 数量 | M 个（每 SAP 模块一份） |
| Sheet | N 张（每业务场景一张） |
| 内容 | 两个矩阵：上三角 `類似度最高値` + 完整 `類似度詳細値` |
| 数值表现 | 百分比（如 `85.0%`） |
| 模板依赖 | 无 |
| 复用代码 | `core/matrix_writer.py` |

#### ⑤ 合并模板 xlsm（合并阶段产出）

| 项 | 值 |
|---|---|
| 文件名 | `output/{module}/{groupingId}_{合并名}.xlsm` |
| 数量 | K 个（每合并组一份，仅 mergeRequired=true 的组） |
| 内容 | 模板 + 表头（G4=文档号、Q4=合并名、AF4/AQ4=日期）+ 字段表（第 28 行起，每字段占 2 行） |
| 字段集 | 合并组内所有 IF 的字段，按 `(EBSテーブルID, 項目ID)` 去重 |
| 模板依赖 | `reference/IF_Template.xlsm`（**含 VBA 宏**） |
| 加载方式 | `openpyxl.load_workbook(keep_vba=True)` |
| 模板超长处理 | 第 11 个字段起复制第 10 个字段（第 46-47 行）的行格式和合并单元格 |
| 复用代码 | `core/template_filler.py` |

### 8.3 输出目录布局

```
output/
├── analyzer.log
├── extracted/
│   └── EBS定義書_抽出結果_20260602_134512.xlsx
├── formatted/
│   ├── IF抽出_BDN-EPD-OF-093.xlsx
│   ├── IF抽出_BDN-EPD-OF-094.xlsx
│   └── IF抽出_BDN-EPD-OF-095.xlsx
├── グルーピング結果.xlsx
├── SD/
│   ├── 類似度マトリックス_SD.xlsx
│   ├── SD001_受注情報統合連携IF.xlsm
│   └── SD002_出荷指示統合連携IF.xlsm
├── MM/
│   ├── 類似度マトリックス_MM.xlsx
│   └── MM001_購買発注統合連携IF.xlsm
└── FI/
    ├── 類似度マトリックス_FI.xlsx
    └── FI001_会計仕訳連携IF.xlsm
```

### 8.4 参考主数据（随分发）

| 文件 | 用途 | 哪个产物依赖 |
|---|---|---|
| `reference/IF抽出_新フォーマット.xlsx` | 新フォーマット 模板（4 sheet 布局 + 样式） | ② |
| `reference/本社EBS現行IF一覧.xlsx` | 文档号 ↔ 收发系统 主数据（K/L/M 列） | ②（_fuzzy_match） |
| `reference/IF_Template.xlsm` | 合并模板（VBA + 字段表布局） | ⑤ |

启动时检查这三个文件是否存在；缺失则在状态栏警告（不阻塞，但相关产物会降级 / 缺失字段）。
