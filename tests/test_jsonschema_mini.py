from agent_eval.jsonschema_mini import is_valid, validate


def test_type_checks():
    assert is_valid("hi", {"type": "string"})
    assert not is_valid(5, {"type": "string"})
    assert is_valid(5, {"type": "integer"})
    assert not is_valid(True, {"type": "integer"})  # bool is not integer
    assert is_valid(True, {"type": "boolean"})
    assert is_valid(None, {"type": "null"})
    assert is_valid(1.5, {"type": "number"})
    assert is_valid([], {"type": "array"})
    assert is_valid({}, {"type": "object"})


def test_type_list():
    schema = {"type": ["string", "null"]}
    assert is_valid("x", schema)
    assert is_valid(None, schema)
    assert not is_valid(3, schema)


def test_object_required_and_properties():
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}, "age": {"type": "integer"}},
        "required": ["name"],
    }
    assert is_valid({"name": "Ada", "age": 30}, schema)
    assert not is_valid({"age": 30}, schema)
    assert not is_valid({"name": 5}, schema)


def test_additional_properties_false():
    schema = {"type": "object", "properties": {"a": {}}, "additionalProperties": False}
    assert is_valid({"a": 1}, schema)
    errs = validate({"a": 1, "b": 2}, schema)
    assert any("additional property 'b'" in e for e in errs)


def test_additional_properties_schema():
    schema = {"type": "object", "properties": {}, "additionalProperties": {"type": "integer"}}
    assert is_valid({"x": 1}, schema)
    assert not is_valid({"x": "no"}, schema)


def test_enum_and_const():
    assert is_valid("a", {"enum": ["a", "b"]})
    assert not is_valid("c", {"enum": ["a", "b"]})
    assert is_valid(7, {"const": 7})
    assert not is_valid(8, {"const": 7})


def test_number_bounds():
    schema = {"type": "number", "minimum": 0, "maximum": 10, "exclusiveMaximum": 10}
    assert is_valid(5, schema)
    assert not is_valid(-1, schema)
    assert not is_valid(10, schema)  # exclusiveMaximum
    assert is_valid(4, {"type": "integer", "multipleOf": 2})
    assert not is_valid(5, {"type": "integer", "multipleOf": 2})


def test_string_constraints():
    schema = {"type": "string", "minLength": 2, "maxLength": 4, "pattern": "^a"}
    assert is_valid("abc", schema)
    assert not is_valid("a", schema)  # too short
    assert not is_valid("abcde", schema)  # too long
    assert not is_valid("xyz", schema)  # pattern


def test_array_items_and_bounds():
    schema = {"type": "array", "items": {"type": "integer"}, "minItems": 1, "maxItems": 3}
    assert is_valid([1, 2], schema)
    assert not is_valid([], schema)
    assert not is_valid([1, 2, 3, 4], schema)
    assert not is_valid([1, "two"], schema)


def test_unique_items():
    schema = {"type": "array", "uniqueItems": True}
    assert is_valid([1, 2, 3], schema)
    assert not is_valid([1, 1], schema)


def test_combinators():
    assert is_valid(5, {"anyOf": [{"type": "string"}, {"type": "integer"}]})
    assert not is_valid([], {"anyOf": [{"type": "string"}, {"type": "integer"}]})
    assert is_valid("x", {"oneOf": [{"type": "string"}, {"type": "integer"}]})
    assert not is_valid(5, {"oneOf": [{"type": "integer"}, {"type": "number"}]})  # matches both
    assert is_valid("x", {"not": {"type": "integer"}})
    assert is_valid(3, {"allOf": [{"type": "integer"}, {"minimum": 1}]})
    assert not is_valid(0, {"allOf": [{"type": "integer"}, {"minimum": 1}]})


def test_nested_object():
    schema = {
        "type": "object",
        "properties": {
            "items": {"type": "array", "items": {"type": "object", "required": ["id"]}}
        },
    }
    assert is_valid({"items": [{"id": 1}]}, schema)
    assert not is_valid({"items": [{"name": "x"}]}, schema)
