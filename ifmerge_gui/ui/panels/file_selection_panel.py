"""文件选择面板。"""

from pathlib import Path
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QFileDialog, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout, QWidget,
)


class FileSelectionPanel(QWidget):

    files_changed = pyqtSignal(list)        # 选中的文件路径列表变化时
    analyze_requested = pyqtSignal()         # 用户点 [开始解析]
    merge_requested = pyqtSignal()           # 用户点 [开始合并]

    def __init__(self, parent=None):
        super().__init__(parent)
        self._files: list[Path] = []
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        btn_row = QHBoxLayout()
        self.btn_choose = QPushButton("📁 选择文件")
        self.btn_clear = QPushButton("🗑 清空")
        btn_row.addWidget(self.btn_choose)
        btn_row.addWidget(self.btn_clear)
        layout.addLayout(btn_row)

        self.list_widget = QListWidget()
        layout.addWidget(self.list_widget, 1)

        act_row = QHBoxLayout()
        self.btn_analyze = QPushButton("▶ 开始解析")
        self.btn_merge = QPushButton("▶ 开始合并")
        self.btn_analyze.setEnabled(False)
        self.btn_merge.setEnabled(False)
        act_row.addWidget(self.btn_analyze)
        act_row.addWidget(self.btn_merge)
        layout.addLayout(act_row)

        # signals
        self.btn_choose.clicked.connect(self._choose_files)
        self.btn_clear.clicked.connect(self._clear)
        self.btn_analyze.clicked.connect(self.analyze_requested.emit)
        self.btn_merge.clicked.connect(self.merge_requested.emit)

    def _choose_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "选择 EBS 接口设计书",
            "",
            "Excel 文件 (*.xlsx *.xls *.xlsm)",
        )
        if not files:
            return
        for f in files:
            p = Path(f)
            if p not in self._files:
                self._files.append(p)
                self.list_widget.addItem(QListWidgetItem(p.name))
        self.btn_analyze.setEnabled(bool(self._files))
        self.files_changed.emit(self._files)

    def _clear(self):
        self._files.clear()
        self.list_widget.clear()
        self.btn_analyze.setEnabled(False)
        self.btn_merge.setEnabled(False)
        self.files_changed.emit(self._files)

    def files(self) -> list[Path]:
        return list(self._files)

    def set_merge_enabled(self, enabled: bool):
        self.btn_merge.setEnabled(enabled)

    def set_buttons_enabled(self, enabled: bool):
        """运行中禁用按钮。"""
        self.btn_choose.setEnabled(enabled)
        self.btn_clear.setEnabled(enabled)
        self.btn_analyze.setEnabled(enabled and bool(self._files))
        if not enabled:
            self.btn_merge.setEnabled(False)
