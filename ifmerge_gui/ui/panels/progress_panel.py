"""进度面板。"""

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QHBoxLayout, QLabel, QProgressBar, QPushButton,
    QVBoxLayout, QWidget,
)


class ProgressPanel(QWidget):

    cancel_requested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_ui()
        self.reset()

    def _init_ui(self):
        layout = QVBoxLayout(self)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        layout.addWidget(self.bar)

        self.lbl_phase = QLabel("待机")
        self.lbl_phase.setStyleSheet("font-weight: bold;")
        layout.addWidget(self.lbl_phase)

        self.lbl_job = QLabel("")
        self.lbl_job.setStyleSheet("color: #666;")
        layout.addWidget(self.lbl_job)

        bottom = QHBoxLayout()
        bottom.addStretch(1)
        self.btn_cancel = QPushButton("取消")
        self.btn_cancel.setEnabled(False)
        bottom.addWidget(self.btn_cancel)
        layout.addLayout(bottom)
        layout.addStretch(1)

        self.btn_cancel.clicked.connect(self.cancel_requested.emit)

    def reset(self):
        self.bar.setValue(0)
        self.lbl_phase.setText("待机")
        self.lbl_job.setText("")
        self.btn_cancel.setEnabled(False)

    def on_started(self):
        self.btn_cancel.setEnabled(True)

    def on_progress(self, percent: int, phase: str):
        self.bar.setValue(percent)
        if phase:
            self.lbl_phase.setText(phase)

    def on_finished(self):
        self.bar.setValue(100)
        self.lbl_phase.setText("✓ 完成")
        self.btn_cancel.setEnabled(False)

    def on_failed(self):
        self.lbl_phase.setText("✗ 失败")
        self.btn_cancel.setEnabled(False)

    def set_job_id(self, job_id: str):
        self.lbl_job.setText(f"Job: {job_id[:8]}...")
