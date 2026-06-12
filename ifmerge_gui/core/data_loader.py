"""抽出結果 Excel 加载器。

把解析阶段产出的「抽出結果 Excel」读取并转换为 InterfaceRecord 列表,
供合并流程提交 CAP /api/v1/merge。

移植自参考工程 ifmerge-merge-gui/core/data_loader.py 的列校验逻辑。
合并必须喂这 8 列抽出結果(7 个有值字段),与参考工程保持一致。
"""

import logging
from pathlib import Path

import pandas as pd

from ifmerge_gui.core.models import InterfaceRecord

logger = logging.getLogger('ifmerge_gui.core.data_loader')

# 抽出結果 Excel 的必需列(与 core/writer.py 写出的表头一致)
REQUIRED_COLUMNS = [
    'No.',
    '文書管理番号',
    'IF名',
    'EBSテーブル名',
    'EBSテーブルID',
    '項目ID',
    '項目名',
    '桁数',
]

# 列名 → InterfaceRecord 字段
_COLUMN_TO_FIELD = {
    '文書管理番号': 'document_number',
    'IF名': 'if_name',
    'EBSテーブル名': 'ebs_table_name',
    'EBSテーブルID': 'ebs_table_id',
    '項目ID': 'item_id',
    '項目名': 'item_name',
    '桁数': 'digit_count',
}


def _cell(value) -> str:
    """单元格值规范化:NaN/None → '';writer 写出的占位符 '-' → '';其余转 str 去空白。"""
    if value is None:
        return ''
    if isinstance(value, float) and pd.isna(value):
        return ''
    s = str(value).strip()
    if s in ('-', 'nan', 'NaN'):
        return ''
    return s


def _validate_columns(df: pd.DataFrame, file_name: str) -> None:
    actual = set(df.columns)
    missing = [c for c in REQUIRED_COLUMNS if c not in actual]
    if missing:
        raise ValueError(
            f"'{file_name}' 缺少以下必需列:{', '.join(missing)}")


def load_excel(file_path: Path) -> list[InterfaceRecord]:
    """读取单个抽出結果 Excel → InterfaceRecord 列表。

    Raises:
        FileNotFoundError: 文件不存在
        ValueError: 缺列 / 空文件 / 读取失败(错误消息含文件名)
    """
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(f"找不到输入文件 '{file_path.name}'")

    try:
        df = pd.read_excel(file_path, engine='openpyxl')
    except Exception as e:
        raise ValueError(
            f"无法读取 Excel 文件 '{file_path.name}',请确认格式正确。详细:{e}")

    if df.empty:
        raise ValueError(f"'{file_path.name}' 不包含任何数据行")

    _validate_columns(df, file_path.name)

    records: list[InterfaceRecord] = []
    for _, row in df.iterrows():
        kwargs = {
            field: _cell(row.get(col))
            for col, field in _COLUMN_TO_FIELD.items()
        }
        records.append(InterfaceRecord(**kwargs))

    logger.info("%s: 读取 %d 条 records", file_path.name, len(records))
    return records


def load_records(paths: list[Path]) -> list[InterfaceRecord]:
    """读取多个抽出結果 Excel,汇总为单个 InterfaceRecord 列表。"""
    all_records: list[InterfaceRecord] = []
    for p in paths:
        all_records.extend(load_excel(p))
    return all_records
