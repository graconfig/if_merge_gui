"""结果预览面板（3 个 Tab）。"""

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QBrush, QColor
from PyQt6.QtWidgets import (
    QComboBox, QLabel, QTableWidget, QTableWidgetItem, QTabWidget,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)


class ResultPreviewPanel(QTabWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        # Tab3 用：扁平化后的 (显示名, scenario_obj) 列表
        self._matrix_entries: list[tuple[str, dict]] = []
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

        # Tab 3: 相似度矩阵（热力图）
        self.addTab(self._build_matrix_tab(), "相似度矩阵")

    def _build_matrix_tab(self) -> QWidget:
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(6, 6, 6, 6)

        self.matrix_selector = QComboBox()
        self.matrix_selector.currentIndexChanged.connect(self._on_matrix_selected)
        layout.addWidget(self.matrix_selector)

        self.matrix_hint = QLabel("合并完成后在此查看各业务场景的相似度热力图")
        self.matrix_hint.setStyleSheet("color: #888;")
        layout.addWidget(self.matrix_hint)

        self.matrix_table = QTableWidget()
        self.matrix_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.matrix_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        layout.addWidget(self.matrix_table)

        return container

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
        # ── 合并方案 Tab ──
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

        # ── 相似度矩阵 Tab（热力图）──
        self._load_matrices(result.get("similarityMatrices", []) or [])

        self.setCurrentIndex(1)

    # ────────────── 相似度热力图 ──────────────

    def _load_matrices(self, matrices: list):
        """把 similarityMatrices JSON 扁平化为下拉项，渲染第一个。"""
        self._matrix_entries = []
        for mod in matrices:
            module = mod.get("module", "") or "?"
            for s in mod.get("scenarios", []) or []:
                scenario = s.get("scenario", "") or "_"
                self._matrix_entries.append((f"{module} / {scenario}", s))

        self.matrix_selector.blockSignals(True)
        self.matrix_selector.clear()
        self.matrix_selector.addItems([label for label, _ in self._matrix_entries])
        self.matrix_selector.blockSignals(False)

        if self._matrix_entries:
            self.matrix_hint.setText(
                f"共 {len(self._matrix_entries)} 个场景。颜色越深表示相似度越高（基于「類似度最高値」）。")
            self.matrix_selector.setCurrentIndex(0)
            self._render_matrix(self._matrix_entries[0][1])
        else:
            self.matrix_hint.setText("本次合并没有可展示的相似度矩阵。")
            self.matrix_table.clear()
            self.matrix_table.setRowCount(0)
            self.matrix_table.setColumnCount(0)

    def _on_matrix_selected(self, index: int):
        if 0 <= index < len(self._matrix_entries):
            self._render_matrix(self._matrix_entries[index][1])

    def _render_matrix(self, scenario_obj: dict):
        axis = scenario_obj.get("axis", {}) or {}
        if_names: list = axis.get("ifNames", []) or []
        doc_numbers: list = axis.get("documentNumbers", []) or []
        max_sim: list = scenario_obj.get("maxSimilarity", []) or []

        n = len(if_names)
        labels = [doc_numbers[i] if i < len(doc_numbers) and doc_numbers[i]
                  else if_names[i] for i in range(n)]

        self.matrix_table.clear()
        self.matrix_table.setRowCount(n)
        self.matrix_table.setColumnCount(n)
        self.matrix_table.setHorizontalHeaderLabels(labels)
        self.matrix_table.setVerticalHeaderLabels(labels)

        for i in range(n):
            for j in range(n):
                item = QTableWidgetItem()
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                # 行/列表头悬停显示完整 IF 名
                if i == j:
                    item.setText("-")
                    item.setBackground(QBrush(QColor(235, 235, 235)))
                else:
                    v = (max_sim[i][j]
                         if i < len(max_sim) and j < len(max_sim[i]) else None)
                    if isinstance(v, (int, float)):
                        item.setText(f"{v * 100:.1f}%")
                        item.setBackground(QBrush(self._heat_color(v)))
                    else:
                        item.setText("")
                tip = f"{if_names[i]} → {if_names[j]}" if i < n and j < n else ""
                item.setToolTip(tip)
                self.matrix_table.setItem(i, j, item)

        self.matrix_table.resizeColumnsToContents()

    @staticmethod
    def _heat_color(t: float) -> QColor:
        """相似度 [0,1] → 由白到红的热力色。"""
        t = max(0.0, min(1.0, float(t)))
        # 白 (255,255,255) → 红 (220,40,40)
        r = int(255 - (255 - 220) * t)
        g = int(255 - (255 - 40) * t)
        b = int(255 - (255 - 40) * t)
        return QColor(r, g, b)
