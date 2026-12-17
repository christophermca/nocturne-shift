import ast
import io
import tokenize


def from_gvariant(text: str):
    """Turn what `gsettings get` prints into a Python value.
    true -> True
    false -> False
    """
    tokens = []
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.NAME:  # bare words, never text inside quotes
            if token.string not in ("true", "false"):
                raise ValueError(f"unexpected {token.string!r} in {text!r}")
            token = token._replace(string=token.string.capitalize())
        tokens.append(token)

    return ast.literal_eval(tokenize.untokenize(tokens))


def to_gvariant():
    pass
