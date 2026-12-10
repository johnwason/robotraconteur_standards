#!/usr/bin/env python3
"""Generate a JSON Schema for the documents of a Robot Raconteur type.

This is a reference implementation of the rules of "Generated Schemas" in
draft/json_encoding.md. Given service definitions and a type, it writes a
schema that refers to the definitions of draft/robotraconteur.schema.json and
checks every value against its type. A varvalue is checked where its type is
a named type of the service definition of the document's type, or of one that
it imports.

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

_TYPE_RE = re.compile(r"^([a-zA-Z][a-zA-Z0-9_.]*)(?:\[([0-9,*-]*)\])?(?:\{(list|int32|string)\})?$")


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
            line = pending + " " + line
            pending = None
        if line.endswith("\\"):
            pending = line[:-1]
            continue
        if line.strip():
            out.append(line.strip())
    return out


def parse_robdef(text):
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
        m = _TYPE_RE.match(text)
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


class Generator:
    def __init__(self, types):
        self.types = types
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
            b64 = False  # a namedarray is written in base64 as a whole
        return self._either(plain, t.text(), b64)

    @staticmethod
    def _either(plain, type_text, b64):
        envelope = dict(_base("envelope" if b64 else "valueEnvelope"))
        envelope["properties"] = {"$type": {"const": type_text}, "$value": plain}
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
                return dict(_base("list"), items=item)
            name = "mapInt32" if t.container == "int32" else "mapString"
            return dict(_base(name), additionalProperties=item)
        element = self._element(t)
        if t.array is None:
            return element
        if t.array == "array":
            return self._array(element, t)
        inner = {"type": "array", "items": element}
        # The array may be in an envelope, with base64 for numbers and namedarrays
        array = self._either(inner, t.element_array(), t.kind != "pod")
        schema = dict(_base("multidimarray"))
        schema["properties"] = {"array": array}
        if t.dims is None:
            return schema
        count = 1
        for n in t.dims:
            count *= n
        inner.update(minItems=count, maxItems=count)
        schema["properties"]["dims"] = {"const": t.dims}
        if context in ("pod", "namedarray"):
            # A fixed size multidimensional field may be the flattened array alone
            return {"anyOf": [schema, inner]}
        return schema

    @staticmethod
    def _array(element, t):
        schema = dict(_base("array"), items=element)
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
            self.defs[qualified] = {
                "anyOf": [{"enum": list(items)}, _base("int32"), dict(_base("enumValue"), type="object")]
            }
            return
        schema = self.defs[qualified] = dict(_base("structure" if kind == "struct" else kind))
        context = None if kind == "struct" else kind
        schema["properties"] = {name: self.value(ft, service, context) for ft, name in items}
        schema["required"] = [name for _, name in items]

    def _varvalue(self):
        """A varvalue, with its value checked where its type is a named type."""
        ref = {"$ref": "#/$defs/varvalue"}
        if "varvalue" in self.defs:
            return ref
        schema = self.defs["varvalue"] = dict(_base("varvalue"))
        rules = schema["allOf"] = []

        def rule(type_text, value):
            rules.append(
                {
                    "if": {"required": ["$type"], "properties": {"$type": {"const": type_text}}},
                    "then": {"properties": {"$value": value}},
                }
            )

        rule("varvalue{list}", {"items": ref})
        rule("varvalue{int32}", {"additionalProperties": ref})
        rule("varvalue{string}", {"additionalProperties": ref})
        for name in self.types.names(self.services):
            arrays = self.types.lookup(name)[1] in ("pod", "namedarray")
            for text in [name] + ([name + "[]", name + "[*]"] if arrays else []):
                rule(text, self.plain(Type(text, self.types)))
        return ref

    # The schema of a document

    def document(self, type_text):
        t = Type(type_text, self.types)
        if t.kind == "varvalue" and not t.container:
            raise SchemaError('"varvalue" is not a concrete type')
        if "." in t.base:
            self.services = self.types.scope(t.base.rpartition(".")[0])
        schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": t.text(),
            "description": "Robot Raconteur JSON documents of type " + t.text() + ".",
            "$ref": BASE_URI,
        }
        if not self._has_base64(t):
            schema["required"] = ["$value"]
        schema["properties"] = {"$type": {"const": t.text()}, "$value": self.plain(t)}
        if self.defs:
            schema["$defs"] = {k: self.defs[k] for k in sorted(self.defs)}
        return schema


def generate(robdef_texts, type_text):
    """The schema for documents of a type, given the texts of the service definitions it uses."""
    return Generator(Types(robdef_texts)).document(type_text)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--type", required=True, help="the type of the documents, as a type string")
    parser.add_argument("--output", "-o", help="the file to write, instead of standard output")
    parser.add_argument("robdef", nargs="+", help="service definition files")
    args = parser.parse_args(argv)
    try:
        schema = generate([Path(p).read_text(encoding="utf-8") for p in args.robdef], args.type)
    except SchemaError as e:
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
