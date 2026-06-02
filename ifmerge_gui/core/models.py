"""GUI 端的数据模型。

CAP API 返回 JSON，GUI 端转换为 dataclass 后传给 writer / formatter / matrix_writer / template_filler。
与原 Python 工程的 InterfaceRecord / IFInfo 结构一致，仅迁移命名空间。
"""

from dataclasses import dataclass, field
from typing import Set, Tuple, List, Dict, Any


@dataclass
class InterfaceRecord:
    """接口設計書から抽出された 1 行分のレコード。
    与原 Python IFmerge_1/analyzer/parser.py:17-34 一致。
    """
    document_number: str
    if_name: str
    ebs_table_name: str
    ebs_table_id: str
    item_id: str
    item_name: str
    digit_count: str
    item_description: str = ''
    data_type: str = ''
    digit_decimal: str = ''
    dev_type: str = ''
    is_key: str = ''
    required: str = ''
    remarks: str = ''


@dataclass
class IFInfo:
    """IF のメタ情報と特徴。
    与原 Python IFmerge/ebs_merger/if_grouper.py:11-18 一致。
    用于 matrix_writer / template_filler 内部计算。
    """
    if_name: str
    doc_number: str
    field_pairs: Set[Tuple[str, str]] = field(default_factory=set)
    item_count: int = 0
    representative_item: str = ''


# ========== CAP JSON → dataclass コンバータ ==========

def record_from_dict(d: Dict[str, Any]) -> InterfaceRecord:
    """CAP API 返回的 record JSON dict → InterfaceRecord。
    JSON 字段名是 camelCase，dataclass 是 snake_case。
    """
    return InterfaceRecord(
        document_number=d.get('documentNumber', '') or '',
        if_name=d.get('ifName', '') or '',
        ebs_table_name=d.get('ebsTableName', '') or '',
        ebs_table_id=d.get('ebsTableId', '') or '',
        item_id=d.get('itemId', '') or '',
        item_name=d.get('itemName', '') or '',
        digit_count=d.get('digitCount', '') or '',
        item_description=d.get('itemDescription', '') or '',
        data_type=d.get('dataType', '') or '',
        digit_decimal=d.get('digitDecimal', '') or '',
        dev_type=d.get('devType', '') or '',
        is_key=d.get('isKey', '') or '',
        required=d.get('required', '') or '',
        remarks=d.get('remarks', '') or '',
    )


def records_from_json(records_json: List[Dict[str, Any]]) -> List[InterfaceRecord]:
    """records 数组 → InterfaceRecord 列表。"""
    return [record_from_dict(d) for d in records_json]


def if_info_from_records(records: List[InterfaceRecord]) -> Dict[str, IFInfo]:
    """同一 IF 名のレコード集合から IFInfo マップを構築する。
    matrix_writer / template_filler の入力に使う。
    """
    result: Dict[str, IFInfo] = {}
    for r in records:
        info = result.get(r.if_name)
        if info is None:
            info = IFInfo(
                if_name=r.if_name,
                doc_number=r.document_number,
                field_pairs=set(),
                item_count=0,
                representative_item=r.item_name or '',
            )
            result[r.if_name] = info
        if r.ebs_table_id and r.item_id:
            info.field_pairs.add((r.ebs_table_id.strip(), r.item_id.strip()))
    for info in result.values():
        info.item_count = len(info.field_pairs)
    return result
