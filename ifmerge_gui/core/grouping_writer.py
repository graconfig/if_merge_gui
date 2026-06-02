"""グルーピング結果.xlsx 出力（合并結果汇总）。

源自原 Python IFmerge/ebs_merger/result_generator.py:152-178 的写 Excel 部分，
改为消费 CAP MergeResult JSON。
"""

import logging
import os
from pathlib import Path
from typing import Any

import pandas as pd

logger = logging.getLogger('ifmerge_gui.core.grouping_writer')

# 与原 Python result_generator.py 一致的 12 列顺序
COLUMNS = [
    'No.', '文書管理番号', 'IF名', 'モジュール', '業務内容',
    '項目数', 'IF概要', '代表項目名', 'グルーピングID',
    'マージ要否', 'グルーピング後のIF名', 'グルーピングの根拠'
]


def write_grouping_result(merge_result: dict[str, Any],
                          output_dir: str | Path) -> Path:
    """生成 グルーピング結果.xlsx。

    Args:
        merge_result: CAP MergeResult JSON dict（含 groups[]）
        output_dir: 输出根目录

    Returns:
        生成的 xlsx 路径
    """
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    file_path = output_path / "グルーピング結果.xlsx"

    rows = []
    no = 1
    for group in merge_result.get('groups', []):
        grouping_id = group.get('groupingId', '')
        module = group.get('module', '')
        scenario = group.get('scenario', '')
        merge_required = '○' if group.get('mergeRequired') else '×'
        merged_if_name = group.get('mergedIfName', '')

        for member in group.get('members', []):
            representative_items = member.get('representativeItems', []) or []
            rep_str = ', '.join(representative_items) if representative_items else ''
            rows.append({
                'No.': no,
                '文書管理番号': member.get('documentNumber', ''),
                'IF名': member.get('ifName', ''),
                'モジュール': module,
                '業務内容': scenario,
                '項目数': member.get('itemCount', 0),
                'IF概要': member.get('ifSummary', ''),
                '代表項目名': rep_str,
                'グルーピングID': grouping_id,
                'マージ要否': merge_required,
                'グルーピング後のIF名': merged_if_name,
                'グルーピングの根拠': member.get('groupingReason', ''),
            })
            no += 1

    if not rows:
        logger.warning("没有 groups 数据，仍生成空 Excel")
        df = pd.DataFrame(columns=COLUMNS)
    else:
        df = pd.DataFrame(rows, columns=COLUMNS)

    df.to_excel(file_path, index=False, engine='openpyxl')
    logger.info("グルーピング結果 写入: %s（%d 行）", file_path, len(rows))
    return file_path
