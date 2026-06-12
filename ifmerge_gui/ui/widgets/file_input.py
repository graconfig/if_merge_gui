"""文件输入块:一个按钮,可选「整个文件夹」或「单个/多个文件」。

- 选文件夹 → 递归扫描该文件夹下所有 Excel
- 选文件   → 只用选中的 Excel 文件
两种结果都归一成 Excel 文件列表 list[Path],通过 on_change 回调上报。
"""

import tkinter as tk
from pathlib import Path
from tkinter import filedialog
from typing import Callable, List

import customtkinter as ctk

from ifmerge_gui.ui.utils.fs import EXCEL_SUFFIXES, find_excel_files


class FileInput(ctk.CTkFrame):

    def __init__(self, master, on_change: Callable[[List[Path]], None]):
        super().__init__(master)
        self._on_change = on_change
        self._files: List[Path] = []

        ctk.CTkLabel(self, text="文件输入", anchor="w",
                     font=ctk.CTkFont(weight="bold")).pack(fill="x", padx=8, pady=(6, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=6)
        self.btn = ctk.CTkButton(row, text="📁 选择 ▾", width=120, command=self._popup_menu)
        self.btn.pack(side="left")
        self.lbl_path = ctk.CTkLabel(row, text="未选择", anchor="w")
        self.lbl_path.pack(side="left", fill="x", expand=True, padx=8)
        self.lbl_count = ctk.CTkLabel(self, text="", anchor="w", text_color="gray")
        self.lbl_count.pack(fill="x", padx=8, pady=(0, 6))

        # 一个按钮 → 弹出菜单(文件夹 / 文件)
        self._menu = tk.Menu(self, tearoff=0)
        self._menu.add_command(label="📁 选择整个文件夹", command=self._choose_folder)
        self._menu.add_command(label="📄 选择文件", command=self._choose_files)

    def _popup_menu(self):
        x = self.btn.winfo_rootx()
        y = self.btn.winfo_rooty() + self.btn.winfo_height()
        try:
            self._menu.tk_popup(x, y)
        finally:
            self._menu.grab_release()

    def _choose_folder(self):
        path = filedialog.askdirectory(title="选择 EBS 接口设计书文件夹")
        if not path:
            return
        folder = Path(path)
        self._files = find_excel_files(folder)
        self.lbl_path.configure(text=f"📁 {folder}")
        self.lbl_count.configure(text=f"递归找到 {len(self._files)} 个 Excel")
        self._on_change(self._files)

    def _choose_files(self):
        paths = filedialog.askopenfilenames(
            title="选择 EBS 接口设计书(可多选)",
            filetypes=[("Excel 文件", "*.xlsx *.xls *.xlsm"), ("所有文件", "*.*")],
        )
        if not paths:
            return
        self._files = [Path(p) for p in paths
                       if Path(p).suffix.lower() in EXCEL_SUFFIXES]
        if len(self._files) == 1:
            self.lbl_path.configure(text=f"📄 {self._files[0].name}")
        else:
            self.lbl_path.configure(text=f"📄 已选 {len(self._files)} 个文件")
        self.lbl_count.configure(text=f"共 {len(self._files)} 个 Excel")
        self._on_change(self._files)

    def files(self) -> List[Path]:
        return list(self._files)

    def set_enabled(self, enabled: bool):
        self.btn.configure(state="normal" if enabled else "disabled")
