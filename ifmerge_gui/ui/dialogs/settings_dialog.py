"""设置对话框(CTkToplevel):精简项 + 折叠高级设置。"""

from tkinter import messagebox

import customtkinter as ctk

from ifmerge_gui.config.settings import Settings


class SettingsDialog(ctk.CTkToplevel):

    def __init__(self, master, settings: Settings, on_saved):
        super().__init__(master)
        self.settings = settings
        self._on_saved = on_saved
        self.title("设置")
        self.geometry("560x520")
        self.grab_set()  # 模态
        self._advanced_visible = False
        self._build()

    def _row(self, parent, label, value, show=None):
        ctk.CTkLabel(parent, text=label, anchor="w",
                     text_color=("gray10", "gray90")).pack(fill="x", padx=12, pady=(8, 0))
        entry = ctk.CTkEntry(parent, show=show)
        entry.insert(0, value or "")
        entry.pack(fill="x", padx=12)
        return entry

    def _build(self):
        scroll = ctk.CTkScrollableFrame(self)
        scroll.pack(fill="both", expand=True, padx=8, pady=8)

        # ── 精简主区 ──
        self.ed_url = self._row(scroll, "后端地址 (CAP URL)", self.settings.cap_base_url)
        ctk.CTkButton(scroll, text="测试连接", command=self._test).pack(
            anchor="w", padx=12, pady=6)

        ctk.CTkLabel(scroll, text="大模型", anchor="w",
                     text_color=("gray10", "gray90")).pack(fill="x", padx=12, pady=(8, 0))
        self.opt_model = ctk.CTkOptionMenu(scroll, values=list(self.settings.llm_models))
        self.opt_model.set(self.settings.llm_model)
        self.opt_model.pack(fill="x", padx=12)

        # 合并参数(常用,放主区)
        self.ed_threshold = self._row(scroll, "相似度阈值 (0.5–1.0)",
                                      str(self.settings.default_threshold))
        ctk.CTkLabel(scroll, text="相似度模式", anchor="w",
                     text_color=("gray10", "gray90")).pack(fill="x", padx=12, pady=(8, 0))
        self.ed_mode = ctk.CTkOptionMenu(scroll, values=["max", "avg"])
        self.ed_mode.set(self.settings.default_mode)
        self.ed_mode.pack(fill="x", padx=12)

        # ── 折叠高级 ──
        self.btn_adv = ctk.CTkButton(scroll, text="▸ 高级设置",
                                     fg_color="transparent", anchor="w",
                                     text_color=("gray10", "gray90"),
                                     hover_color=("gray80", "gray30"),
                                     command=self._toggle_advanced)
        self.btn_adv.pack(fill="x", padx=12, pady=(12, 0))
        self.adv = ctk.CTkFrame(scroll)
        self.ed_output = self._row(self.adv, "输出目录", self.settings.output_dir)
        self.ed_ref = self._row(self.adv, "参考主数据", self.settings.reference_path)
        self.ed_tpl = self._row(self.adv, "抽出模板", self.settings.template_path)
        self.ed_merged = self._row(self.adv, "合并模板 xlsm", self.settings.merged_template_path)
        self.ed_token = self._row(self.adv, "XSUAA Token URL", self.settings.xsuaa_token_url)
        self.ed_cid = self._row(self.adv, "Client ID", self.settings.client_id)
        self.ed_secret = self._row(self.adv, "Client Secret", self.settings.client_secret, show="*")
        self.ed_phase1 = self._row(self.adv, "Phase1 头部行数", str(self.settings.phase1_head_rows))
        self.ed_chunk = self._row(self.adv, "Chunk 最大行数", str(self.settings.max_chunk_rows))
        self.ed_timeout = self._row(self.adv, "HTTP 超时(秒)", str(self.settings.http_timeout))
        self.ed_poll = self._row(self.adv, "轮询间隔(秒)", str(self.settings.poll_interval))
        self.ed_log = self._row(self.adv, "日志级别", self.settings.log_level)

        # ── 按钮 ──
        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=12, pady=8)
        ctk.CTkButton(btns, text="保存", command=self._save).pack(side="right", padx=4)
        ctk.CTkButton(btns, text="取消", command=self.destroy,
                      fg_color="gray").pack(side="right", padx=4)

    def _toggle_advanced(self):
        self._advanced_visible = not self._advanced_visible
        if self._advanced_visible:
            self.adv.pack(fill="x", padx=12, pady=6)
            self.btn_adv.configure(text="▾ 高级设置")
        else:
            self.adv.pack_forget()
            self.btn_adv.configure(text="▸ 高级设置")

    def _test(self):
        from ifmerge_gui.api.client import CapApiClient
        client = CapApiClient(self.ed_url.get(), timeout=5)
        if client.health_check():
            messagebox.showinfo("测试连接", "✓ 连接成功")
        else:
            messagebox.showwarning("测试连接", "✗ 无法连接到 CAP。请检查 URL / 网络。")

    def _save(self):
        s = self.settings
        s.cap_base_url = self.ed_url.get()
        s.llm_model = self.opt_model.get()
        s.output_dir = self.ed_output.get()
        s.reference_path = self.ed_ref.get()
        s.template_path = self.ed_tpl.get()
        s.merged_template_path = self.ed_merged.get()
        s.xsuaa_token_url = self.ed_token.get()
        s.client_id = self.ed_cid.get()
        s.client_secret = self.ed_secret.get()
        s.default_threshold = float(self.ed_threshold.get())
        s.default_mode = self.ed_mode.get()
        s.phase1_head_rows = int(self.ed_phase1.get())
        s.max_chunk_rows = int(self.ed_chunk.get())
        s.http_timeout = int(self.ed_timeout.get())
        s.poll_interval = float(self.ed_poll.get())
        s.log_level = self.ed_log.get()
        self._on_saved(s)
        self.destroy()
