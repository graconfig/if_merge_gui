"""文件输入块:选择文件夹 + 显示路径 + 递归 Excel 计数。"""

from pathlib import Path
from tkinter import filedialog
from typing import Callable, Optional

import customtkinter as ctk

from ifmerge_gui.ui.utils.fs import find_excel_files


class FileInput(ctk.CTkFrame):

    def __init__(self, master, on_change: Callable[[Optional[Path]], None]):
        super().__init__(master)
        self._on_change = on_change
        self._folder: Optional[Path] = None

        ctk.CTkLabel(self, text="文件输入", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", padx=8, pady=(6, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=6)
        self.btn = ctk.CTkButton(row, text="📁 选择文件夹", width=120,
                                 command=self._choose)
        self.btn.pack(side="left")
        self.lbl_path = ctk.CTkLabel(row, text="未选择", anchor="w")
        self.lbl_path.pack(side="left", fill="x", expand=True, padx=8)
        self.lbl_count = ctk.CTkLabel(self, text="", anchor="w", text_color="gray")
        self.lbl_count.pack(fill="x", padx=8, pady=(0, 6))

    def _choose(self):
        path = filedialog.askdirectory(title="选择 EBS 接口设计书文件夹")
        if not path:
            return
        self._folder = Path(path)
        n = len(find_excel_files(self._folder))
        self.lbl_path.configure(text=str(self._folder))
        self.lbl_count.configure(text=f"递归找到 {n} 个 Excel")
        self._on_change(self._folder)

    def folder(self) -> Optional[Path]:
        return self._folder

    def set_enabled(self, enabled: bool):
        self.btn.configure(state="normal" if enabled else "disabled")
