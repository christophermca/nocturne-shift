import sys
import logging
import importlib
import logging

log = logging.getLogger(__name__)

LEGACY_HANDLERS = "nocturne_shift.legacy"


def _hand_off(argv: list[str]) -> int | None:
    for handlers in importlib.metadata.entry_points(group=LEGACY_HANDLERS):
        try:
            return handlers.load()(argv) or 0
        except Exception:
            log.exception("%s failed", handlers.value)
            return 1
    return None


def _is_legacy_run(args, extra: list[str]) -> bool:
    """what the 2.x timers ran: `-w [SCHEMA_PATH] or -c [SCHEMA_PATH]`"""
    if args.latitude is not None or args.longitude is not None:
        return False
    if args.geoclue or args.force:
        return False
    if args.watch is not False:
        return not args.check_now and not extra
    return args.check_now and (
        not extra or (len(extra) == 1 and not extra[0].startswith("-"))
    )
