#!/usr/bin/env python3
"""Generate a JSON Schema for the documents of a Robot Raconteur type.

This is a reference implementation of the rules of "Generated Schemas" in
draft/json_encoding.md. Given service definitions and a type, it writes a
schema that refers to the definitions of draft/robotraconteur.schema.json and
checks every value against its type. A varvalue is checked where its type is
a named type of the service definition of the document's type, or of one that
it imports, including arrays and containers of that type. Where the type of
the document has no named type, such as "varvalue{list}", every service
definition given is used. A varvalue of a type from any other service
definition, or of a name that the service definitions given do not define, is
checked only as far as the schema of the standard checks it. With
--unknown-types reject, such a name is rejected instead.

    robdef_schema.py --type experimental.json_example.Reading --unknown-types reject a.robdef

    robdef_schema.py --type experimental.json_example.Reading a.robdef b.robdef

The type is a type string, such as "double[3]" or "com.example.Pose{list}".

The reader of service definitions here is a small one: it reads the value
types, which are enums, structures, pods and namedarrays, and skips
everything else. It does not verify service definitions.
"""

import argparse
import json
import re
import sys
from pathlib import Path

BASE_URI = "https://robotraconteur.com/schemas/json/1.0/robotraconteur.schema.json"

NUMBERS = (
    "double single int8 uint8 int16 uint16 int32 uint32 int64 uint64 cdouble csingle bool".split()
)
PRIMITIVES = NUMBERS + ["string", "varvalue"]

# A VALUE_TYPE of the service definition grammar. Used with fullmatch().
_TYPE_RE = re.compile(
    r"([a-zA-Z][a-zA-Z0-9_.]*)"
    r"(?:\[((?:[1-9][0-9]*[-,]?|\*|[1-9][0-9]*(?:,[1-9][0-9]*)+)?)\])?"
    r"(?:\{(list|int32|string)\})?"
)

# The "$type" of an array and of a multidimensional array, after the name of the element type
_ARRAY_SUFFIX = r"\[[0-9]*-?\]"
_MULTIDIM_SUFFIX = r"\[(?:\*|[0-9]+,[0-9,]*)\]"


class SchemaError(Exception):
    pass


# ---------------------------------------------------------------------------
# Service definitions
# ---------------------------------------------------------------------------


class ServiceDef:
    def __init__(self, name):
        self.name = name
        self.imports = []
        self.using = {}  # local name -> qualified name
        self.types = {}  # local name -> (kind, fields or enum names)


def _statements(text):
    """The statements of a service definition: comments removed, continued lines joined."""
    out = []
    pending = None
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if pending is None and line.strip().startswith("#"):
            continue
        if pending is not None:
            # The backslash and the line ending are removed, and nothing is put in their place
            line = pending + line
            pending = None
        if line.endswith("\\"):
            pending = line[:-1]
            continue
        if line.strip():
            out.append(line.strip())
    return out


def parse_robdef(text):
    try:
        return _parse_robdef(text)
    except IndexError:
        raise SchemaError("a statement of a service definition is incomplete") from None


def _parse_robdef(text):
    lines = _statements(text)
    if not lines or lines[0].split()[0] != "service" or len(lines[0].split()) != 2:
        raise SchemaError("a service definition must start with a service statement")
    d = ServiceDef(lines[0].split()[1])
    block = None  # (kind, name, items)
    for line in lines[1:]:
        words = line.split()
        key = words[0]
        if block is None:
            if key == "import":
                d.imports.append(words[1])
            elif key == "using":
                qualified = words[1]
                d.using[words[3] if len(words) == 4 else qualified.rsplit(".", 1)[1]] = qualified
            elif key in ("struct", "pod", "namedarray", "enum", "object"):
                block = (key, words[1], [])
            continue
        kind, name, items = block
        if key == "end":
            if kind != "object":
                d.types[name] = (kind, items)
            block = None
        elif kind == "enum":
            for part in line.split(","):
                if part.strip():
                    items.append(part.split("=")[0].strip())
        elif key == "field" and kind != "object":
            items.append((words[1], words[2]))
    return d


