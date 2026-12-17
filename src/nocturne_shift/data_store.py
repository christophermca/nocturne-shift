import os
import logging
import subprocess
from .handle_gvariant import from_gvariant, to_gvariant

log = logging.getLogger(__name__)
default_config_file = ".var/night-shift/data.json"


# The schemas nocturne-shift stores its data in, in order of preference:
# the Night Shift GNOME extension's, then nocturne-shift's own (for use
# without the extension). Looked up by ID, never by which file comes first,
# so a folder holding other apps' schemas too can't be mistaken for one.
SCHEMA_IDS = (
    "org.gnome.shell.extensions.night-shift",
    "com.github.christophermca.night-shift",
)
GSETTINGS_ENV = {**os.environ, "LC_ALL": "C.UTF-8"}

NO_SYSTEM_SCHEMAS = {
    **{k: v for k, v in GSETTINGS_ENV.items() if k != "GSETTINGS_SCHEMA_DIR"},
    "XDG_DATA_HOME": "/nonexistent",
    "XDG_DATA_DIRS": "/nonexistent",
}


def _gsettings(path: str, *args, env=GSETTINGS_ENV):

    try:
        result = subprocess.run(
            ["gsettings", "--schemadir", str(path), *args],
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=10,
        )
        return result
    except FileNotFoundError:
        raise LookupError(
            "gsettings not found (Debian/Ubuntu: install libglib2.0-bin)"
        ) from None
    except subprocess.TimeoutExpired:
        raise LookupError(f"gsettings {args[0]} timed out") from None


def _find_schema(schema_path, schema_ids=SCHEMA_IDS) -> str:
    """The ID of the first of `schema_ids` compiled in `schema_path`, else installed
    system-wide (e.g. /usr/share/glib-2.0/schemas). Raises LookupError."""
    for env in (NO_SYSTEM_SCHEMAS, GSETTINGS_ENV):
        result = _gsettings(schema_path, "list-schemas", env=env)
        if result.returncode != 0:  # no gschemas.compiled in the folder
            raise LookupError(
                f"no compiled schemas in {schema_path} ({result.stderr.strip()})"
            )

        found = set(result.stdout.split())

        for schema_id in schema_ids:
            if schema_id in found:
                return schema_id

    raise LookupError(f"no Night Shift schema in {schema_path}")


def _key_type(schema_path, schema_id, key) -> str:
    """The GVariant type of `key`, from `gsettings range`, which prints:
    "type (ss)" for most keys, "enum" + its values for enums and choices
    (saved as strings), "flags" + values for flags (a list of strings),
    or "range i 0 10" for numbers with a range."""
    result = _gsettings(schema_path, "range", schema_id, key)
    if result.returncode != 0:
        raise LookupError(
            f"no type for {key} in {schema_id} ({result.stderr.strip()})"
        )
    kind, _, rest = result.stdout.partition("\n")[0].partition(" ")
    match kind:
        case "type":
            return rest
        case "enum":
            return "s"
        case "range":
            return rest.split()[0]  # "i 0 10" -> "i"
    raise LookupError(f"unexpected range for {key}: {result.stdout!r}")


def _key_types(schema_path, schema_id) -> dict[str, str]:
    """{key: GVariant type} for every key in the schema that was found, so
    a key an older schema doesn't have isn't read or saved."""
    result = _gsettings(schema_path, "list-keys", schema_id)
    if result.returncode != 0:
        raise LookupError(f"no keys for {schema_id} ({result.stderr.strip()})")
    types = {}
    for key in result.stdout.split():
        try:
            types[key] = _key_type(schema_path, schema_id, key)
        except LookupError as e:
            log.warning("ignoring %s: %s", key, e)
    return types


class DataStore:

    def __init__(self, schema_path: str):
        self.schema_path = schema_path

        self.schema_id: str | None = None
        self._types: dict[str, str] = {}

        try:
            self.schema_id = _find_schema(self.schema_path)
            self._types = _key_types(self.schema_path, self.schema_id)

        except Exception as e:
            log.error("settings unavailable, nothing will be saved (%s)", e)
            self.schema_id = None

    def get_keys(self) -> list[str]:
        return sorted(self._types)

    def get(self, key: str):
        if self.schema_id is None:
            return None

        if key not in self._types:
            log.warning("no %s in the schema in %s", key, self.schema_path)
            return None

        try:
            result = _gsettings(self.schema_path, "get", self.schema_id, key)
        except LookupError as e:
            log.error("reading %s failed: %s", key, e)
            return None

        if result.returncode != 0:
            log.error("reading %s failed: %s", key, result.stderr.strip())
            return None

        try:
            return from_gvariant(result.stdout.strip())

        except (ValueError, SyntaxError):
            log.error("can't read %s: %r", key, result.stdout.strip())
            return None

    def set(self, key: str, value):
        if self.schema_id is None:
            raise AttributeError("`data` is None")

        # An older extension schema may not have a key a newer nocturne-shift saves
        if key not in self._types:
            log.warning(
                "not saving %s: the schema in %s has no such key",
                key,
                self.schema_path,
            )
            return

        try:
            text = to_gvariant(value, self._types[key])
        except TypeError as e:
            raise TypeError(f"can't save {key}: {e}") from None

        result = _gsettings(self.schema_path, "set", self.schema_id, key, text)
        if result.returncode != 0:
            raise ValueError(f"saving {key} failed: {result.stderr.strip()}")

    @property
    def available(self) -> bool:
        return self.schema_id is not None
