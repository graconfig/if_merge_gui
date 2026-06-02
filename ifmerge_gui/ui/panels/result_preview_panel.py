"""结果预览面板（3 个 Tab）。"""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QTableWidget, QTableWidgetItem, QTabWidget, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget, QPlainTextEdit,
)


class ResultPreviewPanel(QTabWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_tabs()

    def _init_tabs(self):
        # Tab 1: 字段汇总
        self.table_records = QTableWidget()
        self._setup_records_table()
        self.addTab(self.table_records, "字段汇总")

        # Tab 2: 合并方案
        self.tree_groups = QTreeWidget()
        self.tree_groups.setHeaderLabels(["分组", "成员/字段", "数量"])
        self.addTab(self.tree_groups, "合并方案")

        # Tab 3: 相似度矩阵（暂用文本预览，后续替换为热力图）
        self.matrix_view = QPlainTextEdit()
        self.matrix_view.setReadOnly(True)
        self.addTab(self.matrix_view, "相似度矩阵")

    def _setup_records_table(self):
        columns = ["No", "文档管理号", "IF名", "表名", "表ID", "字段ID", "字段名", "桁数"]
        self.table_records.setColumnCount(len(columns))
        self.table_records.setHorizontalHeaderLabels(columns)
        self.table_records.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table_records.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows)

    # ────────────── 显示 ──────────────

    def show_records(self, records: list):
        """records: list[InterfaceRecord]"""
        self.table_records.setRowCount(0)
        for idx, r in enumerate(records, 1):
            row = self.table_records.rowCount()
            self.table_records.insertRow(row)
            cells = [
                str(idx),
                r.document_number,
                r.if_name,
                r.ebs_table_name,
                r.ebs_table_id,
                r.item_id,
                r.item_name,
                r.digit_count,
            ]
            for c, val in enumerate(cells):
                self.table_records.setItem(row, c, QTableWidgetItem(val))
        self.table_records.resizeColumnsToContents()
        self.setCurrentIndex(0)

    def show_merge_result(self, result: dict):
        """result: MergeResult JSON dict"""
        # 合并方案 Tab
        self.tree_groups.clear()
        modules: dict[str, list] = {}
        for g in result.get("groups", []):
            modules.setdefault(g.get("module", "?"), []).append(g)

        for module, groups in modules.items():
            mod_item = QTreeWidgetItem([f"📂 {module}", "", str(len(groups))])
            for g in groups:
                marker = "○" if g.get("mergeRequired") else "×"
                g_item = QTreeWidgetItem([
                    f"{marker} {g.get('groupingId', '')} {g.get('mergedIfName', '')}",
                    g.get("scenario", ""),
                    str(g.get("mergedFieldCount", 0)),
                ])
                for m in g.get("members", []):
                    QTreeWidgetItem(g_item, [
                        "  └ " + m.get("ifName", ""),
                        m.get("groupingReason", ""),
                        str(m.get("itemCount", 0)),
                    ])
                mod_item.addChild(g_item)
            self.tree_groups.addTopLevelItem(mod_item)
            mod_item.setExpanded(True)
        self.tree_groups.resizeColumnToContents(0)

        # 相似度矩阵 Tab（暂用 JSON 预览）
        import json
        text = json.dumps(result.get("similarityMatrices", []),
                          ensure_ascii=False, indent=2)
        self.matrix_view.setPlainText(text)

        self.setCurrentIndex(1)
