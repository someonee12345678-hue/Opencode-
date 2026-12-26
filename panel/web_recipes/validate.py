"""Recipe validator (spec section 9 step 1).

Validates a recipe folder: meta.json against the bundled JSON Schema,
expect.json against the bundled schema, presence of the required files,
and the owner's rules baked in:

- terms must be checked and must allow automation,
- no cookies/tokens/secrets anywhere in the recipe files,
- a legal recipe is refused on any DeepSeek lane.
"""

import json
import re
import sys
from pathlib import Path

SCHEMA_DIR = Path(__file__).with_name("schema")

_REQUIRED_FILES = ("recipe.arazzo.yaml", "api.openapi.yaml", "expect.json", "meta.json")
_DEEPSEEK = re.compile(r"(?i)deepseek")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class RecipeInvalid(ValueError):
    """The recipe folder fails validation; the message says which check."""


def _load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RecipeInvalid("unreadable %s: %s" % (path.name, exc)) from exc


def _check_type(value, schema, path="root"):
    """Small JSON-Schema subset: type, enum, required, properties,
    additionalProperties, items, minimum/maximum, minLength, pattern."""
    if "$ref" in schema:
        return  # self-reference cycles are resolved by the caller's structure
    if "enum" in schema and value not in schema["enum"]:
        raise RecipeInvalid("%s: %r not in %r" % (path, value, schema["enum"]))
    expected = schema.get("type")
    if isinstance(expected, list):
        if not any(_matches_type(value, t) for t in expected):
            raise RecipeInvalid("%s: wrong type %s" % (path, type(value).__name__))
    elif expected is not None and not _matches_type(value, expected):
        raise RecipeInvalid("%s: wrong type %s" % (path, type(value).__name__))
    if isinstance(value, dict):
        for name in schema.get("required", []):
            if name not in value:
                raise RecipeInvalid("%s: missing %r" % (path, name))
        props = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for name, child in value.items():
            if name in props:
                _check_type(child, props[name], path + "." + name)
            elif additional is False:
                raise RecipeInvalid("%s: unexpected field %r" % (path, name))
            elif isinstance(additional, dict):
                _check_type(child, additional, path + "." + name)
    if isinstance(value, list) and "items" in schema:
        item_schema = schema["items"]
        if isinstance(item_schema, list):
            if len(value) != len(item_schema):
                raise RecipeInvalid("%s: tuple length mismatch" % path)
            for i, child in enumerate(value):
                _check_type(child, item_schema[i], "%s[%d]" % (path, i))
        else:
            for i, child in enumerate(value):
                _check_type(child, item_schema, "%s[%d]" % (path, i))
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            raise RecipeInvalid("%s: shorter than %d" % (path, schema["minLength"]))
        if "pattern" in schema and not re.search(schema["pattern"], value):
            raise RecipeInvalid("%s: does not match %r" % (path, schema["pattern"]))
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            raise RecipeInvalid("%s: below minimum" % path)
        if "maximum" in schema and value > schema["maximum"]:
            raise RecipeInvalid("%s: above maximum" % path)


def _matches_type(value, expected):
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "null":
        return value is None
    return True


def _no_secrets(recipe_dir):
    for path in sorted(recipe_dir.rglob("*")):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        _check_no_secret_values(path, text)


def _check_no_secret_values(path, text):
    lowered = text.lower()
    for marker in ("cookie:", "set-cookie:", "authorization: bearer ", "token=",
                   "apikey=", "api_key="):
        if marker in lowered:
            raise RecipeInvalid("%s: cookie/token value present (owner rule 4)"
                                % path.name)
    if re.search(r"(?i)['\"]?authorization['\"]?\s*:\s*['\"]?\w", text) \
            and path.name != "api.openapi.yaml":
        raise RecipeInvalid("%s: Authorization header value present" % path.name)


def validate_recipe(recipe_dir, *, lanes=None):
    """Validate one recipe folder.  Raises RecipeInvalid; returns meta dict.

    `lanes` limits the lanes to check the legal rule against; default is
    every lane listed in meta.json itself.
    """
    recipe_dir = Path(recipe_dir)
    if not recipe_dir.is_dir():
        raise RecipeInvalid("recipe folder not found: %s" % recipe_dir)
    for name in _REQUIRED_FILES:
        if not (recipe_dir / name).is_file():
            raise RecipeInvalid("missing %s" % name)
    meta = _load_json(recipe_dir / "meta.json")
    expect = _load_json(recipe_dir / "expect.json")
    _check_type(meta, json.loads((SCHEMA_DIR / "meta.schema.json").read_text()))
    _check_type(expect, json.loads((SCHEMA_DIR / "expect.schema.json").read_text()),
                path="expect")
    terms = meta["terms_checked"]
    if not _DATE.match(terms["date"]):
        raise RecipeInvalid("terms_checked.date must be YYYY-MM-DD")
    if not terms["allows_automation"]:
        raise RecipeInvalid("site terms do not allow automation (owner rule 2)")
    if meta["access"] == "signin":
        raise RecipeInvalid("sign-in recipes stay on the phone; not for the public repo")
    lanes = meta["lanes_allowed"] if lanes is None else lanes
    if meta["legal"] and any(_DEEPSEEK.search(lane or "") for lane in lanes):
        raise RecipeInvalid("legal recipe refused on a DeepSeek lane (owner rule 3)")
    _no_secrets(recipe_dir)
    return meta


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv:
        print("usage: python -m panel.web_recipes.validate RECIPE_DIR [...]",
              file=sys.stderr)
        return 2
    failed = 0
    for directory in argv:
        try:
            validate_recipe(directory)
            print("ok %s" % directory)
        except RecipeInvalid as exc:
            failed += 1
            print("invalid %s: %s" % (directory, exc), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
