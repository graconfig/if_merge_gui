"""解析后台 Worker（QThread）。

流程：reader → cleaner → POST /analyze → poll → get result → writer + formatter
"""

import logging
from dataclasses import asdict
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from ifmerge_gui.api.client import CapApiClient
from ifmerge_gui.api.exceptions import ApiException
from ifmerge_gui.config.settings import Settings
from ifmerge_gui.core.cleaner import clean_sheet_data
from ifmerge_gui.core.formatter import write_new_format
from ifmerge_gui.core.models import records_from_json, InterfaceRecord
from ifmerge_gui.core.reader import read_excel
from ifmerge_gui.core.writer import write_output_excel

logger = logging.getLogger('ifmerge_gui.ui.workers.analysis')


class AnalysisWorker(QThread):

    started_processing = pyqtSignal()
    progress = pyqtSignal(int, str)       # (percent, phase_text)
    log = pyqtSignal(str)
    completed = pyqtSignal(list)          # all records (dataclass)
    failed = pyqtSignal(Exception)

    def __init__(self, files: list[Path],
                 client: CapApiClient,
                 settings: Settings,
                 parent=None):
        super().__init__(parent)
        self.files = files
        self.client = client
        self.settings = settings
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True
        self.requestInterruption()

    def run(self) -> None:
        try:
            self.started_processing.emit()
            all_records: list[InterfaceRecord] = []

            for idx, file_path in enumerate(self.files, 1):
                if self._cancel:
                    self.log.emit("用户取消")
                    return

                total = len(self.files)
                base_percent = int((idx - 1) / total * 100)
                self.progress.emit(base_percent, f"[{idx}/{total}] 读取 {file_path.name}")
                self.log.emit(f"开始处理 {file_path.name}")

                # ① 本地读 Excel
                sheets = read_excel(file_path)

                # ② 清洗
                cleaned = []
                for s in sheets:
                    c = clean_sheet_data(s)
                    if c is not None:
                        cleaned.append(c)
                if not cleaned:
                    self.log.emit(f"{file_path.name}: 全 sheet 清洗后为空，跳过")
                    continue

                # ③ 调 CAP /analyze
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
                    },
                )
                self.log.emit(f"{file_path.name}: Job {job.id} 提交成功")

                # ④ 轮询
                def on_poll(p, phase):
                    overall = base_percent + int(p / total)
                    self.progress.emit(min(overall, 99), f"[{idx}/{total}] {phase}")

                self.client.wait_for_job(
                    job_id=job.id,
                    service="analyses",
                    on_progress=on_poll,
                    timeout_seconds=600,
                    should_cancel=lambda: self._cancel,
                )

                # ⑤ 取结果
                result = self.client.get_analyze_result(job.id)
                records_json = (result.result or {}).get("records", [])
                records = records_from_json(records_json)
                all_records.extend(records)
                self.log.emit(
                    f"{file_path.name}: 抽出 {len(records)} 条 records")

                # ⑥ 本地写 新フォーマット（每个文件一份）
                try:
                    write_new_format(
                        records=[asdict(r) for r in records],
                        if_name=(result.result or {}).get("ifName", ""),
                        input_filename=file_path.name,
                        template_path=Path(self.settings.template_path),
                        reference_path=Path(self.settings.reference_path),
                        output_dir=Path(self.settings.output_dir),
                    )
                    self.log.emit(f"{file_path.name}: 新フォーマット 生成完成")
                except Exception as e:
                    self.log.emit(f"{file_path.name}: 新フォーマット 生成失败 {e}")

            # ⑦ 写汇总抽出 Excel
            if all_records:
                path = write_output_excel(all_records, self.settings.output_dir)
                self.log.emit(f"抽出結果 Excel: {path}")

            self.progress.emit(100, "完成")
            self.completed.emit(all_records)

        except ApiException as e:
            logger.exception("Analyze API failed")
            self.failed.emit(e)
        except Exception as e:
            logger.exception("Analyze worker failed")
            self.failed.emit(e)
