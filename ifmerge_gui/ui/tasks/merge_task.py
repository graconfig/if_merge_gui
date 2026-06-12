"""合并后台任务(threading)。

流程:读取抽出結果 Excel(8 列)→ load_records → POST /merge → poll
       → get result → 生成 グルーピング結果 / 矩阵 / 模板
与参考工程 ifmerge-merge-gui 对齐:合并只喂抽出結果的 7 个字段,不重新解析。
"""

import logging
import threading
from dataclasses import asdict
from pathlib import Path
from typing import Callable

from ifmerge_gui.api.client import CapApiClient
from ifmerge_gui.api.exceptions import ApiException
from ifmerge_gui.config.settings import Settings
from ifmerge_gui.core.data_loader import load_excel
from ifmerge_gui.core.grouping_writer import write_grouping_result
from ifmerge_gui.core.matrix_writer import write_matrices_from_json
from ifmerge_gui.core.template_filler import fill_groups_from_json
from ifmerge_gui.i18n import t
from ifmerge_gui.ui.utils.phase_text import describe_phase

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

    def __init__(self, files: list[Path], output_dir: Path,
                 threshold: float, mode: str,
                 client: CapApiClient, settings: Settings,
                 on_progress: Callable[[int, str], None],
                 on_log: Callable[[str], None],
                 on_done: Callable[[dict], None],
                 on_failed: Callable[[Exception], None]):
        super().__init__(daemon=True)
        self.files = [Path(f) for f in files]
        self.output_dir = Path(output_dir)
        self.threshold = threshold
        self.mode = mode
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
        if phase and phase != self._last_phase:
            self._last_phase = phase
            self.on_log(describe_phase(phase))

    def run(self) -> None:
        try:
            # ① 读取抽出結果 Excel(8 列)→ records;日志逐文件,与解析页格式一致
            records = []
            total = len(self.files)
            for idx, f in enumerate(self.files, 1):
                if self._cancel:
                    self.on_log(t("log.cancelled"))
                    self.on_done({})
                    return
                self.on_progress(int((idx - 1) / total * 5) if total else 0,
                                 f"[{idx}/{total}] 读取 {f.name}")
                self.on_log(t("log.start_file", name=f.name))
                recs = load_excel(f)
                records.extend(recs)
                self.on_log(t("log.extracted", name=f.name, n=len(recs)))
            if not records:
                self.on_log(t("log.no_records"))
                self.on_progress(100, "完成")
                self.on_done({})
                return

            # ② 提交 merge
            self.on_log(t("log.merge_submit", n=len(records),
                          threshold=self.threshold, mode=self.mode))
            records_json = [to_camel(asdict(r)) for r in records]
            job = self.client.submit_merge(
                records=records_json,
                options={"threshold": self.threshold, "mode": self.mode,
                         "model": self.settings.llm_model},
            )
            self.on_log(t("log.merge_job", job=job.id))

            def on_poll(p, phase):
                self.on_progress(p, phase)
                self._log_phase_change(phase)

            self.client.wait_for_job(
                job_id=job.id, service="merges",
                on_progress=on_poll,
                timeout_seconds=600, should_cancel=lambda: self._cancel,
            )

            # ③ 取结果
            result = self.client.get_merge_result(job.id)
            self.on_log(t("log.merge_done", groups=len(result.groups),
                          matrices=len(result.similarityMatrices)))
            result_dict = result.model_dump()
            output_dir = self.output_dir

            try:
                p = write_grouping_result(result_dict, output_dir)
                self.on_log(t("log.grouping_ok", name=p.name))
            except Exception as e:
                self.on_log(t("log.grouping_fail", error=e))
            try:
                paths = write_matrices_from_json(
                    result_dict.get('similarityMatrices', []), output_dir)
                self.on_log(t("log.matrix_ok", n=len(paths)))
            except Exception as e:
                self.on_log(t("log.matrix_fail", error=e))
            try:
                tpl = fill_groups_from_json(
                    result_dict.get('groups', []),
                    template_path=self.settings.merged_template_path,
                    output_dir=output_dir)
                self.on_log(t("log.template_ok", n=len(tpl)))
            except Exception as e:
                self.on_log(t("log.template_fail", error=e))

            self.on_progress(100, "完成")
            self.on_done(result_dict)

        except ApiException as e:
            logger.exception("Merge API failed")
            self.on_failed(e)
        except Exception as e:
            logger.exception("Merge task failed")
            self.on_failed(e)
