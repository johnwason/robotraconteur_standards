"""Generate draft/robotraconteur.schema.json from its Jinja2 template.

The base schema repeats the same rules for every numeric type, so it is kept
as a template, schema/base/robotraconteur.schema.json.j2, and this script
renders it. Edit the template, not the generated file, then run:

    python schema/gen_base_schema.py            # write the schema
    python schema/gen_base_schema.py --check    # fail if it is out of date

The output is checked to be valid JSON before it is written.
"""

import argparse
import difflib
import json
import sys
from pathlib import Path

import jinja2

HERE = Path(__file__).resolve().parent
TEMPLATE_DIR = HERE / "base"
TEMPLATE_NAME = "robotraconteur.schema.json.j2"
OUTPUT = HERE.parent / "draft" / "robotraconteur.schema.json"

# The types that "typedValue" checks from the name of the type, other than
# string, in the order they appear in the schema. Each is a number type or
# bool, and has an array, a multidimensional array, and list and map forms.
NUMERIC_TYPES = ["double", "single", "int8", "uint8", "int16", "uint16", "int32", "uint32",
                 "int64", "uint64", "cdouble", "csingle", "bool"]

# The numeric element type codes of message elements, as in message_v4.md.
ELEMENT_TYPE_CODES = {"double": 1, "single": 2, "int8": 3, "uint8": 4, "int16": 5, "uint16": 6,
                      "int32": 7, "uint32": 8, "int64": 9, "uint64": 10, "cdouble": 12,
                      "csingle": 13, "bool": 14}

# Regular expression fragments for the suffixes of a type string. These are
# loose on purpose: "typeString" checks the exact grammar, and these only
# choose which form "$value" is checked against.
REGEX = {
    # A one dimensional array: "[]", "[3]" or "[3-]"
    "array": r"\[[0-9]*-?\]",
    # A multidimensional array: "[*]", "[3,]" or "[2,3]"
    "multidim": r"\[(?:\*|[0-9]+,[0-9,]*)\]",
    "list": r"\{list\}",
    "map": r"\{(?:int32|string)\}",
    # The end of the name of a type: what may follow the name of the type
    # that a type string starts with
    "name_end": r"(?:\[|\{|$)",
}


def _json(value):
    """A JSON literal for a value in the template.

    Characters that are invisible or that some tools treat as line breaks are
    escaped, and other characters are kept as they are.
    """
    text = json.dumps(value, ensure_ascii=False)
    out = []
    for ch in text:
        if ch in "\u0085  " or "\u007f" <= ch <= "\u009f":
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    return "".join(out)


def render():
    env = jinja2.Environment(
        loader=jinja2.FileSystemLoader(TEMPLATE_DIR),
        undefined=jinja2.StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
        autoescape=False,
    )
    env.filters["json"] = _json
    text = env.get_template(TEMPLATE_NAME).render(
        numeric_types=NUMERIC_TYPES,
        element_type_codes=ELEMENT_TYPE_CODES,
        re=REGEX,
    )
    try:
        json.loads(text)
    except json.JSONDecodeError as e:
        lines = text.splitlines()
        context = "\n".join(lines[max(0, e.lineno - 3):e.lineno + 2])
        raise SystemExit(f"rendered schema is not valid JSON: {e}\n{context}")
    return text


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true",
                        help="do not write; exit with an error if the schema is not up to date")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="the file to write or check")
    args = parser.parse_args(argv)

    text = render()
    if args.check:
        current = args.output.read_text(encoding="utf-8") if args.output.exists() else ""
        if current != text:
            diff = difflib.unified_diff(current.splitlines(), text.splitlines(),
                                        str(args.output), "rendered", lineterm="", n=1)
            sys.stdout.write("\n".join(list(diff)[:60]) + "\n")
            print(f"{args.output} is out of date: run python schema/gen_base_schema.py", file=sys.stderr)
            return 1
        return 0
    args.output.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
