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

The directory "generated" holds a schema that schema/robdef_schema.py
generates for one type, by the rules of "Generated Schemas" in
draft/json_encoding.md. Its cases are changes to the document
reading.json: "path" gives the place, as a list of property names and array
indexes, and "value" the new value, or "remove" is true.

draft/robotraconteur.schema.json is generated from the template
schema/base/robotraconteur.schema.json.j2 by schema/gen_base_schema.py, and
must compile in the strict mode of Ajv: run "npm install --prefix schema" to
include that check.

The cases check what the schema accepts. A reader checks more than the schema
can: see "Readers and Writers" in draft/json_encoding.md.

Set ROBOTRACONTEUR_DIR to a checkout of robotraconteur/robotraconteur to also
generate a schema for every value type of its test service definitions, and
RR_STANDARD_ROBDEF_DIR to a checkout of
robotraconteur/robotraconteur_standard_robdef to do the same for the standard
service definitions.
"""

import copy
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))

import robdef_schema  # noqa: E402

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


def test_schema_matches_template():
    """The schema is generated from schema/base/robotraconteur.schema.json.j2."""
    import gen_base_schema

    assert gen_base_schema.render() == SCHEMA_PATH.read_text(encoding="utf-8"), (
        "draft/robotraconteur.schema.json is out of date: run python schema/gen_base_schema.py"
    )


# The depth that "JSON Schema" in draft/json_encoding.md says the tests check:
# validators recurse several times for each level of a document, so a document
# within the nesting limit of 512 can exhaust their stack
VALIDATED_DEPTH = 32


def _nested_varvalues(depth, leaf):
    doc = {"$type": "double", "$value": leaf}
    for _ in range(depth):
        doc = {"$type": "varvalue{list}", "$value": [doc]}
    return doc


def _nested_elements(depth, leaf):
    element = {"ElementType": 1, "ElementName": "x", "Data": [leaf]}
    for _ in range(depth):
        element = {"ElementType": 102, "ElementName": "x", "Data": [element]}
    return {"$type": "$messageelement", "$value": element}


@pytest.mark.parametrize("nest", [_nested_varvalues, _nested_elements], ids=["varvalue", "element"])
def test_validates_nested_documents(nest):
    """The schema can validate documents nested VALIDATED_DEPTH deep, and still checks the innermost value."""
    validator = Draft202012Validator(SCHEMA)
    assert validator.is_valid(nest(VALIDATED_DEPTH, 1.5))
    assert not validator.is_valid(nest(VALIDATED_DEPTH, "x"))


def test_ajv_strict():
    """Ajv compiles the schema in strict mode and agrees with the cases.

    Needs Node.js and "npm install --prefix schema"; skipped without them.
    """
    node = shutil.which("node")
    if node is None:
        pytest.skip("node not found")
    result = subprocess.run(
        [node, str(HERE.parent / "ajv_strict_check.js")], capture_output=True, text=True, check=False
    )
    if result.returncode == 2:
        pytest.skip("ajv not installed: npm install --prefix schema")
    assert result.returncode == 0, result.stderr + result.stdout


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


GUARD = "[\\n\\r\x85\u2028\u2029]$"


def test_end_anchors_are_guarded():
    """A pattern that ends with "$" also rejects a trailing line terminator.

    Some engines let "$" match before a final line feed, and some before a carriage return,
    U+0085, U+2028 or U+2029 as well. The patterns for "$type" need no guard of their own,
    since "typeString" has one.
    """

    def has_guard(node):
        if isinstance(node, dict):
            return node.get("pattern") == GUARD or any(has_guard(v) for v in node.values())
        if isinstance(node, list):
            return any(has_guard(v) for v in node)
        return False

    def walk(node, name):
        if isinstance(node, dict):
            pattern = node.get("pattern")
            if isinstance(pattern, str) and pattern.endswith("$") and not pattern.endswith("\\$"):
                if pattern != GUARD and name != "$type":
                    assert has_guard(node.get("not")), pattern
            for key, value in node.items():
                if key == "properties" and isinstance(value, dict):
                    for prop, sub in value.items():
                        walk(sub, prop)
                elif key != "description":
                    walk(value, name if key in ("if", "then", "not", "anyOf", "allOf", "oneOf") else None)
        elif isinstance(node, list):
            for value in node:
                walk(value, name)

    assert has_guard(SCHEMA["$defs"]["typeString"]["not"])
    walk(SCHEMA, None)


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


# ---------------------------------------------------------------------------
# A schema generated for a type
# ---------------------------------------------------------------------------

GENERATED = HERE / "generated"
READING_SCHEMA = json.loads((GENERATED / "experimental.json_example.Reading.schema.json").read_text(encoding="utf-8"))
READING = json.loads((GENERATED / "reading.json").read_text(encoding="utf-8"))
READING_CASES = json.loads((GENERATED / "cases.json").read_text(encoding="utf-8"))


def _reading_validator():
    Draft202012Validator.check_schema(READING_SCHEMA)
    registry = Registry().with_resource(SCHEMA_URI, Resource.from_contents(SCHEMA))
    return Draft202012Validator(READING_SCHEMA, registry=registry)


def _apply(case):
    data = copy.deepcopy(READING)
    if case.get("unchanged"):
        return data
    path = case["path"]
    if not path:
        return case["value"]
    parent = data
    for key in path[:-1]:
        parent = parent[key]
    if case.get("remove"):
        del parent[path[-1]]
    else:
        parent[path[-1]] = case["value"]
    return data


def test_generated_document_is_a_document():
    """A document of a generated schema is also a document of the schema."""
    assert not list(Draft202012Validator(SCHEMA).iter_errors(READING))


@pytest.mark.parametrize("case", [pytest.param(c, id=c["description"]) for c in READING_CASES])
def test_generated_case(case):
    errors = list(_reading_validator().iter_errors(_apply(case)))
    if case["valid"]:
        assert not errors, errors[0].message
    else:
        assert errors, "expected the generated schema to reject this value"


def test_generated_schema_is_current():
    """The schema in the repository is what the generator writes."""
    robdef = (GENERATED / "experimental.json_example.robdef").read_text(encoding="utf-8")
    assert robdef_schema.generate([robdef], "experimental.json_example.Reading") == READING_SCHEMA


def test_generator_uses_this_schema():
    assert robdef_schema.BASE_URI == SCHEMA_URI


def _referenced_definitions(node):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "$ref" and isinstance(value, str) and value.startswith(SCHEMA_URI + "#/$defs/"):
                yield value[len(SCHEMA_URI + "#/$defs/"):]
            else:
                yield from _referenced_definitions(value)
    elif isinstance(node, list):
        for value in node:
            yield from _referenced_definitions(value)


# The definitions that generated schemas may refer to: the table of
# "Generated Schemas" in draft/json_encoding.md
PUBLIC_DEFINITIONS = {
    "double", "single", "int8", "uint8", "int16", "uint16", "int32", "uint32", "int64", "uint64",
    "bool", "string", "cdouble", "csingle", "array", "multidimarray", "structure", "pod", "namedarray",
    "enumValue", "list", "mapInt32", "mapString", "varvalue", "envelope", "valueEnvelope",
}  # fmt: skip


def test_public_definitions_exist():
    assert PUBLIC_DEFINITIONS <= set(SCHEMA["$defs"])
    spec = (DRAFT / "json_encoding.md").read_text(encoding="utf-8")
    table = spec[spec.index("### Generated Schemas"):]
    for name in PUBLIC_DEFINITIONS - {"uint8", "int16", "uint16", "int32", "uint32", "int64"}:
        assert "`" + name + "`" in table, name


def test_generated_schema_uses_public_definitions():
    assert set(_referenced_definitions(READING_SCHEMA)) <= PUBLIC_DEFINITIONS


TYPE_CASES = [
    ("double", 1.5, "a"),
    ("double[3]", [1, 2, 3], [1, 2]),
    ("double[3-]", [1], [1, 2, 3, 4]),
    ("double[2,]", {"dims": [2], "array": [1, 2]}, {"dims": [3], "array": [1, 2, 3]}),
    ("double[2,2]", {"dims": [2, 2], "array": [1, 2, 3, 4]}, [1, 2, 3, 4]),
    ("uint8[]{list}", [[1], []], [[256]]),
    ("varvalue{string}", {"a": None, "b": {"$type": "string", "$value": "c"}}, {"a": 1}),
    ("experimental.json_example.Mode", 2, "halt"),
    ("experimental.json_example.Point[*]", {"dims": [1], "array": [{"x": 0, "y": 0}]}, {"dims": [1], "array": [{"x": 0}]}),
    ("experimental.json_example.Sample{int32}", {"1": {"channel": 1, "range": [0, 1], "gain": [1, 0, 0, 1]}}, {"1": None}),
]  # fmt: skip


@pytest.mark.parametrize("type_text,good,bad", TYPE_CASES, ids=[c[0] for c in TYPE_CASES])
def test_generated_for_type(type_text, good, bad):
    """Schemas can be generated for any type string, not only named types."""
    robdef = (GENERATED / "experimental.json_example.robdef").read_text(encoding="utf-8")
    schema = robdef_schema.generate([robdef], type_text)
    Draft202012Validator.check_schema(schema)
    assert set(_referenced_definitions(schema)) <= PUBLIC_DEFINITIONS
    registry = Registry().with_resource(SCHEMA_URI, Resource.from_contents(SCHEMA))
    validator = Draft202012Validator(schema, registry=registry)
    assert not list(validator.iter_errors({"$type": type_text, "$value": good}))
    assert list(validator.iter_errors({"$type": type_text, "$value": bad}))
    assert list(validator.iter_errors({"$type": "int8", "$value": 1}))


def test_generated_varvalue_without_a_named_document_type():
    """A document type with no named type checks a varvalue against every service definition given."""
    robdef = (GENERATED / "experimental.json_example.robdef").read_text(encoding="utf-8")
    schema = robdef_schema.generate([robdef], "varvalue{list}")
    registry = Registry().with_resource(SCHEMA_URI, Resource.from_contents(SCHEMA))
    validator = Draft202012Validator(schema, registry=registry)

    def document(point):
        return {"$type": "varvalue{list}", "$value": [{"$type": "experimental.json_example.Point", "$value": point}]}

    assert not list(validator.iter_errors(document({"x": 0, "y": 0})))
    assert list(validator.iter_errors(document({"x": 0})))


# Service definitions that import each other: "app" imports "geom", which imports "units"
UNITS_ROBDEF = "service ex.units\n\nstdver 0.10\n\nenum Unit\n    meter = 0,\n    foot\nend\n\nstruct Scale\n    field double factor\nend\n"
GEOM_ROBDEF = (
    "service ex.geom\n\nstdver 0.10\n\nimport ex.units\n\nnamedarray Vec\n    field double x\n    field double y\nend\n\n"
    "struct Pose\n    field Vec p\n    field ex.units.Unit unit\nend\n"
)
APP_ROBDEF = (
    "service ex.app\n\nstdver 0.10\n\nimport ex.geom\nusing ex.geom.Pose\nusing ex.geom.Vec as V\n\n"
    "struct S\n    field Pose pose\n    field V v\n    field ex.geom.Vec[2]{list} vl\n    field ex.app.S next\n    field varvalue any\nend\n\n"
    "object O\n    property double end\n    function void f(double a)\nend\n"
)
OTHER_ROBDEF = "service ex.other\n\nstdver 0.10\n\nstruct T\n    field double x\nend\n"
APP_VALUE = {
    "pose": {"p": {"x": 1, "y": 2}, "unit": 1},
    "v": {"x": 1, "y": 2},
    "vl": [[{"x": 1, "y": 2}, {"x": 3, "y": 4}]],
    "next": None,
    "any": None,
}


def _app_errors(schema, field, value):
    registry = Registry().with_resource(SCHEMA_URI, Resource.from_contents(SCHEMA))
    document = {"$type": "ex.app.S", "$value": dict(APP_VALUE, **{field: value})}
    return list(Draft202012Validator(schema, registry=registry).iter_errors(document))


def test_generator_imports_and_using():
    """Types of imported service definitions are found by their qualified names and by "using" aliases."""
    schema = robdef_schema.generate([APP_ROBDEF, GEOM_ROBDEF, UNITS_ROBDEF, OTHER_ROBDEF], "ex.app.S")
    Draft202012Validator.check_schema(schema)
    assert set(_referenced_definitions(schema)) <= PUBLIC_DEFINITIONS
    # The definitions are named by qualified names, whatever name the field used
    assert {"ex.app.S", "ex.geom.Pose", "ex.geom.Vec", "ex.units.Unit"} <= set(schema["$defs"])
    assert "ex.app.O" not in schema["$defs"]
    assert not _app_errors(schema, "any", None)
    # A field declared with "using" and with "using ... as"
    assert _app_errors(schema, "pose", {"p": {"x": 1}, "unit": 1})
    assert _app_errors(schema, "v", {"x": 1})
    assert not _app_errors(schema, "v", {"$b64value": "AAAA"})
    # A "$type" is the qualified name, not the alias
    assert not _app_errors(schema, "pose", {"$type": "ex.geom.Pose", "$value": None})
    assert _app_errors(schema, "pose", {"$type": "Pose", "$value": None})
    assert _app_errors(schema, "pose", {"$type": "ex.app.Pose", "$value": None})
    assert not _app_errors(schema, "v", {"$type": "ex.geom.Vec", "$value": {"x": 1, "y": 2}})
    assert _app_errors(schema, "v", {"$type": "ex.app.V", "$value": {"x": 1, "y": 2}})
    # A type of a service definition that an import imports
    assert _app_errors(schema, "pose", {"p": {"x": 1, "y": 2}, "unit": "foot"})
    # A container of a fixed length array of an imported type
    assert _app_errors(schema, "vl", [[{"x": 1, "y": 2}]])
    assert _app_errors(schema, "vl", [[{"x": 1, "y": 2}, {"x": 3}]])
    # A field of the type itself, by its qualified name
    assert not _app_errors(schema, "next", dict(APP_VALUE))
    assert _app_errors(schema, "next", dict(APP_VALUE, v=None))


def test_generated_varvalue_scope():
    """A varvalue is checked for the service definition of the type and its imports, direct or not, and no others."""
    texts = [APP_ROBDEF, GEOM_ROBDEF, UNITS_ROBDEF, OTHER_ROBDEF]
    schema = robdef_schema.generate(texts, "ex.app.S")

    def errors(type_text, value):
        return _app_errors(schema, "any", {"$type": type_text, "$value": value})

    assert not errors("ex.app.S", None) and errors("ex.app.S", {"pose": None})
    assert not errors("ex.geom.Vec", {"x": 1, "y": 2}) and errors("ex.geom.Vec", {"x": 1})
    assert not errors("ex.geom.Vec[]", [{"x": 1, "y": 2}]) and errors("ex.geom.Vec[]", [{"x": 1}])
    assert not errors("ex.units.Scale", {"factor": 2}) and errors("ex.units.Scale", {})
    assert not errors("ex.units.Scale{list}", [{"factor": 2}, None]) and errors("ex.units.Scale{list}", [{}])
    assert not errors("ex.units.Unit", 1) and errors("ex.units.Unit", "foot")
    # Not imported by ex.app: checked only as the schema of the standard checks it
    assert not errors("ex.other.T", {}) and not errors("ex.other.T", 5)
    # An object is not a value type, so it has no rule
    assert "ex.app.O" not in json.dumps(schema)
    # The service definition of the type alone, when its imports use nothing of the others
    units = robdef_schema.generate(texts, "ex.units.Scale")
    assert set(units.get("$defs", {})) == {"ex.units.Scale"}
    # A type with no named type is checked against every service definition given
    everything = robdef_schema.generate(texts, "varvalue{list}")
    registry = Registry().with_resource(SCHEMA_URI, Resource.from_contents(SCHEMA))
    validator = Draft202012Validator(everything, registry=registry)
    for type_text, bad in (("ex.other.T", {}), ("ex.units.Scale", {}), ("ex.geom.Vec", {"x": 1}), ("ex.app.S", {})):
        assert list(validator.iter_errors({"$type": "varvalue{list}", "$value": [{"$type": type_text, "$value": bad}]}))


def test_generator_needs_the_imports_it_uses():
    """A type of a service definition that is not given is an error, where the schema needs it."""
    with pytest.raises(robdef_schema.SchemaError):
        robdef_schema.generate([APP_ROBDEF], "ex.app.S")
    with pytest.raises(robdef_schema.SchemaError):
        robdef_schema.generate([APP_ROBDEF, GEOM_ROBDEF], "ex.app.S")
    # A type that uses nothing of the missing service definition can still be given a schema
    assert robdef_schema.generate([GEOM_ROBDEF], "ex.geom.Vec")["$defs"].keys() == {"ex.geom.Vec"}


def test_generator_reads_crlf_and_comments():
    """Line endings, comments, documentation comments and modifiers do not change the schema."""
    plain = robdef_schema.generate([APP_ROBDEF, GEOM_ROBDEF, UNITS_ROBDEF], "ex.app.S")
    noisy = APP_ROBDEF.replace("struct S\n", "## The structure\n# a comment\nstruct S\n    # inside\n").replace(
        "field V v\n", "field V\tv [readonly]\n"
    )
    assert noisy != APP_ROBDEF
    assert robdef_schema.generate([noisy.replace("\n", "\r\n"), GEOM_ROBDEF, UNITS_ROBDEF], "ex.app.S") == plain


def test_generated_unknown_varvalue_types():
    """A varvalue of a type that the service definition does not define is accepted, or rejected by a strict schema."""
    robdef = (GENERATED / "experimental.json_example.robdef").read_text(encoding="utf-8")
    registry = Registry().with_resource(SCHEMA_URI, Resource.from_contents(SCHEMA))

    def errors(schema, type_text, value):
        document = copy.deepcopy(READING)
        document["$value"]["extra"] = {"$type": type_text, "$value": value}
        return list(Draft202012Validator(schema, registry=registry).iter_errors(document))

    lenient = robdef_schema.generate([robdef], "experimental.json_example.Reading")
    assert lenient == robdef_schema.generate([robdef], "experimental.json_example.Reading", "accept")
    strict = robdef_schema.generate([robdef], "experimental.json_example.Reading", "reject")
    Draft202012Validator.check_schema(strict)
    assert set(_referenced_definitions(strict)) <= PUBLIC_DEFINITIONS
    for unknown in ("experimental.json_example.Nope", "experimental.json_example.Nope[]", "experimental.json_example.Nope{list}"):
        assert not errors(lenient, unknown, None)
        assert errors(strict, unknown, None)
    # Both check the types that the service definition defines, and neither checks those of another
    for schema in (lenient, strict):
        assert not errors(schema, "experimental.json_example.Point", {"x": 0, "y": 0})
        assert errors(schema, "experimental.json_example.Point", {"x": 0})
        assert not errors(schema, "other.service.Thing", {"a": 1})
        assert not errors(schema, "experimental.json_example2.Thing", {"a": 1})
        assert not errors(schema, "experimental.json_example.sub.Thing", {"a": 1})
    with pytest.raises(robdef_schema.SchemaError):
        robdef_schema.generate([robdef], "experimental.json_example.Reading", "warn")


INVALID_TYPES = [
    "double[0]", "double[03]", "double[-]", "double[3-,]", "double[2,3,]", "double[1,2-]", "string[3]", "varvalue[]",
    "varvalue", "void", "Reading", "double{list}x", "double\n", "experimental.json_example.Reading[]",
    "experimental.json_example.Mode[3]", "experimental.json_example.Nope",
]  # fmt: skip


@pytest.mark.parametrize("type_text", INVALID_TYPES)
def test_generator_rejects_type(type_text):
    robdef = (GENERATED / "experimental.json_example.robdef").read_text(encoding="utf-8")
    with pytest.raises(robdef_schema.SchemaError):
        robdef_schema.generate([robdef], type_text)


INVALID_ROBDEFS = [
    "",
    "struct S\n    field double a\nend\n",
    "service a.b\nstruct S\n    field double\nend\n",
    "service a.b\nusing\nstruct S\n    field double a\nend\n",
    "service a.b\nstruct\n    field double a\nend\n",
]


@pytest.mark.parametrize("robdef", INVALID_ROBDEFS)
def test_generator_rejects_robdef(robdef):
    with pytest.raises(robdef_schema.SchemaError):
        robdef_schema.generate([robdef], "a.b.S")


def test_generator_joins_continued_lines():
    """A backslash at the end of a line joins it to the next, with nothing put in between."""
    robdef = "service a.b\nenum E\n    x = 0, \\\n    y\nend\nstruct S\n    field dou\\\nble a\n    field E e\nend\n"
    schema = robdef_schema.generate([robdef], "a.b.S")
    assert schema["$defs"]["a.b.S"]["required"] == ["a", "e"]
    assert schema["$defs"]["a.b.S"]["properties"]["e"]["anyOf"][0] == {"$ref": "#/$defs/a.b.E"}


# ---------------------------------------------------------------------------
# The test service definitions of the reference implementation
# ---------------------------------------------------------------------------

RR_DIR = os.environ.get("ROBOTRACONTEUR_DIR")


@pytest.mark.skipif(RR_DIR is None, reason="ROBOTRACONTEUR_DIR not set")
def test_robotraconteur_test_types():
    """Every value type of the test service definitions can be given a schema."""
    paths = sorted((Path(RR_DIR) / "test" / "robdef").glob("*.robdef"))
    assert paths, f"no .robdef files under {RR_DIR}/test/robdef"
    texts = [p.read_text(encoding="utf-8") for p in paths]
    names = robdef_schema.Types(texts).names()
    assert len(names) >= 15
    for name in names:
        for suffix in ("", "{list}", "{int32}", "{string}"):
            schema = robdef_schema.generate(texts, name + suffix)
            Draft202012Validator.check_schema(schema)
            assert set(_referenced_definitions(schema)) <= PUBLIC_DEFINITIONS


STANDARD_DIR = os.environ.get("RR_STANDARD_ROBDEF_DIR")


@pytest.mark.skipif(STANDARD_DIR is None, reason="RR_STANDARD_ROBDEF_DIR not set")
def test_standard_robdef_types():
    """Every value type of the standard service definitions can be given a schema."""
    paths = sorted(Path(STANDARD_DIR).rglob("*.robdef"))
    assert paths, f"no .robdef files under {STANDARD_DIR}"
    texts = [p.read_text(encoding="utf-8") for p in paths]
    names = robdef_schema.Types(texts).names()
    assert len(names) >= 300
    checked_services = set()
    for name in names:
        schema = robdef_schema.generate(texts, name)
        assert set(_referenced_definitions(schema)) <= PUBLIC_DEFINITIONS
        # A schema with a varvalue holds every type of its service definition and
        # imports, and is slow to check: check one of them for each service definition
        service = name.rpartition(".")[0]
        if "varvalue" in schema.get("$defs", {}):
            if service in checked_services:
                continue
            checked_services.add(service)
        Draft202012Validator.check_schema(schema)
