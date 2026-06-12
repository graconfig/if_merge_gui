"""设置对话框(CTkToplevel):精简项 + 折叠高级设置。"""

from tkinter import messagebox

import customtkinter as ctk

from ifmerge_gui.config.settings import Settings
from ifmerge_gui.i18n import AVAILABLE, t, translator


class SettingsDialog(ctk.CTkToplevel):

    def __init__(self, master, settings: Settings, on_saved):
        super().__init__(master)
        self.settings = settings
        self._on_saved = on_saved
        self.title(t("settings.title"))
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

        # ── 语言(改动即实时切换整个 UI)──
        ctk.CTkLabel(scroll, text=t("settings.language"), anchor="w",
                     text_color=("gray10", "gray90")).pack(fill="x", padx=12, pady=(8, 0))
        self._lang_codes = list(AVAILABLE.keys())       # ["zh","ja","en"]
        self._lang_names = list(AVAILABLE.values())     # ["中文","日本語","English"]
        self.opt_lang = ctk.CTkOptionMenu(
            scroll, values=self._lang_names, command=self._on_language_change)
        self.opt_lang.set(AVAILABLE[translator.current()])
        self.opt_lang.pack(fill="x", padx=12)

        # ── 精简主区 ──
        self.ed_url = self._row(scroll, t("settings.backend_url"), self.settings.cap_base_url)
        ctk.CTkButton(scroll, text=t("settings.test_conn"), command=self._test).pack(
            anchor="w", padx=12, pady=6)

        ctk.CTkLabel(scroll, text=t("settings.model"), anchor="w",
                     text_color=("gray10", "gray90")).pack(fill="x", padx=12, pady=(8, 0))
        self.opt_model = ctk.CTkOptionMenu(scroll, values=list(self.settings.llm_models))
        self.opt_model.set(self.settings.llm_model)
        self.opt_model.pack(fill="x", padx=12)

        # ── 折叠高级 ──
        self.btn_adv = ctk.CTkButton(scroll, text=t("settings.advanced_show"),
                                     fg_color="transparent", anchor="w",
                                     text_color=("gray10", "gray90"),
                                     hover_color=("gray80", "gray30"),
                                     command=self._toggle_advanced)
        self.btn_adv.pack(fill="x", padx=12, pady=(12, 0))
        self.adv = ctk.CTkFrame(scroll)
        self.ed_output = self._row(self.adv, t("settings.output_dir"), self.settings.output_dir)
        self.ed_ref = self._row(self.adv, t("settings.reference"), self.settings.reference_path)
        self.ed_tpl = self._row(self.adv, t("settings.template"), self.settings.template_path)
        self.ed_merged = self._row(self.adv, t("settings.merged_template"), self.settings.merged_template_path)
        self.ed_token = self._row(self.adv, t("settings.token_url"), self.settings.xsuaa_token_url)
        self.ed_cid = self._row(self.adv, t("settings.client_id"), self.settings.client_id)
        self.ed_secret = self._row(self.adv, t("settings.client_secret"), self.settings.client_secret, show="*")
        self.ed_threshold = self._row(self.adv, t("settings.threshold"),
                                      str(self.settings.default_threshold))
        ctk.CTkLabel(self.adv, text=t("settings.mode"), anchor="w",
                     text_color=("gray10", "gray90")).pack(fill="x", padx=12, pady=(8, 0))
        self.ed_mode = ctk.CTkOptionMenu(self.adv, values=["max", "avg"])
        self.ed_mode.set(self.settings.default_mode)
        self.ed_mode.pack(fill="x", padx=12)
        self.ed_phase1 = self._row(self.adv, t("settings.phase1"), str(self.settings.phase1_head_rows))
        self.ed_chunk = self._row(self.adv, t("settings.chunk"), str(self.settings.max_chunk_rows))
        self.ed_timeout = self._row(self.adv, t("settings.timeout"), str(self.settings.http_timeout))
        self.ed_poll = self._row(self.adv, t("settings.poll"), str(self.settings.poll_interval))
        self.ed_log = self._row(self.adv, t("settings.log_level"), self.settings.log_level)

        # ── 按钮 ──
        btns = ctk.CTkFrame(self, fg_color="transparent")
        btns.pack(fill="x", padx=12, pady=8)
        ctk.CTkButton(btns, text=t("settings.save"), command=self._save).pack(side="right", padx=4)
        ctk.CTkButton(btns, text=t("settings.cancel"), command=self.destroy,
                      fg_color="gray").pack(side="right", padx=4)

    def _on_language_change(self, display_name: str):
        # 显示名 → 语言码;切换语言后关闭设置框并实时重建主 UI
        code = self._lang_codes[self._lang_names.index(display_name)]
        self.destroy()
        self.master.set_language(code)

    def _toggle_advanced(self):
        self._advanced_visible = not self._advanced_visible
        if self._advanced_visible:
            self.adv.pack(fill="x", padx=12, pady=6)
            self.btn_adv.configure(text=t("settings.advanced_hide"))
        else:
            self.adv.pack_forget()
            self.btn_adv.configure(text=t("settings.advanced_show"))

    def _test(self):
        from ifmerge_gui.api.client import CapApiClient
        client = CapApiClient(self.ed_url.get(), timeout=5)
        if client.health_check():
            messagebox.showinfo(t("settings.test_conn"), t("settings.test_ok"))
        else:
            messagebox.showwarning(t("settings.test_conn"), t("settings.test_fail"))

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
