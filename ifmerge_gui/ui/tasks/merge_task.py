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
        self._extractor = None
        self._last_phase = None

    def cancel(self) -> None:
        self._cancel = True
        if self._extractor is not None:
            self._extractor.cancel()  # 传播取消到正在跑的解析阶段

    def _log_phase_change(self, phase: str) -> None:
        if phase and phase != self._last_phase:
            self._last_phase = phase
            self.on_log(describe_phase(phase))

    def run(self) -> None:
        try:
            # ① 复用解析逻辑:原始 Excel(文件夹递归结果或选中文件)→ 完整 records
            self._extractor = AnalyzeTask(
                files=self.files, output_dir=self.output_dir,
                client=self.client, settings=self.settings,
                on_progress=self.on_progress, on_log=self.on_log,
                on_done=lambda *_: None, on_failed=lambda *_: None,
            )
            extractor = self._extractor
            if self._cancel:  # 已在 start 前取消
                extractor.cancel()
            records = extractor._extract_records(self.files)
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
            self.on_log(f"合并完成: {len(result.groups)} groups, "
                        f"{len(result.similarityMatrices)} matrices")
            result_dict = result.model_dump()
            output_dir = self.output_dir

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
