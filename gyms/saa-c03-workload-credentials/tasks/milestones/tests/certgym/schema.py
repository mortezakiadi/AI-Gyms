"""A tiny, dependency-free subset of JSON Schema.

Supported keywords: type, enum, required, properties, additionalProperties,
items, minItems, minLength, pattern. That is enough for gym data and
submission shapes, and it keeps the runtime free of third-party packages.
"""

import re

_TYPES = {
    "object": dict,
    "array": list,
    "string": str,
    "boolean": bool,
    "integer": int,
    "number": (int, float),
}


def validate(value, schema, path="$"):
    """Return a list of human-readable errors. An empty list means valid."""
    expected = schema.get("type")
    if expected:
        python_type = _TYPES[expected]
        is_bool = isinstance(value, bool)
        if not isinstance(value, python_type) or (expected in ("integer", "number") and is_bool):
            return [f"{path}: expected {expected}"]
    errors = []
    if "enum" in schema and value not in schema["enum"]:
        errors.append(f"{path}: must be one of {schema['enum']}")
    if expected == "string":
        if len(value) < schema.get("minLength", 0):
            errors.append(f"{path}: must have at least {schema['minLength']} characters")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            errors.append(f"{path}: does not match {schema['pattern']}")
    if expected == "array":
        if len(value) < schema.get("minItems", 0):
            errors.append(f"{path}: needs at least {schema['minItems']} items")
        if "items" in schema:
            for index, item in enumerate(value):
                errors.extend(validate(item, schema["items"], f"{path}[{index}]"))
    if expected == "object":
        for key in schema.get("required", []):
            if key not in value:
                errors.append(f"{path}.{key}: is required")
        properties = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, item in value.items():
            if key in properties:
                errors.extend(validate(item, properties[key], f"{path}.{key}"))
            elif extra is False:
                errors.append(f"{path}.{key}: is not allowed")
            elif isinstance(extra, dict):
                errors.extend(validate(item, extra, f"{path}.{key}"))
    return errors
