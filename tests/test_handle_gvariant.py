import re

import pytest

from nocturne_shift.handle_gvariant import from_gvariant, to_gvariant

SUNRISE_TIME = "2026-09-25T06:52:10-04:00"
SUNSET_TIME = "2026-09-25T18:51:30-04:00"


# What `gsettings get` prints for each key type the schemas use
@pytest.mark.parametrize(
    "text, expected",
    [
        ("true", True),
        ("false", False),
        ("'America/New_York'", "America/New_York"),
        ("''", ""),
        ("'true'", "true"),  # a string that says true stays a string
        (f"('{SUNRISE_TIME}', '{SUNSET_TIME}')", (SUNRISE_TIME, SUNSET_TIME)),
        ("(40.700000000000003, -74.0)", (40.7, -74.0)),  # 17 digits back
        ("5", 5),
        ('(\'it\\\'s\', "a \\"quote\\"")', ("it's", 'a "quote"')),
        ("'\\u00e9 \\t'", "é \t"),
    ],
)
def test_from_gvariant_reads_what_gsettings_prints(text, expected):
    assert from_gvariant(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "uint32 5",  # type words gsettings adds for some types
        "int64 5",
        "@as []",
        "('a'",  # tokenize.TokenError: an unclosed bracket
        "'unterminated",  # TokenError on 3.12+, SyntaxError before
        "",
    ],
)
def test_from_gvariant_raises_on_text_it_cant_read(text):
    # DataStore.get catches exactly these two and returns None
    with pytest.raises((ValueError, SyntaxError)):
        from_gvariant(text)


@pytest.mark.parametrize(
    "value, type_str, expected",
    [
        (True, "b", "true"),
        (False, "b", "false"),
        ("America/New_York", "s", "'America/New_York'"),
        ("it's a \\", "s", "'it\\'s a \\\\'"),  # ' and \ are escaped
        ("tab\there", "s", "'tab\\u0009here'"),  # control characters too
        ("é ✓", "s", "'é ✓'"),  # other text is kept as is
        (3, "i", "3"),
        (-74, "d", "-74.0"),  # an int for a double gets a decimal point
        (40.7, "d", "40.7"),
        (
            (SUNRISE_TIME, SUNSET_TIME),
            "(ss)",
            f"('{SUNRISE_TIME}', '{SUNSET_TIME}')",
        ),
        ((40.7, -74), "(dd)", "(40.7, -74.0)"),
        (("a",), "(s)", "('a',)"),  # a one-item tuple keeps its comma
        (("x", (1.0, 2)), "(s(dd))", "('x', (1.0, 2.0))"),  # nested
    ],
)
def test_to_gvariant_writes_what_gsettings_reads(value, type_str, expected):
    assert to_gvariant(value, type_str) == expected


@pytest.mark.parametrize(
    "value, type_str, message",
    [
        ([1, 2], "(ss)", "unsupported type list for (ss)"),
        (5, "s", "unsupported type int for s"),
        ("x", "b", "unsupported type str for b"),
        (True, "i", "unsupported type bool for i"),  # bool is an int subclass
        (True, "d", "unsupported type bool for d"),
        (5, "u", "unsupported type int for u"),  # only i is written
        (("a",), "(ss)", "expected 2 values for (ss), got 1"),
    ],
)
def test_to_gvariant_refuses_values_that_dont_fit(value, type_str, message):
    with pytest.raises(TypeError, match=re.escape(message)):
        to_gvariant(value, type_str)


@pytest.mark.parametrize(
    "value, type_str",
    [
        ('it\'s "é" ✓ \\ \t\n', "s"),
        ((SUNRISE_TIME, SUNSET_TIME), "(ss)"),
        ((40.7, -74.0), "(dd)"),
        (False, "b"),
    ],
)
def test_values_survive_a_round_trip(value, type_str):
    assert from_gvariant(to_gvariant(value, type_str)) == value
