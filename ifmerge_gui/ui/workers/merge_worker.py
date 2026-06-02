"""合并后台 Worker（QThread）。

流程：POST /merge → poll → get result → 生成 グルーピング結果 / 矩阵 / 模板
"""

import logging
from dataclasses import asdict
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal

from ifmerge_gui.api.client import CapApiClient
from ifmerge_gui.api.exceptions import ApiException
from ifmerge_gui.config.settings import Settings
from ifmerge_gui.core.grouping_writer import write_grouping_result
from ifmerge_gui.core.matrix_writer import write_matrices_from_json
from ifmerge_gui.core.models import InterfaceRecord
from ifmerge_gui.core.template_filler import fill_groups_from_json

logger = logging.getLogger('ifmerge_gui.ui.workers.merge')


class MergeWorker(QThread):

    started_processing = pyqtSignal()
    progress = pyqtSignal(int, str)
    log = pyqtSignal(str)
    completed = pyqtSignal(dict)           # MergeResult JSON
    failed = pyqtSignal(Exception)

    def __init__(self, records: list[InterfaceRecord],
                 threshold: float,
                 mode: str,
                 client: CapApiClient,
                 settings: Settings,
                 parent=None):
        super().__init__(parent)
        self.records = records
        self.threshold = threshold
        self.mode = mode
        self.client = client
        self.settings = settings
        self._cancel = False

    def cancel(self) -> None:
        self._cancel = True
        self.requestInterruption()

    def run(self) -> None:
        try:
            self.started_processing.emit()
            self.log.emit(f"合并任务提交：{len(self.records)} records, "
                          f"threshold={self.threshold}, mode={self.mode}")

            # ① 提交 merge
            records_json = [self._to_camel(asdict(r)) for r in self.records]
            job = self.client.submit_merge(
                records=records_json,
                options={"threshold": self.threshold, "mode": self.mode},
            )
            self.log.emit(f"Merge Job {job.id} 提交成功")

            # ② 轮询
            def on_poll(p, phase):
                self.progress.emit(p, phase)

            self.client.wait_for_job(
                job_id=job.id,
                service="merges",
                on_progress=on_poll,
                timeout_seconds=600,
                should_cancel=lambda: self._cancel,
            )

            # ③ 取结果
            result = self.client.get_merge_result(job.id)
            self.log.emit(
                f"合并完成: {len(result.groups)} groups, "
                f"{len(result.similarityMatrices)} matrices")

            # ④ 本地写 グルーピング結果 / 矩阵 / 模板
            result_dict = result.model_dump()
            output_dir = Path(self.settings.output_dir)

            # ④-1 グルーピング結果.xlsx（1 个）
            try:
                p = write_grouping_result(result_dict, output_dir)
                self.log.emit(f"グルーピング結果: {p.name}")
            except Exception as e:
                self.log.emit(f"⚠ グルーピング結果 生成失败: {e}")

            # ④-2 類似度マトリックス_*.xlsx（每模块 1 个）
            try:
                matrix_paths = write_matrices_from_json(
                    result_dict.get('similarityMatrices', []), output_dir)
                self.log.emit(f"類似度マトリックス: {len(matrix_paths)} 个")
            except Exception as e:
                self.log.emit(f"⚠ 類似度マトリックス 生成失败: {e}")

            # ④-3 合并模板 xlsm（每合并组 1 个）
            try:
                tpl_paths = fill_groups_from_json(
                    result_dict.get('groups', []),
                    template_path=self.settings.merged_template_path,
                    output_dir=output_dir,
                )
                self.log.emit(f"合并模板: {len(tpl_paths)} 个")
            except Exception as e:
                self.log.emit(f"⚠ 合并模板 生成失败: {e}")

            self.progress.emit(100, "完成")
            self.completed.emit(result_dict)

        except ApiException as e:
            logger.exception("Merge API failed")
            self.failed.emit(e)
        except Exception as e:
            logger.exception("Merge worker failed")
            self.failed.emit(e)

    @staticmethod
    def _to_camel(d: dict) -> dict:
        """snake_case dataclass → camelCase JSON。"""
        mapping = {
            'document_number': 'documentNumber',
            'if_name': 'ifName',
            'ebs_table_name': 'ebsTableName',
            'ebs_table_id': 'ebsTableId',
            'item_id': 'itemId',
            'item_name': 'itemName',
            'digit_count': 'digitCount',
            'item_description': 'itemDescription',
            'data_type': 'dataType',
            'digit_decimal': 'digitDecimal',
            'dev_type': 'devType',
            'is_key': 'isKey',
            'required': 'required',
            'remarks': 'remarks',
        }
        return {mapping.get(k, k): v for k, v in d.items()}
