"""Tests for draft/robotraconteur.schema.json.

The cases are in the JSON files next to this file, so that implementations in
any language can use them. Each file is an array of groups:

    {
      "description": "...",
      "def": "typeString",       (optional)
      "tests": [ { "description": "...", "data": ..., "valid": true } ]
    }

A group without "def" is checked against the whole schema, as a document. A
group with "def" is checked against that definition in "$defs", which may be
a path such as "elementData/$defs/double".

The cases check what the schema accepts. A reader checks more than the schema
can: see "Readers and Writers" in draft/json_encoding.md.
"""

import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
DRAFT = REPO_ROOT / "draft"
SCHEMA_PATH = DRAFT / "robotraconteur.schema.json"
SCHEMA = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
SCHEMA_URI = "https://robotraconteur.com/schemas/json/1.0/robotraconteur.schema.json"


def _validator(def_name):
    if def_name is None:
        return Draft202012Validator(SCHEMA)
    # A schema of the definition alone, with the definitions it refers to
    return Draft202012Validator(
        {"$schema": SCHEMA["$schema"], "$ref": "#/$defs/" + def_name, "$defs": SCHEMA["$defs"]}
    )


def _cases():
    params = []
    for path in sorted(HERE.glob("*.json")):
        for group in json.loads(path.read_text(encoding="utf-8")):
            for test in group["tests"]:
                test_id = f"{path.stem}: {group['description']}: {test['description']}"
                params.append(pytest.param(group.get("def"), test["data"], test["valid"], id=test_id))
    return params


CASES = _cases()


def test_schema_is_valid():
    Draft202012Validator.check_schema(SCHEMA)


def test_schema_id():
    assert SCHEMA["$id"] == SCHEMA_URI


@pytest.mark.parametrize("def_name,data,valid", CASES)
def test_case(def_name, data, valid):
    errors = list(_validator(def_name).iter_errors(data))
    if valid:
        assert not errors, errors[0].message
    else:
        assert errors, "expected the schema to reject this value"


def test_cases_not_empty():
    assert len(CASES) > 100


def test_every_case_has_both_outcomes():
    """Each group shows something accepted and something rejected."""
    for path in sorted(HERE.glob("*.json")):
        for group in json.loads(path.read_text(encoding="utf-8")):
            outcomes = {t["valid"] for t in group["tests"]}
            assert outcomes == {True, False}, f"{path.name}: {group['description']}"


def test_patterns_are_portable():
    """Patterns use no lookaround and no shorthand classes, which differ between engines."""

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "pattern":
                    yield value
                else:
                    yield from walk(value)
        elif isinstance(node, list):
            for value in node:
                yield from walk(value)

    patterns = list(walk({k: v for k, v in SCHEMA.items() if k != "description"}))
    assert patterns
    for pattern in patterns:
        assert not re.search(r"\(\?[=!<]", pattern), pattern
        assert not re.search(r"\\[wWsSdDbB]", pattern), pattern


def _spec_documents():
    """The ```json blocks of the standards that are whole documents."""
    params = []
    for name in ("json_encoding.md", "json_messages.md"):
        text = (DRAFT / name).read_text(encoding="utf-8")
        for i, block in enumerate(re.findall(r"^```json\n(.*?)^```", text, flags=re.DOTALL | re.MULTILINE)):
            try:
                data = json.loads(block)
            except ValueError:
                continue  # a fragment, or several values
            if isinstance(data, dict) and "$schema" in data:
                params.append(pytest.param(data, id=f"{name} block {i}"))
    return params


SPEC_DOCUMENTS = _spec_documents()


def test_spec_has_a_document():
    assert SPEC_DOCUMENTS


@pytest.mark.parametrize("data", SPEC_DOCUMENTS)
def test_spec_document(data):
    errors = list(Draft202012Validator(SCHEMA).iter_errors(data))
    assert not errors, errors[0].message
    assert data["$schema"] == SCHEMA_URI
