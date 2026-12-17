"""Vet the reviewed policy and check its public, typed and data projections."""

import argparse
import json
import runpy
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATE = runpy.run_path(str(ROOT.parent / "template/scripts/project.py"))


def annotation(schema):
    """Translate the supported OpenAPI subset; refuse unknown constraints."""
    item = {key: value for key, value in schema.items() if key != "description"}
    if set(item) == {"$ref"}:
        ref = item["$ref"]
        if not ref.startswith("#/components/schemas/"):
            raise ValueError(f"Foreign reference: {ref}")
        return ref.rsplit("/", 1)[1]
    kind = item.pop("type", None)
    if kind not in {"array", "string", "integer", "boolean"}:
        raise ValueError(f"Unsupported type: {schema}")
    if kind == "array":
        sub = item.pop("items")
        if item:
            raise ValueError(f"Unsupported array constraint: {schema}")
        return f"list[{annotation(sub)}]"
    base = {"string": "str", "integer": "int", "boolean": "bool"}[kind]
    metadata = []
    if "enum" in item:
        values = item.pop("enum")
        expected = {"string": str, "integer": int, "boolean": bool}[kind]
        if not values or any(type(value) is not expected for value in values):
            raise ValueError(f"Unsupported enum: {schema}")
        base = "Literal[" + ", ".join(repr(value) for value in values) + "]"
        # Python's True == 1 must not admit a boolean as a numeric status.
        if kind == "integer":
            metadata.append("BeforeValidator(_strict_int)")
    fields = []
    if "minimum" in item:
        value = item.pop("minimum")
        fields.append(f"{'gt' if item.pop('exclusiveMinimum', False) else 'ge'}={value!r}")
    if "maximum" in item:
        value = item.pop("maximum")
        fields.append(f"{'lt' if item.pop('exclusiveMaximum', False) else 'le'}={value!r}")
    if "pattern" in item:
        fields.append(f"pattern={item.pop('pattern')!r}")
    if fields:
        metadata.append("Field(" + ", ".join(fields) + ")")
    if "allOf" in item:
        for clause in item.pop("allOf"):
            if set(clause) == {"pattern"}:
                metadata.append(f"Field(pattern={clause['pattern']!r})")
            elif set(clause) == {"not"} and set(clause["not"]) == {"pattern"}:
                metadata.append(f"AfterValidator(_not_regex({clause['not']['pattern']!r}))")
            else:
                raise ValueError(f"Unsupported conjunction: {clause}")
    if item:
        raise ValueError(f"Unsupported scalar constraint: {item}")
    if metadata:
        return "Annotated[" + base + ", " + ", ".join(metadata) + "]"
    return base


def python_types(schemas):
    lines = [
        '"""Generated from pilot_ci CUE. CUE semantic validation remains authoritative."""',
        "from __future__ import annotations",
        "",
        "import re",
        "from typing import Annotated, Literal",
        "from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field",
        "",
        "",
        "def _strict_int(value):",
        "    if type(value) is not int:",
        '        raise ValueError("integer required")',
        "    return value",
        "",
        "",
        "def _not_regex(pattern):",
        "    def check(value):",
        "        if re.search(pattern, value):",
        '            raise ValueError("forbidden token")',
        "        return value",
        "    return check",
        "",
        "",
        "class Wire(BaseModel):",
        '    model_config = ConfigDict(strict=True, extra="forbid")',
    ]
    objects = {}
    for name, schema in schemas.items():
        if "$ref" in schema:
            continue
        if schema.get("type") == "object":
            objects[name] = schema
        else:
            lines.extend(["", "", f"{name} = {annotation(schema)}"])
    for name, schema in objects.items():
        if set(schema) - {"description", "properties", "required", "type"}:
            raise ValueError(f"Unsupported object: {name}")
        fields = schema["properties"]
        if set(fields) != set(schema["required"]):
            raise ValueError(f"Optional record field not supported: {name}")
        lines.extend(["", "", f"class {name}(Wire):"])
        for key, value in fields.items():
            lines.append(f"    {key}: {annotation(value)}")
    lines.extend(["", ""])
    for name in objects:
        lines.append(f"{name}.model_rebuild()")
    code = "\n".join(lines) + "\n"
    compile(code, "generated.py", "exec")
    return code


def project(write=False):
    cue = TEMPLATE["cue"]
    cue("vet", "-c", "./modules", cwd=ROOT)
    TEMPLATE["project"](ROOT, write)
    cue("vet", "-c", "./...", cwd=ROOT)
    schemas = json.loads(cue(
        "def", "./modules", "-e",
        "{#Input: #Review, #Output: #Verdict, #Selected: #Profile, #Consistency: #EvidenceResult, #Identity: #Request, "
        "#AdapterRequest: #TrustRequest, #AdapterPlan: #TrustPlan, #AdapterResolution: #TrustResolution}",
        "--out", "openapi", cwd=ROOT,
    ))["components"]["schemas"]
    TEMPLATE["emit"](ROOT / "generated.py", python_types(schemas), write)
    for symbol, filename in [("profiles", "profiles.json"), ("tools", "tools.json"), ("fixture", "fixture.json")]:
        value = json.loads(cue("export", ".", "-e", symbol, cwd=ROOT))
        TEMPLATE["emit"](ROOT / filename, json.dumps(value, indent=2, sort_keys=True) + "\n", write)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    project(parser.parse_args().write)
