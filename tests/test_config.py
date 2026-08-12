import json

import pytest

from agent_eval.config import Config, ConfigError, Pricing, load_config, validate_config


def _minimal(**overrides):
    data = {
        "version": 1,
        "suite": "suite.json",
        "adapter": {"type": "mock", "fixtures": "responses.json"},
    }
    data.update(overrides)
    return data


def test_valid_minimal_config():
    report = validate_config(_minimal())
    assert report.ok, report.errors


def test_missing_suite_is_error():
    report = validate_config({"adapter": {"type": "mock", "fixtures": "r.json"}})
    assert any("suite" in error for error in report.errors)


def test_unsupported_adapter_explains_offline_path():
    report = validate_config(_minimal(adapter={"type": "remote-service"}))
    joined = " ".join(report.errors)
    assert "adapter.type" in joined
    assert "export responses" in joined
    assert "set adapter.fixtures" in joined


def test_mock_adapter_requires_fixtures_and_explains_fix():
    report = validate_config(_minimal(adapter={"type": "mock"}))
    joined = " ".join(report.errors)
    assert "adapter.fixtures" in joined
    assert "set it to a fixture JSON path" in joined


@pytest.mark.parametrize(
    ("adapter", "field"),
    [
        ({"type": "mock", "fixtures": 7}, "adapter.fixtures"),
        ({"type": "mock", "fixtures": "r.json", "model": []}, "adapter.model"),
        ({"type": "mock", "fixtures": "r.json", "extra": []}, "adapter.extra"),
    ],
)
def test_replay_adapter_field_types_are_validated(adapter, field):
    report = validate_config(_minimal(adapter=adapter))
    assert any(field in error for error in report.errors)


def test_unknown_adapter_field_warns_as_ignored():
    report = validate_config(
        _minimal(
            adapter={
                "type": "mock",
                "fixtures": "responses.json",
                "unused_option": "not-used",
            }
        )
    )
    assert report.ok
    assert any("unused_option" in warning for warning in report.warnings)


def test_unknown_top_level_key_warns():
    report = validate_config(_minimal(banana=True))
    assert report.ok
    assert any("banana" in warning for warning in report.warnings)


def test_from_dict_preserves_validation_warnings():
    config = Config.from_dict(_minimal(banana=True))
    assert any("banana" in warning for warning in config.validation_warnings)


def test_bad_version_errors():
    report = validate_config(_minimal(version=2))
    assert any("version" in error for error in report.errors)


def test_bad_seed_type_errors():
    report = validate_config(_minimal(seed="forty-two"))
    assert any("seed" in error for error in report.errors)


def test_bad_fail_on_errors():
    report = validate_config(_minimal(fail_on="sometimes"))
    assert any("fail_on" in error for error in report.errors)


def test_non_object_config_errors():
    report = validate_config(["not", "a", "dict"])
    assert not report.ok


def test_from_dict_raises_on_invalid():
    with pytest.raises(ConfigError):
        Config.from_dict({"adapter": {"type": "mock"}})


def test_from_dict_builds_config():
    config = Config.from_dict(
        _minimal(
            seed=7,
            pricing={"input_per_1k_usd": 0.5, "output_per_1k_usd": 1.5},
        )
    )
    assert config.seed == 7
    assert config.adapter.type == "mock"
    assert config.fail_on == "any"
    assert config.store.endswith("history.db")


def test_pricing_cost_for():
    pricing = Pricing(input_per_1k_usd=1.0, output_per_1k_usd=2.0)
    assert pricing.cost_for(1000, 500) == pytest.approx(2.0)


def test_load_config_from_file(tmp_path):
    path = tmp_path / "agenteval.config.json"
    path.write_text(json.dumps(_minimal(seed=99)), encoding="utf-8")
    config = load_config(str(path))
    assert config.seed == 99
    assert config.source_path == str(path)


def test_invalid_config_json_explains_fix(tmp_path):
    path = tmp_path / "agenteval.config.json"
    path.write_text("{broken", encoding="utf-8")
    with pytest.raises(ConfigError, match="fix the JSON syntax and retry"):
        load_config(str(path))
