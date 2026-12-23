#!/usr/bin/python
# PYTHON_ARG_COMPLETE_OK
import json
import logging
import argparse
import argcomplete
import importlib.metadata
from .hooks import _is_legacy_run, _hand_off

from .core import fetch_times, day_or_night

log = logging.getLogger(__name__)

try:
    __version__ = importlib.metadata.version("nocturne-shift")
except importlib.metadata.PackageNotFoundError:
    __version__ = "unknown"

MOVED = (
    "{flag} was removed in nocturne-shift 3.0.0: pass --lat and --lng here, "
    "or use gnome-night-shift for GNOME's timers and settings"
)


def _moved_flag(args, extra: list[str]) -> str | None:
    """The first removed flag that was given, as the user would type it.

    `extra` is what argparse didn't recognise: after -c, that's the
    SCHEMA_PATH old timers pass (`nocturne-shift -c PATH`).
    """
    if args.watch is not False:
        return "-w"
    if args.geoclue:
        return "-g"
    if args.force:
        return "-f"
    if args.check_now and extra and not extra[0].startswith("-"):
        return "-c SCHEMA_PATH"
    return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Get the times for the sunrise/sunset",
        prog="nocturne-shift",
    )

    parser.add_argument(
        "--lat",
        dest="latitude",
        type=float,
        help="sets the latitude coordinate",
    )

    parser.add_argument(
        "--lng",
        dest="longitude",
        type=float,
        help="sets the longitude coordinate",
    )

    parser.add_argument(
        "-c",
        "--check-now",
        action="store_true",
        help="print `day` or `night` instead of times",
    )

    parser.add_argument(
        "--json",
        action="store_true",
        help="print the result as JSON",
    )

    parser.add_argument(
        "-v",
        "--verbose",
        action="count",
        default=0,
        help="prints more information",
    )

    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="prints the version and exits",
    )

    hidden = argparse.SUPPRESS
    parser.add_argument("-g", "--geoclue", action="store_true", help=hidden)
    parser.add_argument("-w", "--watch", nargs="?", default=False, help=hidden)
    parser.add_argument("-f", "--force", action="store_true", help=hidden)

    return parser


def main(argv: list[str] | None = None) -> int | None:
    logging.basicConfig(
        level=logging.INFO,
        format="nocturne-shift: %(levelname)s: %(message)s",
    )

    parser = build_parser()

    argcomplete.autocomplete(parser)
    args, extra = parser.parse_known_args(argv)

    if args.verbose > 1:
        logging.getLogger("nocturne_shift").setLevel(logging.DEBUG)

    if _is_legacy_run(args, extra):
        import sys

        code = _hand_off(sys.argv[1:] if argv is None else list(argv))
        if code is not None:
            return code

    # Checks for the removed flags first, then whatever else was given.
    flag = _moved_flag(args, extra)
    if flag:
        parser.error(MOVED.format(flag=flag))
    if extra:
        parser.error(f"unrecognized arguments: {' '.join(extra)}")

    # Guard against missing arguments
    if args.latitude is None and args.longitude is None:
        parser.print_help()
        return None

    if args.latitude is None or args.longitude is None:
        parser.error("--lat and --lng go together")

    result = fetch_times(args.latitude, args.longitude, args.verbose)
    if result is None:
        return 1  # fetch_times has logged why

    if args.check_now:
        value = day_or_night((result.sunrise, result.sunset), args.verbose)
        if value is None:
            return 1
        output = {"day_or_night": value} if args.json else value
    else:
        times = {
            "sunrise": result.sunrise,
            "sunset": result.sunset,
            "tzid": result.tzid,
        }
        output = times if args.json else " ".join(times.values())

    print(json.dumps(output) if args.json else output)
    return None
