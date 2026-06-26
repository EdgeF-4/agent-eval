"""A small, dependency-free JSON Schema validator (Draft-07 subset).

Agent outputs are usually validated against fairly plain schemas — an object
with typed fields, a few required keys, an enum or two. Pulling in a full
JSON Schema implementation just for that would break the zero-dependency
promise, so this module implements the subset that actually comes up:

``type`` (incl. lists), ``enum``, ``const``, ``properties``, ``required``,
``additionalProperties`` (bool or schema), ``items``, ``minItems``,
``maxItems``, ``uniqueItems``, ``minimum``, ``maximum``, ``exclusiveMinimum``,
``exclusiveMaximum``, ``multipleOf``, ``minLength``, ``maxLength``, ``pattern``,
and the combinators ``allOf`` / ``anyOf`` / ``oneOf`` / ``not``.

It returns a list of human-readable error strings (empty means valid). It is
intentionally not a complete implementation; unsupported keywords are ignored.
"""

from __future__ import annotations

import re
from typing import Any

_TYPE_CHECKS = {
    "object": lambda v: isinstance(v, dict),
    "array": lambda v: isinstance(v, list),
    "string": lambda v: isinstance(v, str),
    "boolean": lambda v: isinstance(v, bool),
    "null": lambda v: v is None,
    "number": lambda v: isinstance(v, (int, float)) and not isinstance(v, bool),
    "integer": lambda v: isinstance(v, int) and not isinstance(v, bool),
}


def _type_name(value: Any) -> str:
    for name, check in _TYPE_CHECKS.items():
        if name in ("number",):  # prefer the more specific names
            continue
        if check(value):
            return name
    if isinstance(value, float):
        return "number"
    return type(value).__name__


def _matches_type(value: Any, expected: Any) -> bool:
    types = expected if isinstance(expected, list) else [expected]
    return any(_TYPE_CHECKS.get(t, lambda _v: True)(value) for t in types)


def validate(instance: Any, schema: Any, path: str = "$") -> list[str]:
    """Return a list of validation errors for ``instance`` against ``schema``."""
    errors: list[str] = []
    if schema is True or schema == {}:
        return errors
    if schema is False:
        return [f"{path}: schema forbids any value"]
    if not isinstance(schema, dict):
        return errors

    if "type" in schema and not _matches_type(instance, schema["type"]):
        return [f"{path}: expected type {schema['type']}, got {_type_name(instance)}"]

    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path}: {instance!r} is not one of {schema['enum']}")
    if "const" in schema and instance != schema["const"]:
        errors.append(f"{path}: expected const {schema['const']!r}, got {instance!r}")

    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        errors.extend(_validate_number(instance, schema, path))
    if isinstance(instance, str):
        errors.extend(_validate_string(instance, schema, path))
    if isinstance(instance, list):
        errors.extend(_validate_array(instance, schema, path))
    if isinstance(instance, dict):
        errors.extend(_validate_object(instance, schema, path))

    errors.extend(_validate_combinators(instance, schema, path))
    return errors


def _validate_number(value: float, schema: dict[str, Any], path: str) -> list[str]:
    errors: list[str] = []
    if "minimum" in schema and value < schema["minimum"]:
        errors.append(f"{path}: {value} < minimum {schema['minimum']}")
    if "maximum" in schema and value > schema["maximum"]:
        errors.append(f"{path}: {value} > maximum {schema['maximum']}")
    if "exclusiveMinimum" in schema and value <= schema["exclusiveMinimum"]:
        errors.append(f"{path}: {value} <= exclusiveMinimum {schema['exclusiveMinimum']}")
    if "exclusiveMaximum" in schema and value >= schema["exclusiveMaximum"]:
        errors.append(f"{path}: {value} >= exclusiveMaximum {schema['exclusiveMaximum']}")
    if "multipleOf" in schema and schema["multipleOf"]:
        quotient = value / schema["multipleOf"]
        if abs(quotient - round(quotient)) > 1e-9:
            errors.append(f"{path}: {value} is not a multiple of {schema['multipleOf']}")
    return errors


def _validate_string(value: str, schema: dict[str, Any], path: str) -> list[str]:
    errors: list[str] = []
    if "minLength" in schema and len(value) < schema["minLength"]:
        errors.append(f"{path}: string shorter than minLength {schema['minLength']}")
    if "maxLength" in schema and len(value) > schema["maxLength"]:
        errors.append(f"{path}: string longer than maxLength {schema['maxLength']}")
    if "pattern" in schema and not re.search(schema["pattern"], value):
        errors.append(f"{path}: string does not match pattern {schema['pattern']!r}")
    return errors


def _validate_array(value: list[Any], schema: dict[str, Any], path: str) -> list[str]:
    errors: list[str] = []
    if "minItems" in schema and len(value) < schema["minItems"]:
        errors.append(f"{path}: array shorter than minItems {schema['minItems']}")
    if "maxItems" in schema and len(value) > schema["maxItems"]:
        errors.append(f"{path}: array longer than maxItems {schema['maxItems']}")
    if schema.get("uniqueItems") and len(value) != len({repr(v) for v in value}):
        errors.append(f"{path}: array items are not unique")
    if "items" in schema:
        item_schema = schema["items"]
        for index, item in enumerate(value):
            errors.extend(validate(item, item_schema, f"{path}[{index}]"))
    return errors


def _validate_object(value: dict[str, Any], schema: dict[str, Any], path: str) -> list[str]:
    errors: list[str] = []
    for key in schema.get("required", []):
        if key not in value:
            errors.append(f"{path}: missing required property '{key}'")

    properties = schema.get("properties", {})
    for key, subschema in properties.items():
        if key in value:
            errors.extend(validate(value[key], subschema, f"{path}.{key}"))

    additional = schema.get("additionalProperties", True)
    if additional is not True:
        extras = [k for k in value if k not in properties]
        if additional is False:
            for key in extras:
                errors.append(f"{path}: additional property '{key}' is not allowed")
        elif isinstance(additional, dict):
            for key in extras:
                errors.extend(validate(value[key], additional, f"{path}.{key}"))
    return errors


def _validate_combinators(instance: Any, schema: dict[str, Any], path: str) -> list[str]:
    errors: list[str] = []
    if "allOf" in schema:
        for index, sub in enumerate(schema["allOf"]):
            errors.extend(validate(instance, sub, f"{path}(allOf[{index}])"))
    if "anyOf" in schema:
        if not any(not validate(instance, sub, path) for sub in schema["anyOf"]):
            errors.append(f"{path}: does not match any schema in anyOf")
    if "oneOf" in schema:
        matches = sum(1 for sub in schema["oneOf"] if not validate(instance, sub, path))
        if matches != 1:
            errors.append(f"{path}: matched {matches} schemas in oneOf (expected exactly 1)")
    if "not" in schema and not validate(instance, schema["not"], path):
        errors.append(f"{path}: matches schema under 'not' but should not")
    return errors


def is_valid(instance: Any, schema: Any) -> bool:
    return not validate(instance, schema)
