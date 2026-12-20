# Contributing to nocturne-shift

nocturne-shift is a small Python package: given a latitude and longitude, it
fetches today's sunrise and sunset times and works out whether it's day or
night. Saving settings, finding the location and the systemd timers live in
[gnome-night-shift](https://github.com/christophermca/gnome-night-shift).

- **Code:** `src/nocturne_shift/core.py` (the API: `fetch_times`,
  `day_or_night`) and `src/nocturne_shift/cli.py` (the command line).
- **Tests:** `tests/`.
- **Branches:** work on a branch from `dev`, and open pull requests against
  `dev`. `main` only gets releases.

## Requirements

- Python 3.10 or newer (CI tests 3.10 and 3.11)
- `git`, and `make` if you want the shortcuts below
- Internet access, to try the command for real (the tests never use the
  network)

No system packages are needed.

## Run it locally

```bash
git clone https://github.com/christophermca/nocturne-shift.git
cd nocturne-shift
git switch dev
```

Create a virtual environment and install the package in editable mode, with
the test and dev tools:

```bash
make dev
```

This makes `venv/` and runs `pip install -e ".[test, dev]"` in it. Without
`make`:

```bash
python3 -m venv venv
venv/bin/pip install -e ".[test, dev]"
```

Editable mode runs your checkout directly, so code changes take effect without
reinstalling.

Try the command:

```bash
venv/bin/nocturne-shift --lat 40.7 --lng -74.0          # sunrise sunset tzid
venv/bin/nocturne-shift --lat 40.7 --lng -74.0 -c       # day or night
venv/bin/nocturne-shift --lat 40.7 --lng -74.0 --json   # as JSON
venv/bin/nocturne-shift --lat 40.7 --lng -74.0 -c -vv   # with debug logging
```

`--version` shows a development version such as `2.0.5.dev21`. setuptools_scm
works it out from the latest `vX.Y.Z` tag and the commits since, so it needs
the git history (a full clone, not a downloaded zip).

## Test your changes

Run the whole suite, with a coverage report:

```bash
make test
```

or `venv/bin/pytest`. While you work, these are quicker to read:

```bash
venv/bin/pytest --no-cov -x                 # stop at the first failure
venv/bin/pytest --no-cov tests/test_cli.py  # one file
venv/bin/pytest --no-cov -k check_now       # tests whose name matches
venv/bin/pytest --no-cov -l                 # show local variables on failure
```

Things to know about the tests:

- **No network.** An autouse fixture in `tests/conftest.py` makes any real
  HTTP request fail. Patch `nocturne_shift.core.urllib.request.urlopen` in
  tests of `fetch_times`.
- **Patch where a name is used.** `cli.py` imports `fetch_times` and
  `day_or_night` itself, so CLI tests patch `nocturne_shift.cli.fetch_times`,
  not `nocturne_shift.core.fetch_times`.
- **Time.** `day_or_night` compares times in the computer's time zone. Its
  tests set `TZ` and freeze the clock with `freezegun`.
- **CLI exit codes.** `main()` returns `None` (exit 0) or `1` when something
  failed. Usage errors raise `SystemExit` with code 2: test them with
  `pytest.raises(SystemExit)` and check `capsys.readouterr().err`.

Format the code before you commit (line length 79):

```bash
venv/bin/black -l 79 src tests
```

## Build the wheel

```bash
make build
```

This installs `build` into the venv and writes the wheel and the source
archive to `dist/`. Without `make`:

```bash
venv/bin/pip install build
venv/bin/python -m build --outdir dist/
```

Use `make rebuild` to empty `dist/` first.

Check what went into the wheel. It should hold only `nocturne_shift/`
(`__init__.py`, `cli.py`, `core.py`) and its `dist-info`:

```bash
unzip -l dist/nocturne_shift-*.whl
```

Then install the wheel the way users install the package, as a separate
command so it doesn't replace a `nocturne-shift` you already have:

```bash
pipx install --suffix=-dev dist/nocturne_shift-*.whl
nocturne-shift-dev --lat 40.7 --lng -74.0 -c
pipx uninstall nocturne-shift-dev
```

## Before you open a pull request

- [ ] `make test` passes, and new code has tests
- [ ] `venv/bin/black -l 79 --check src tests` passes
- [ ] the wheel builds and runs (`make build`, then the `pipx` check above)
- [ ] README updated if the command-line options or behaviour changed
- [ ] the pull request is against `dev`

Releases are made from `main` by pushing a `vX.Y.Z` tag; see
`.github/workflows/release.yml`.
