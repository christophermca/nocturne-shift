#!/usr/bin/python
# PYTHON_ARG_COMPLETE_OK
from .core import fetch_times, day_or_night
import logging
import argparse
import argcomplete
import importlib.metadata
import sys

PLUGIN_GROUP = "night_shift.commands"
OPTIONAL_COMMANDS = {"services": "gnome-night-shift"}
log = logging.getLogger(__name__)

try:
    __version__ = importlib.metadata.version("nocturne-shift")
except importlib.metadata.PackageNotFoundError:
    __version__ = "unknown"


def load_commands(subparsers) -> dict:
    """Let installed plugins add subcommands; returns {command: handler}.

    A plugin registers in its own pyproject.toml:
        [project.entry-points."night_shift.commands"]
        services = "night_shift_services.cli:register"
    `register(subparsers)` adds its parser and returns `handler(args)`.
    """
    handlers = {}
    for entry_point in importlib.metadata.entry_points(group=PLUGIN_GROUP):
        try:
            handlers[entry_point.name] = entry_point.load()(subparsers)
        except (
            Exception
        ) as e:  # a broken plugin must not take the core CLI down
            log.warning("skipping plugin %r (%s)", entry_point.name, e)

    # Commands whose plugin isn't installed still parse, and say how to get them
    for name, extra in OPTIONAL_COMMANDS.items():
        if name not in handlers:
            stub = subparsers.add_parser(
                name, help=f"(not installed: pip install '{extra}')"
            )
            stub.add_argument(
                "rest", nargs=argparse.REMAINDER
            )  # accept anything
            handlers[name] = _not_installed(name, extra)
    return handlers


def _not_installed(name, extra):
    def handler(args):
        sys.exit(f"nocturne-shift {name} requires: pip install '{extra}'")

    return handler


def main():
    print("IN MAIN")
    logging.basicConfig(
        level=logging.INFO,
        format="nocturne-shift: %(levelname)s: %(message)s",
    )
    parser = argparse.ArgumentParser(
        description="Get the times for the sunrise/sunset",
        prog="nocturne-shift",
    )

    sub_parsers = parser.add_subparsers(dest="command")
    commands = load_commands(sub_parsers)

    parser.add_argument(
        "--lat",
        dest="latitude",
        type=float,
        nargs="?",
        help="sets the latitude coordinate",
    )

    parser.add_argument(
        "--lng",
        dest="longitude",
        type=float,
        nargs="?",
        help="sets the longitude coordinate",
    )

    parser.add_argument(
        "-c",
        "--check-now",
        metavar="SCHEMA_PATH",
        nargs="?",
        default=False,
        help="compares current time with sunrise/sunset time",
    )
    parser.add_argument(
        "-f",
        "--force",
        dest="override",
        action="store_true",
        help="ignores cached data",
    )

    parser.add_argument(
        "-g",
        "--geoclue",
        dest="use_geoclue",
        action="store_true",
        help="use geoclue to determine location",
    )

    parser.add_argument(
        "-w",
        "--watch",
        nargs="?",
        default=False,
        metavar="SCHEMA_PATH",
        help="watch for changes in data_store",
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

    argcomplete.autocomplete(parser)
    args = parser.parse_args()
    if args.verbose > 1:
        logging.getLogger("nocturne_shift").setLevel(logging.DEBUG)

    # ------------ Plugin Commands
    if args.command in commands:
        return commands[args.command](args)

    # ------------ Static coordinates
    elif args.latitude != None and args.longitude != None:
        # One Settings per run, shared by everything below, so a missing schema is reported once. Only created on paths that need it.
        times: tuple[str, str] | None = None
        sunrise_sunset = fetch_times(
            args.latitude, args.longitude, args.verbose
        )

        if sunrise_sunset:
            times = (sunrise_sunset.sunrise, sunrise_sunset.sunset)

        if times and args.check_now != False:
            return day_or_night(times, args.verbose)

    # ------------ Using Geoclue

    elif (
        args.watch is not False
        or args.use_geoclue
        or isinstance(args.check_now, str)
    ):
        # Deprecated arguments.
        parser.error(
            "-w, -g and -c PATH moved to gnome-night-shift; "
            "use --lat/--lng here, or `gnome-night-shift setup`"
        )
        return None
    else:
        parser.print_help()
