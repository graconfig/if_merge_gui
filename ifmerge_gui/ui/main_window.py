"""主窗口。"""

import logging
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QDialog, QHBoxLayout, QInputDialog, QLabel, QMainWindow,
    QMessageBox, QStatusBar, QVBoxLayout, QWidget,
)

from ifmerge_gui.api.auth import OAuth2Auth
from ifmerge_gui.api.client import CapApiClient
from ifmerge_gui.config.settings import Settings
from ifmerge_gui.core.models import InterfaceRecord
from ifmerge_gui.ui.panels.file_selection_panel import FileSelectionPanel
from ifmerge_gui.ui.panels.progress_panel import ProgressPanel
from ifmerge_gui.ui.panels.result_preview_panel import ResultPreviewPanel
from ifmerge_gui.ui.panels.settings_dialog import SettingsDialog
from ifmerge_gui.ui.workers.analysis_worker import AnalysisWorker
from ifmerge_gui.ui.workers.merge_worker import MergeWorker

logger = logging.getLogger('ifmerge_gui.ui.main_window')


class MainWindow(QMainWindow):

    def __init__(self, settings: Settings):
        super().__init__()
        self.settings = settings
        self.client = self._build_client()
        self._analysis_worker: AnalysisWorker | None = None
        self._merge_worker: MergeWorker | None = None
        self._records: list[InterfaceRecord] = []

        self.setWindowTitle("IFmerge — EBS 接口设计书 解析・合并工具")
        self.resize(1280, 800)
        self._init_menu()
        self._init_ui()
        self._init_signals()
        self._check_health_async()

    def _build_client(self) -> CapApiClient:
        auth = OAuth2Auth(
            token_url=self.settings.xsuaa_token_url,
            client_id=self.settings.client_id,
            client_secret=self.settings.client_secret,
        )
        return CapApiClient(
            base_url=self.settings.cap_base_url,
            auth=auth,
            timeout=self.settings.http_timeout,
            poll_interval=self.settings.poll_interval,
        )

    def _init_menu(self):
        menubar = self.menuBar()
        m = menubar.addMenu("文件")
        act_settings = QAction("设置", self)
        act_settings.triggered.connect(self._open_settings)
        m.addAction(act_settings)
        act_exit = QAction("退出", self)
        act_exit.triggered.connect(self.close)
        m.addAction(act_exit)

        m2 = menubar.addMenu("帮助")
        act_about = QAction("关于", self)
        act_about.triggered.connect(lambda: QMessageBox.about(
            self, "关于", "IFmerge GUI v1.0\nEBS 接口设计书解析・合并工具"))
        m2.addAction(act_about)

    def _init_ui(self):
        central = QWidget(self)
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)

        # 上半：文件选择 + 进度
        top = QHBoxLayout()
        self.file_panel = FileSelectionPanel()
        self.progress_panel = ProgressPanel()
        top.addWidget(self.file_panel, 1)
        top.addWidget(self.progress_panel, 2)
        outer.addLayout(top, 1)

        # 下半：结果预览
        self.result_panel = ResultPreviewPanel()
        outer.addWidget(self.result_panel, 2)

        # 状态栏
        self.setStatusBar(QStatusBar())
        self._update_status("就绪 | CAP: ?")

    def _init_signals(self):
        self.file_panel.analyze_requested.connect(self._start_analyze)
        self.file_panel.merge_requested.connect(self._start_merge)
        self.progress_panel.cancel_requested.connect(self._cancel_current)

    # ────────────────────────── 状态 ──────────────────────────

    def _update_status(self, text: str):
        self.statusBar().showMessage(text)

    def _check_health_async(self):
        # 简单同步检查（5 秒超时），主线程不阻塞太久
        ok = self.client.health_check()
        if ok:
            self._update_status(f"就绪 | CAP: ✓ {self.settings.cap_base_url}")
        else:
            self._update_status(f"⚠ CAP 无法连接: {self.settings.cap_base_url}")

    # ────────────────────────── Analyze ──────────────────────────

    def _start_analyze(self):
        files = self.file_panel.files()
        if not files:
            return
        self._analysis_worker = AnalysisWorker(
            files=files, client=self.client, settings=self.settings)
        self._wire_worker(self._analysis_worker, on_completed=self._on_analyze_done)
        self.file_panel.set_buttons_enabled(False)
        self.progress_panel.reset()
        self._analysis_worker.start()

    def _on_analyze_done(self, records: list):
        self._records = records
        self.result_panel.show_records(records)
        self.file_panel.set_buttons_enabled(True)
        self.file_panel.set_merge_enabled(bool(records))
        self._update_status(f"解析完成 | {len(records)} 条 records")

    # ────────────────────────── Merge ──────────────────────────

    def _start_merge(self):
        if not self._records:
            QMessageBox.warning(self, "提示", "请先完成解析")
            return

        # 简易设置弹窗（阈值）
        threshold, ok = QInputDialog.getDouble(
            self, "合并设置", "相似度阈值 (0.5–1.0):",
            self.settings.default_threshold, 0.5, 1.0, 2)
        if not ok:
            return
        mode, ok = QInputDialog.getItem(
            self, "合并设置", "计算模式:",
            ["max", "avg"], 0, False)
        if not ok:
            return

        self._merge_worker = MergeWorker(
            records=self._records,
            threshold=threshold,
            mode=mode,
            client=self.client,
            settings=self.settings,
        )
        self._wire_worker(self._merge_worker, on_completed=self._on_merge_done)
        self.file_panel.set_buttons_enabled(False)
        self.progress_panel.reset()
        self._merge_worker.start()

    def _on_merge_done(self, result: dict):
        self.result_panel.show_merge_result(result)
        self.file_panel.set_buttons_enabled(True)
        self.file_panel.set_merge_enabled(True)
        summary = result.get("summary", {})
        self._update_status(
            f"合并完成 | {summary.get('totalGroups', 0)} groups, "
            f"{summary.get('mergeableGroups', 0)} 可合并")

    # ────────────────────────── 通用 ──────────────────────────

    def _wire_worker(self, worker, on_completed):
        worker.started_processing.connect(self.progress_panel.on_started)
        worker.progress.connect(self.progress_panel.on_progress)
        worker.log.connect(self._on_log)
        worker.completed.connect(on_completed)
        worker.completed.connect(self.progress_panel.on_finished)
        worker.failed.connect(self._on_failed)

    def _on_log(self, msg: str):
        self._update_status(msg)
        logger.info(msg)

    def _on_failed(self, e: Exception):
        self.progress_panel.on_failed()
        self.file_panel.set_buttons_enabled(True)
        QMessageBox.critical(
            self, "错误", f"任务失败:\n\n{type(e).__name__}: {e}")

    def _cancel_current(self):
        if self._analysis_worker and self._analysis_worker.isRunning():
            self._analysis_worker.cancel()
        if self._merge_worker and self._merge_worker.isRunning():
            self._merge_worker.cancel()

    def _open_settings(self):
        dlg = SettingsDialog(self.settings, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.settings = dlg.apply_to(self.settings)
            self.client = self._build_client()
            self._check_health_async()
