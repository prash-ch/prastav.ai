"""Config loading: locked-stack defaults, overrides, and validation."""

import json

import pytest

from dictate import config as config_module
from dictate.config import Config, load_config


def test_defaults_are_valid():
    cfg = load_config()
    assert cfg.whisper_model in config_module.WHISPER_MODELS
    assert cfg.injection in ("clipboard", "unicode")
    assert cfg.sample_rate == 16000


def test_whisper_repo_maps_model_name():
    assert Config(whisper_model="base").whisper_repo == \
        "mlx-community/whisper-base-mlx"


def test_file_overrides_and_unknown_keys_ignored(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({
        "whisper_model": "small",
        "min_words_for_cleanup": 3,
        "not_a_real_key": "ignored",
    }))
    monkeypatch.setattr(config_module, "CONFIG_PATH", str(path))
    cfg = load_config()
    assert cfg.whisper_model == "small"
    assert cfg.min_words_for_cleanup == 3
    assert not hasattr(cfg, "not_a_real_key")


def test_bad_whisper_model_exits(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"whisper_model": "gigantic"}))
    monkeypatch.setattr(config_module, "CONFIG_PATH", str(path))
    with pytest.raises(SystemExit):
        load_config()


def test_bad_injection_exits(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"injection": "telepathy"}))
    monkeypatch.setattr(config_module, "CONFIG_PATH", str(path))
    with pytest.raises(SystemExit):
        load_config()
