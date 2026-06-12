"""解析后台任务(threading)。

流程:递归扫描文件夹 → reader → cleaner → POST /analyze → poll
       → get result → writer + formatter
逻辑迁移自旧 workers/analysis_worker.py;输入改为文件夹,回调代替 Qt 信号。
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
from ifmerge_gui.i18n import t
from ifmerge_gui.ui.utils.phase_text import describe_phase

logger = logging.getLogger('ifmerge_gui.ui.tasks.analyze')


class AnalyzeTask(threading.Thread):

    def __init__(self, files: list[Path], output_dir: Path,
                 client: CapApiClient, settings: Settings,
                 on_progress: Callable[[int, str], None],
                 on_log: Callable[[str], None],
                 on_done: Callable[[list], None],
                 on_failed: Callable[[Exception], None]):
        super().__init__(daemon=True)
        self.files = [Path(f) for f in files]
        self.output_dir = Path(output_dir)
        self.client = client
        self.settings = settings
        self.on_progress = on_progress
        self.on_log = on_log
        self.on_done = on_done
        self.on_failed = on_failed
        self._cancel = False
        self._last_phase = None

    def cancel(self) -> None:
        self._cancel = True

    def _log_phase_change(self, phase: str) -> None:
        """phase 变化时,把中文描述写入日志框(进度条文本不受影响)。"""
        if phase and phase != self._last_phase:
            self._last_phase = phase
            self.on_log(describe_phase(phase))

    def _extract_records(self, files: list[Path]) -> list[InterfaceRecord]:
        """对 files 逐个 解析 + 落地新フォーマット,返回全部 records。"""
        all_records: list[InterfaceRecord] = []
        total = len(files)
        for idx, file_path in enumerate(files, 1):
            if self._cancel:
                self.on_log(t("log.cancelled"))
                return all_records
            base_percent = int((idx - 1) / total * 100) if total else 0
            self.on_progress(base_percent, f"[{idx}/{total}] 读取 {file_path.name}")
            self.on_log(t("log.start_file", name=file_path.name))
            sheets = read_excel(file_path)
            cleaned = [c for c in (clean_sheet_data(s) for s in sheets) if c is not None]
            if not cleaned:
                self.on_log(t("log.empty_sheets", name=file_path.name))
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
            self.on_log(t("log.job_submitted", name=file_path.name, job=job.id))

            def on_poll(p, phase, _bp=base_percent):
                overall = _bp + int(p / total) if total else p
                self.on_progress(min(overall, 99), f"[{idx}/{total}] {phase}")
                self._log_phase_change(phase)

            self.client.wait_for_job(
                job_id=job.id, service="analyses", on_progress=on_poll,
                timeout_seconds=600, should_cancel=lambda: self._cancel,
            )
            result = self.client.get_analyze_result(job.id)
            records_json = (result.result or {}).get("records", [])
            records = records_from_json(records_json)
            all_records.extend(records)
            self.on_log(t("log.extracted", name=file_path.name, n=len(records)))
            try:
                write_new_format(
                    records=[asdict(r) for r in records],
                    if_name=(result.result or {}).get("ifName", ""),
                    input_filename=file_path.name,
                    template_path=Path(self.settings.template_path),
                    reference_path=Path(self.settings.reference_path),
                    output_dir=self.output_dir,
                )
                self.on_log(t("log.newformat_ok", name=file_path.name))
            except Exception as e:
                self.on_log(t("log.newformat_fail", name=file_path.name, error=e))
        return all_records

    def run(self) -> None:
        try:
            all_records = self._extract_records(self.files)
            if self._cancel:
                return
            if all_records:
                path = write_output_excel(all_records, str(self.output_dir))
                self.on_log(t("log.extracted_excel", path=path))
            self.on_progress(100, "完成")
            self.on_done(all_records)

        except ApiException as e:
            logger.exception("Analyze API failed")
            self.on_failed(e)
        except Exception as e:
            logger.exception("Analyze task failed")
            self.on_failed(e)
