import logging
import subprocess
from .handle_gvariant import from_gvariant

# from gi.repository import Gio, GLib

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


def _gsettings(*args):
    try:
        subprocess.run(
            ["gsettings", "--schemadir", path, *args],
            env=GSETTINGS_ENV,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
    except FileNotFoundError:
        raise LookupError(
            "gsettings not found (Debian/Ubuntu: install libglib2.0-bin)"
        ) from None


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
        raise LookupError(f"No Night Shift schema in {schema_path}")


class DataStore:

    def __init__(self, schema_path: str):
        self.schema_path = schema_path

        self.schema_id: str | None
        self._types: dict[str, str]

        try:
            self.schema_id = _find_schema(self.schema_path)
            # TODO Set self._types dynamically.
            self._types = {
                "backend-version": "s",
                "day-or-night": "s",
                "last-known-coordinates": "(dd)",
                "static-latitude": "s",
                "static-longitude": "s",
                "times": "(ss)",
                "timestamp": "s",
                "tzid": "s",
                "use-geoclue": "b",
            }
        # self.data = Gio.Settings.new_full(self.schema, None, None)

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

        result = _gsettings(self.schema_path, "get", self.schema_id, key)

        if result.returncode != 0:
            log.error("reading %s failed %s", key, result.stderr.strip())
            return None

        return from_gvariant(result.stdout.strip())

    def set(self, key: str, value):
        if self.data is None:
            raise AttributeError("`data` is None")
            return None

        # Writing a key the schema doesn't have aborts the whole process
        # (GLib-GIO-ERROR), so skip it: an older extension's schema may not
        # have a key a newer nocturne-shift saves, like "backend-version".
        if self.schema is not None and key not in self._types:
            log.warning(
                "not saving %s: the schema in %s has no such key",
                key,
                self.schema_path,
            )
            return

        match value:
            case bool():  # bool must go before int: bool is a subclass of int
                self.data.set_boolean(key, value)
            case str():
                self.data.set_string(key, value)
            case int():
                self.data.set_int(key, value)
            case tuple():
                value_type = self.types[key]
                self.data.set_value(
                    key, GLib.Variant(value_type.dup_string(), value)
                )
            case GLib.Variant():  # Ready-made variants
                self.data.set_value(key, value)
            case _:
                raise TypeError(
                    f"can't save {key}: unsupported type {type(value).__name__}"
                )

    @property
    def available(self) -> bool:
        return self.data is not None