class Types:
    """The value types of a set of service definitions."""

    def __init__(self, texts):
        self.defs = {}
        for text in texts:
            d = parse_robdef(text)
            self.defs[d.name] = d

    def qualify(self, name, service):
        """The fully qualified name of a named type used in a service definition."""
        if "." in name:
            return name
        if service is None:
            raise SchemaError(f'type name "{name}" must be fully qualified')
        return self.defs[service].using.get(name, service + "." + name)

    def lookup(self, qualified):
        service, _, local = qualified.rpartition(".")
        try:
            return (service,) + self.defs[service].types[local]
        except KeyError:
            raise SchemaError(f'unknown type "{qualified}"') from None

    def names(self, services=None):
        return [s + "." + n for s, d in sorted(self.defs.items()) if services is None or s in services for n in d.types]

    def scope(self, service):
        """A service definition and those it imports, directly or not."""
        found = []
        todo = [service]
        while todo:
            name = todo.pop()
            if name in self.defs and name not in found:
                found.append(name)
                todo.extend(self.defs[name].imports)
        return found


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------


class Type:
    """A parsed type. `array` is None, "array" or "multidim"."""

    def __init__(self, text, types, service=None):
        m = _TYPE_RE.fullmatch(text)
        if not m:
            raise SchemaError(f'invalid type "{text}"')
        base, dims, self.container = m.groups()
        self.base = base if base in PRIMITIVES else types.qualify(base, service)
        self.kind = base if base in ("string", "varvalue") else "number"
        if base not in PRIMITIVES:
            self.kind = types.lookup(self.base)[1]
        self.array = None
        self.length = None  # fixed or maximum length of an array
        self.fixed = False
        self.dims = None  # fixed dimensions of a multidimensional array
        self.suffix = "" if dims is None else "[" + dims + "]"
        if dims is None:
            pass
        elif dims == "*" or "," in dims:
            self.array = "multidim"
            if dims != "*":
                self.dims = [int(n) for n in dims.split(",") if n]
        else:
            self.array = "array"
            if dims:
                self.fixed = not dims.endswith("-")
                self.length = int(dims.rstrip("-"))
        if self.array and self.kind in ("string", "varvalue", "struct", "enum"):
            raise SchemaError(f'invalid type "{text}": {self.kind} types cannot be arrays')

    def text(self, container=True):
        return self.base + self.suffix + ("{" + self.container + "}" if container and self.container else "")

    def element_array(self):
        """The type of the `array` of a multidimensional array."""
        return self.base + "[]"


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


def _base(name):
    return {"$ref": BASE_URI + "#/$defs/" + name}


def _pattern(name):
    """A regular expression that matches a type or service definition name."""
    return name.replace(".", r"\.")


# Every schema object that uses a keyword for one JSON type, such as "properties",
# "items" or "pattern", also states that type, so that validators with a strict
# mode, such as Ajv, accept the schema. Lists and maps may be null, so their
# items are checked in an "anyOf" with null.


def _string_pattern(regex):
    return {"type": "string", "pattern": regex}


def _list_of(item):
    return {"anyOf": [{"type": "null"}, {"type": "array", "items": item}]}


def _map_of(item):
    return {"anyOf": [{"type": "null"}, {"type": "object", "additionalProperties": item}]}


