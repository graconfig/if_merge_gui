from ifmerge_gui.config.settings import Settings


def test_settings_defaults():
    s = Settings()
    assert s.cap_base_url
    assert s.default_mode in ("max", "avg")
