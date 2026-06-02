"""设置对话框。"""

from PyQt6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox,
    QFormLayout, QLineEdit, QPushButton, QSpinBox,
    QTabWidget, QVBoxLayout, QWidget, QMessageBox,
)

from ifmerge_gui.config.settings import Settings


class SettingsDialog(QDialog):

    def __init__(self, settings: Settings, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.setWindowTitle("设置")
        self.resize(560, 420)
        self._init_ui()

    def _init_ui(self):
        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        layout.addWidget(tabs, 1)

        # ── 连接 ──
        w1 = QWidget()
        f1 = QFormLayout(w1)
        self.ed_url = QLineEdit(self.settings.cap_base_url)
        self.ed_token_url = QLineEdit(self.settings.xsuaa_token_url)
        self.ed_client_id = QLineEdit(self.settings.client_id)
        self.ed_client_secret = QLineEdit(self.settings.client_secret)
        self.ed_client_secret.setEchoMode(QLineEdit.EchoMode.Password)
        f1.addRow("CAP URL", self.ed_url)
        f1.addRow("XSUAA Token URL", self.ed_token_url)
        f1.addRow("Client ID", self.ed_client_id)
        f1.addRow("Client Secret", self.ed_client_secret)
        self.btn_test = QPushButton("测试连接")
        self.btn_test.clicked.connect(self._test_connection)
        f1.addRow("", self.btn_test)
        tabs.addTab(w1, "连接")

        # ── 路径 ──
        w2 = QWidget()
        f2 = QFormLayout(w2)
        self.ed_output = QLineEdit(self.settings.output_dir)
        self.ed_ref = QLineEdit(self.settings.reference_path)
        self.ed_tpl = QLineEdit(self.settings.template_path)
        self.ed_merged_tpl = QLineEdit(self.settings.merged_template_path)
        f2.addRow("输出目录", self.ed_output)
        f2.addRow("参考主数据", self.ed_ref)
        f2.addRow("抽出模板", self.ed_tpl)
        f2.addRow("合并模板 xlsm", self.ed_merged_tpl)
        tabs.addTab(w2, "路径")

        # ── 算法默认 ──
        w3 = QWidget()
        f3 = QFormLayout(w3)
        self.sb_threshold = QDoubleSpinBox()
        self.sb_threshold.setRange(0.50, 1.0)
        self.sb_threshold.setSingleStep(0.05)
        self.sb_threshold.setValue(self.settings.default_threshold)
        self.cb_mode = QComboBox()
        self.cb_mode.addItems(["max", "avg"])
        self.cb_mode.setCurrentText(self.settings.default_mode)
        self.sb_phase1 = QSpinBox()
        self.sb_phase1.setRange(5, 200)
        self.sb_phase1.setValue(self.settings.phase1_head_rows)
        self.sb_chunk = QSpinBox()
        self.sb_chunk.setRange(10, 500)
        self.sb_chunk.setValue(self.settings.max_chunk_rows)
        f3.addRow("相似度阈值", self.sb_threshold)
        f3.addRow("相似度模式", self.cb_mode)
        f3.addRow("Phase1 头部行数", self.sb_phase1)
        f3.addRow("Chunk 最大行数", self.sb_chunk)
        tabs.addTab(w3, "算法")

        # ── 运行 ──
        w4 = QWidget()
        f4 = QFormLayout(w4)
        self.sb_timeout = QSpinBox()
        self.sb_timeout.setRange(5, 300)
        self.sb_timeout.setValue(self.settings.http_timeout)
        self.sb_poll = QDoubleSpinBox()
        self.sb_poll.setRange(0.5, 10.0)
        self.sb_poll.setSingleStep(0.5)
        self.sb_poll.setValue(self.settings.poll_interval)
        self.cb_log_level = QComboBox()
        self.cb_log_level.addItems(["DEBUG", "INFO", "WARNING", "ERROR"])
        self.cb_log_level.setCurrentText(self.settings.log_level)
        f4.addRow("HTTP 超时（秒）", self.sb_timeout)
        f4.addRow("轮询间隔（秒）", self.sb_poll)
        f4.addRow("日志级别", self.cb_log_level)
        tabs.addTab(w4, "运行")

        # 按钮
        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

    def _test_connection(self):
        from ifmerge_gui.api.client import CapApiClient
        client = CapApiClient(self.ed_url.text(), timeout=5)
        ok = client.health_check()
        if ok:
            QMessageBox.information(self, "测试连接", "✓ 连接成功")
        else:
            QMessageBox.warning(self, "测试连接",
                                "✗ 无法连接到 CAP。请检查 URL / 网络。")

    def apply_to(self, s: Settings) -> Settings:
        """把对话框输入回写到 Settings（用户点 OK 后调用）。"""
        s.cap_base_url = self.ed_url.text()
        s.xsuaa_token_url = self.ed_token_url.text()
        s.client_id = self.ed_client_id.text()
        s.client_secret = self.ed_client_secret.text()
        s.output_dir = self.ed_output.text()
        s.reference_path = self.ed_ref.text()
        s.template_path = self.ed_tpl.text()
        s.merged_template_path = self.ed_merged_tpl.text()
        s.default_threshold = self.sb_threshold.value()
        s.default_mode = self.cb_mode.currentText()
        s.phase1_head_rows = self.sb_phase1.value()
        s.max_chunk_rows = self.sb_chunk.value()
        s.http_timeout = self.sb_timeout.value()
        s.poll_interval = self.sb_poll.value()
        s.log_level = self.cb_log_level.currentText()
        return s