class Generator:
    def __init__(self, types, unknown_types="accept"):
        if unknown_types not in ("accept", "reject"):
            raise SchemaError('unknown_types must be "accept" or "reject"')
        self.types = types
        self.unknown_types = unknown_types
        self.defs = {}
        self.services = []  # the service definitions whose types a varvalue is checked for

    # A value in a place where it may be an envelope

    def value(self, t, service=None, context=None):
        if isinstance(t, str):
            t = Type(t, self.types, service)
        if t.kind == "varvalue" and not t.container:
            return self._varvalue()
        plain = self.plain(t, context)
        b64 = self._has_base64(t)
        if context == "pod" and t.dims is not None and t.kind != "pod":
            b64 = True  # the flattened array of a fixed size multidimensional field
        if context == "namedarray":
            b64 = False  # a namedarray is written in base64 as a whole, not field by field
        type_test = {"const": t.text()}
        if t.array == "array" and not t.container:
            # The "$type" of an array may state any length: the value is checked against the declared type
            type_test = _string_pattern("^" + _pattern(t.base) + _ARRAY_SUFFIX + "$")
        return self._either(plain, type_test, b64)

    @staticmethod
    def _either(plain, type_test, b64):
        if isinstance(type_test, str):
            type_test = {"const": type_test}
        envelope = dict(_base("envelope" if b64 else "valueEnvelope"), type="object")
        envelope["properties"] = {"$type": type_test, "$value": plain}
        return {"anyOf": [plain, envelope]}

    @staticmethod
    def _has_base64(t):
        if t.container or t.array == "multidim":
            return False
        return t.kind in ("number", "namedarray")

    # The plain form of a type

    def plain(self, t, context=None):
        if t.container:
            item = self.value(Type(t.text(container=False), self.types))
            if t.container == "list":
                return dict(_base("list"), **_list_of(item))
            name = "mapInt32" if t.container == "int32" else "mapString"
            return dict(_base(name), **_map_of(item))
        element = self._element(t)
        if t.array is None:
            return element
        if t.array == "array":
            return self._array(element, t)
        inner = {"type": "array", "items": element}
        # The array may be in an envelope, with base64 for numbers and namedarrays
        array = self._either(inner, t.element_array(), t.kind != "pod")
        schema = dict(_base("multidimarray"), type="object")
        schema["properties"] = {"array": array}
        if t.dims is None:
            return schema
        count = 1
        for n in t.dims:
            count *= n
        inner.update(minItems=count, maxItems=count)
        schema["properties"]["dims"] = {"const": t.dims}
        if context == "pod":
            # A fixed size multidimensional field of a pod may be the flattened array alone.
            # Fields of a namedarray cannot be multidimensional.
            return {"anyOf": [schema, inner]}
        return schema

    @staticmethod
    def _array(element, t):
        schema = dict(_base("array"), type="array", items=element)
        if t.length is not None:
            if t.fixed:
                schema["minItems"] = t.length
            schema["maxItems"] = t.length
        return schema

    def _element(self, t):
        if t.kind in ("number", "string"):
            return _base(t.base)
        if t.kind == "varvalue":
            return self._varvalue()
        self._define(t.base)
        return {"$ref": "#/$defs/" + t.base}

    def _define(self, qualified):
        if qualified in self.defs:
            return
        service, kind, items = self.types.lookup(qualified)
        if kind == "enum":
            self.defs[qualified] = _base("enumValue")
            return
        schema = self.defs[qualified] = dict(_base("structure" if kind == "struct" else kind))
        schema["type"] = ["object", "null"] if kind == "struct" else "object"
        context = None if kind == "struct" else kind
        schema["properties"] = {name: self.value(ft, service, context) for ft, name in items}
        schema["required"] = [name for _, name in items]

    def _varvalue(self):
        """A varvalue, with its value checked where its type is a named type."""
        ref = {"$ref": "#/$defs/varvalue"}
        if "varvalue" in self.defs:
            return ref
        schema = self.defs["varvalue"] = dict(_base("varvalue"), type=["object", "null"])
        rules = schema["allOf"] = []

        def rule(type_test, then):
            rules.append({"if": {"required": ["$type"], "properties": {"$type": type_test}}, "then": then})

        rule({"const": "varvalue{list}"}, {"properties": {"$value": _list_of(ref)}})
        rule({"const": "varvalue{int32}"}, {"properties": {"$value": _map_of(ref)}})
        rule({"const": "varvalue{string}"}, {"properties": {"$value": _map_of(ref)}})
        for service in self.services:
            names = self.types.names([service])
            if self.unknown_types == "reject":
                # A type of this service definition must be one that it defines
                known = "|".join(_pattern(n) for n in names)
                rule(
                    _string_pattern("^" + _pattern(service) + r"\.[a-zA-Z0-9_]+(?:\[|\{|$)"),
                    {"properties": {"$type": _string_pattern("^(?:" + known + r")(?:\[|\{|$)") if names else False}},
                )
            # Otherwise a type that the service definition does not define, such as one that a
            # newer version of it adds, has no rule here, and is accepted without being checked
            for name in names:
                self._varvalue_rules(name, rule)
        return ref

    def _varvalue_rules(self, name, rule):
        """The rules for a varvalue whose type is a named type, or an array or container of it."""
        kind = self.types.lookup(name)[1]
        self._define(name)
        element = {"$ref": "#/$defs/" + name}
        # The forms of the type: the end of its "$type", its plain form, and whether it has a base64 form
        forms = [("", element, kind == "namedarray")]
        if kind in ("pod", "namedarray"):
            array = {"type": "array", "items": element}
            multidim = dict(_base("multidimarray"), type="object")
            multidim["properties"] = {"array": self._either(array, name + "[]", kind != "pod")}
            forms.append((_ARRAY_SUFFIX, array, kind == "namedarray"))
            forms.append((_MULTIDIM_SUFFIX, multidim, False))
        else:
            # Structures and enums cannot be arrays
            rule(_string_pattern("^" + _pattern(name) + r"\["), {"properties": {"$type": False}})
        for suffix, plain, b64 in forms:
            type_pattern = "^" + _pattern(name) + suffix
            then = {"properties": {"$value": plain}}
            if not b64:
                then["required"] = ["$value"]
            rule(_string_pattern(type_pattern + "$"), then)
            # The items of a list or map may be envelopes
            envelope = dict(_base("envelope" if b64 else "valueEnvelope"), type="object")
            envelope["properties"] = {"$type": _string_pattern(type_pattern + "$"), "$value": plain}
            item = {"anyOf": [plain, envelope]}
            rule(_string_pattern(type_pattern + r"\{list\}$"), {"properties": {"$value": _list_of(item)}})
            rule(
                _string_pattern(type_pattern + r"\{(?:int32|string)\}$"),
                {"properties": {"$value": _map_of(item)}},
            )

    # The schema of a document

    def document(self, type_text):
        t = Type(type_text, self.types)
        if t.kind == "varvalue" and not t.container:
            raise SchemaError('"varvalue" is not a concrete type')
        if "." in t.base:
            self.services = self.types.scope(t.base.rpartition(".")[0])
        else:
            self.services = sorted(self.types.defs)
        schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": t.text(),
            "description": "Robot Raconteur JSON documents of type " + t.text() + ".",
            "$ref": BASE_URI,
            "type": "object",
        }
        if not self._has_base64(t):
            schema["required"] = ["$value"]
        schema["properties"] = {"$type": {"const": t.text()}, "$value": self.plain(t)}
        if self.defs:
            schema["$defs"] = {k: self.defs[k] for k in sorted(self.defs)}
        return schema


def generate(robdef_texts, type_text, unknown_types="accept"):
    """The schema for documents of a type, given the texts of the service definitions it uses.

    `unknown_types` says what the schema does with a varvalue whose type is a name that a
    service definition it checks does not define: "accept" it without checking its value,
    or "reject" it.
    """
    return Generator(Types(robdef_texts), unknown_types).document(type_text)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--type", required=True, help="the type of the documents, as a type string")
    parser.add_argument("--output", "-o", help="the file to write, instead of standard output")
    parser.add_argument(
        "--unknown-types",
        choices=("accept", "reject"),
        default="accept",
        help="what the schema does with a varvalue whose type is a name that its service definition "
        "does not define: accept it without checking its value (the default), or reject it",
    )
    parser.add_argument("robdef", nargs="+", help="service definition files")
    args = parser.parse_args(argv)
    try:
        schema = generate([Path(p).read_text(encoding="utf-8") for p in args.robdef], args.type, args.unknown_types)
    except (SchemaError, OSError) as e:
        print("error: " + str(e), file=sys.stderr)
        return 1
    text = json.dumps(schema, indent=4) + "\n"
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
