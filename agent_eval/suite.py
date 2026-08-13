"""Versioned test-suite model and loader.

A suite is a named, versioned list of cases. Two properties matter for a
regression harness:

* **Versioning**: the suite carries an explicit ``version`` string, and we
  also compute a content hash so a comparison can tell whether two runs were
  measuring the *same* suite.
* **Stability**: the content hash is computed over cases sorted by id, so
  reordering cases (a cosmetic change) does not invalidate a baseline, while
  editing a case's input or assertions does.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .models import TestCase
from .seeding import stable_hexdigest


class SuiteError(ValueError):
    """Raised when a suite file is structurally invalid."""


@dataclass
class Suite:
    name: str
    version: str
    cases: list[TestCase] = field(default_factory=list)
    source_path: str | None = None

    @property
    def content_hash(self) -> str:
        """Stable hash of the suite's cases (order-independent)."""
        payload = sorted((c.to_dict() for c in self.cases), key=lambda d: d["id"])
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return stable_hexdigest(canonical)[:16]

    def case(self, case_id: str) -> TestCase | None:
        for c in self.cases:
            if c.id == case_id:
                return c
        return None


def validate_suite(data: Any) -> list[str]:
    """Validate a raw suite dict, returning a list of error strings."""
    errors: list[str] = []
    if not isinstance(data, dict):
        return ["root: suite must be a JSON object"]

    if not isinstance(data.get("name"), str) or not data.get("name", "").strip():
        errors.append("name: required, must be a non-empty string")

    version = data.get("version")
    if not isinstance(version, (str, int)) or isinstance(version, bool):
        errors.append("version: required, must be a string or integer")

    cases = data.get("cases")
    if not isinstance(cases, list) or not cases:
        errors.append("cases: required, must be a non-empty array")
        return errors

    seen_ids: set[str] = set()
    for index, case in enumerate(cases):
        prefix = f"cases[{index}]"
        if not isinstance(case, dict):
            errors.append(f"{prefix}: must be an object")
            continue
        cid = case.get("id")
        if not isinstance(cid, str) or not cid.strip():
            errors.append(f"{prefix}.id: required, must be a non-empty string")
        elif cid in seen_ids:
            errors.append(f"{prefix}.id: duplicate case id '{cid}'")
        else:
            seen_ids.add(cid)

        if "input" not in case:
            errors.append(f"{prefix}.input: required")

        assertions = case.get("assert")
        if not isinstance(assertions, list):
            errors.append(f"{prefix}.assert: required, must be an array of assertions")
        else:
            for a_index, assertion in enumerate(assertions):
                if not isinstance(assertion, dict) or "type" not in assertion:
                    errors.append(
                        f"{prefix}.assert[{a_index}]: each assertion must be an "
                        "object with a 'type'"
                    )

        if "tags" in case and not isinstance(case["tags"], list):
            errors.append(f"{prefix}.tags: must be an array")
        if "seed" in case and case["seed"] is not None:
            if not isinstance(case["seed"], int) or isinstance(case["seed"], bool):
                errors.append(f"{prefix}.seed: must be an integer or null")

    return errors


def suite_from_dict(data: dict[str, Any], *, source_path: str | None = None) -> Suite:
    errors = validate_suite(data)
    if errors:
        raise SuiteError("invalid suite:\n  - " + "\n  - ".join(errors))

    cases = [
        TestCase(
            id=case["id"],
            input=case["input"],
            assertions=list(case.get("assert") or []),
            description=case.get("description", ""),
            tags=list(case.get("tags") or []),
            seed=case.get("seed"),
            adapter_overrides=dict(case.get("adapter") or {}),
        )
        for case in data["cases"]
    ]
    return Suite(
        name=data["name"],
        version=str(data["version"]),
        cases=cases,
        source_path=source_path,
    )


def load_suite(path: str) -> Suite:
    """Load and validate a suite file from ``path``."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except json.JSONDecodeError as exc:
        raise SuiteError(
            f"suite JSON is invalid at line {exc.lineno}, column {exc.colno}; "
            "fix the JSON syntax and retry"
        ) from exc
    except UnicodeError as exc:
        raise SuiteError(
            "suite file is not valid UTF-8; save it as UTF-8 and retry"
        ) from exc
    return suite_from_dict(raw, source_path=path)
