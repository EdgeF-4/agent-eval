import json

import pytest

from agent_eval.config import (
    Config,
    ConfigError,
    Pricing,
    load_config,
    validate_config,
)


def _minimal(**overrides):
    base = {
        "version": 1,
        "suite": "suite.json",
        "adapter": {"type": "mock", "fixtures": "responses.json"},
    }
    base.update(overrides)
    return base


def test_valid_minimal_config():
    report = validate_config(_minimal())
    assert report.ok, report.errors


def test_missing_suite_is_error():
    report = validate_config({"adapter": {"type": "mock", "fixtures": "r.json"}})
    assert any("suite" in e for e in report.errors)


def test_unknown_adapter_type_errors():
    report = validate_config(_minimal(adapter={"type": "telepathy"}))
    assert any("adapter.type" in e for e in report.errors)


def test_http_adapter_requires_base_url_and_model():
    report = validate_config(_minimal(adapter={"type": "http"}))
    joined = " ".join(report.errors)
    assert "adapter.base_url" in joined
    assert "adapter.model" in joined


@pytest.mark.parametrize(
    "base_url",
    [
        "file:///example.txt",
        "ftp://example.com/run",
        "https://",
        "http://[broken",
        "http://example.com:bad",
        "http://example.com:0",
        42,
    ],
)
def test_adapter_base_url_requires_http_url(base_url):
    report = validate_config(
        _minimal(adapter={"type": "http", "model": "demo", "base_url": base_url})
    )
    assert any("adapter.base_url" in error for error in report.errors)


def test_openai_adapter_requires_model():
    report = validate_config(_minimal(adapter={"type": "openai"}))
    assert any("adapter.model" in e for e in report.errors)


def test_mock_adapter_requires_fixtures():
    report = validate_config(_minimal(adapter={"type": "mock"}))
    assert any("adapter.fixtures" in e for e in report.errors)


def test_inline_api_key_warns_not_errors():
    report = validate_config(
        _minimal(adapter={"type": "openai", "model": "gpt-x", "api_key": "sk-secret"})
    )
    assert report.ok
    assert any("api_key" in w for w in report.warnings)


def test_unknown_top_level_key_warns():
    report = validate_config(_minimal(banana=True))
    assert report.ok
    assert any("banana" in w for w in report.warnings)


def test_from_dict_preserves_validation_warnings():
    cfg = Config.from_dict(_minimal(banana=True))
    assert any("banana" in warning for warning in cfg.validation_warnings)


def test_bad_version_errors():
    report = validate_config(_minimal(version=2))
    assert any("version" in e for e in report.errors)


def test_bad_seed_type_errors():
    report = validate_config(_minimal(seed="forty-two"))
    assert any("seed" in e for e in report.errors)


def test_bad_fail_on_errors():
    report = validate_config(_minimal(fail_on="sometimes"))
    assert any("fail_on" in e for e in report.errors)


def test_non_object_config_errors():
    report = validate_config(["not", "a", "dict"])
    assert not report.ok


def test_from_dict_raises_on_invalid():
    with pytest.raises(ConfigError):
        Config.from_dict({"adapter": {"type": "mock"}})


def test_from_dict_builds_config():
    cfg = Config.from_dict(
        _minimal(seed=7, pricing={"input_per_1k_usd": 0.5, "output_per_1k_usd": 1.5})
    )
    assert cfg.seed == 7
    assert cfg.adapter.type == "mock"
    assert cfg.fail_on == "any"
    assert cfg.store.endswith("history.db")


def test_pricing_cost_for():
    p = Pricing(input_per_1k_usd=1.0, output_per_1k_usd=2.0)
    # 1000 prompt tokens @ $1/1k + 500 completion @ $2/1k = 1.0 + 1.0
    assert p.cost_for(1000, 500) == pytest.approx(2.0)


def test_load_config_from_file(tmp_path):
    path = tmp_path / "agenteval.config.json"
    path.write_text(json.dumps(_minimal(seed=99)), encoding="utf-8")
    cfg = load_config(str(path))
    assert cfg.seed == 99
    assert cfg.source_path == str(path)
