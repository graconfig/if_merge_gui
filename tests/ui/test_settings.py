from ifmerge_gui.config.settings import Settings


def test_settings_has_llm_defaults():
    s = Settings()
    # 默认选中模型在候选列表里
    assert s.llm_model in s.llm_models
    assert len(s.llm_models) >= 2


def test_settings_load_llm_model_from_env(monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "claude-opus-4")
    s = Settings.load()
    assert s.llm_model == "claude-opus-4"
