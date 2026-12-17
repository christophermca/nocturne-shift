import ast
import io
import tokenize


def from_gvariant(text: str):
    """Turn what `gsettings get` prints into a Python value.
    true -> True
    false -> False
    Raises ValueError (or SyntaxError) for text it can't read.
    """
    tokens = []
    try:
        for token in tokenize.generate_tokens(io.StringIO(text).readline):
            if token.type == tokenize.NAME:  # bare words, never quoted text
                if token.string not in ("true", "false"):
                    raise ValueError(
                        f"unexpected {token.string!r} in {text!r}"
                    )
                token = token._replace(string=token.string.capitalize())
            tokens.append(token)
    except tokenize.TokenError as e:  # e.g. an unclosed ( or '
        raise ValueError(f"can't parse {text!r} ({e.args[0]})") from None

    return ast.literal_eval(tokenize.untokenize(tokens))


def to_gvariant(value, type_str: str) -> str:
    """Turn a Python value into the text `gsettings set` expects for a key
    of type `type_str` (from the schema). Raises TypeError if it doesn't fit.
    """
    match type_str:
        case "b" if isinstance(value, bool):
            return "true" if value else "false"
        case "s" if isinstance(value, str):
            return _quote(value)
        case "i" if isinstance(value, int) and not isinstance(value, bool):
            return str(value)
        case "d" if isinstance(value, (int, float)) and not isinstance(
            value, bool
        ):
            return repr(float(value))  # -74 -> -74.0
        case _ if type_str.startswith("(") and isinstance(value, tuple):
            types = _split_tuple_type(type_str)  # "(ss)" -> ["s", "s"]
            if len(types) != len(value):
                raise TypeError(
                    f"expected {len(types)} values for {type_str}, got {len(value)}"
                )
            items = [to_gvariant(v, t) for v, t in zip(value, types)]
            return (
                "(" + ", ".join(items) + ("," if len(items) == 1 else "") + ")"
            )
    raise TypeError(f"unsupported type {type(value).__name__} for {type_str}")


def _quote(text: str) -> str:
    """Single-quote a string, escaping \\, ' and control characters."""
    out = []
    for ch in text:
        if ch in ("\\", "'"):
            out.append("\\" + ch)
        elif ord(ch) < 0x20 or ord(ch) == 0x7F:
            out.append(f"\\u{ord(ch):04x}")
        else:
            out.append(ch)
    return "'" + "".join(out) + "'"


def _split_tuple_type(type_str: str) -> list[str]:
    """ "(ss)" -> ["s", "s"]; "(s(dd))" -> ["s", "(dd)"]."""
    inner = type_str[1:-1]
    parts, depth, start = [], 0, 0
    for i, ch in enumerate(inner):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if depth == 0:
            parts.append(inner[start : i + 1])
            start = i + 1
    return parts
