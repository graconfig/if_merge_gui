"""页面抽象基类:文件输入 + 文件输出 + 执行 + 进度日志,统一线程编排。"""

from pathlib import Path
from typing import Optional

import customtkinter as ctk

from ifmerge_gui.ui.widgets.file_input import FileInput
from ifmerge_gui.ui.widgets.file_output import FileOutput
from ifmerge_gui.ui.widgets.progress_log import ProgressLog


class BasePage(ctk.CTkFrame):
    """子类需重写 run_button_text() 和 create_task(folder)。"""

    def __init__(self, master, app):
        super().__init__(master)
        self.app = app
        self._task = None
        self._folder: Optional[Path] = None

        self.file_input = FileInput(self, on_change=self._on_folder_change)
        self.file_input.pack(fill="x", padx=10, pady=(10, 4))

        self.file_output = FileOutput(self, output_dir=self.output_dir())
        self.file_output.pack(fill="x", padx=10, pady=4)

        exec_frame = ctk.CTkFrame(self)
        exec_frame.pack(fill="x", padx=10, pady=4)
        self.btn_run = ctk.CTkButton(exec_frame, text=self.run_button_text(),
                                     command=self._start, state="disabled")
        self.btn_run.pack(side="left", padx=8, pady=8)
        self.btn_cancel = ctk.CTkButton(exec_frame, text="取消", width=80,
                                        command=self._cancel, state="disabled")
        self.btn_cancel.pack(side="left", pady=8)

        self.progress_log = ProgressLog(self)
        self.progress_log.pack(fill="both", expand=True, padx=10, pady=(4, 10))

    # ── 子类重写 ──
    def run_button_text(self) -> str:
        raise NotImplementedError

    def output_dir(self) -> Path:
        raise NotImplementedError

    def create_task(self, folder: Path):
        """返回一个未 start 的 Thread 任务;回调用 self._cb_* 系列。"""
        raise NotImplementedError

    # ── 内部 ──
    def _on_folder_change(self, folder: Optional[Path]):
        self._folder = folder
        self.btn_run.configure(state="normal" if folder else "disabled")

    def _start(self):
        if not self._folder:
            return
        self.progress_log.reset()
        self._set_running(True)
        self._task = self.create_task(self._folder)
        self._task.start()

    def _cancel(self):
        if self._task is not None:
            self._task.cancel()

    def _set_running(self, running: bool):
        self.btn_run.configure(state="disabled" if running else "normal")
        self.btn_cancel.configure(state="normal" if running else "disabled")
        self.file_input.set_enabled(not running)

    # ── 线程安全回调(经 after 调度回主线程)──
    def _cb_progress(self, percent: int, phase: str):
        self.after(0, lambda: self.progress_log.set_progress(percent, phase))

    def _cb_log(self, msg: str):
        self.after(0, lambda: self.progress_log.append_log(msg))

    def _cb_done(self, result):
        def finish():
            self.progress_log.set_finished()
            self._set_running(False)
        self.after(0, finish)

    def _cb_failed(self, exc: Exception):
        def fail():
            self.progress_log.set_failed()
            self.progress_log.append_log(f"✗ 失败: {type(exc).__name__}: {exc}")
            self._set_running(False)
        self.after(0, fail)
