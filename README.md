# Nocturne Shift

Nocturne Shift looks up the time of the sunrise and sunset for the provided location.

- `nocturne-shift` can also check if the current state of the 24hr period is day or night

## Features

* Looks up today's sunrise and sunset times for a location (`--lat` / `--lng`)
* Checks whether it's currently day or night (`-c`)
* **NEW** Print the result as JSON (`--json`)

## How It Works

**Nocturne Shift** can use the provided `latitude` and `longitude`.
Next **Nocturne Shift** will determine the time for sunrise and sunset.

## Requirements
- Python 3.10+

## Installation

```bash
pipx install nocturne-shift
```

### With GNOME

Install [`gnome-night-shift`](https://github.com/christophermca/gnome-night-shift)
instead. It includes `nocturne-shift` and adds systemd timers that update the
times and switch day/night automatically:

```bash

pipx install gnome-night-shift

#For older version of gnome-night-shift v1.x
pipx install --system-site-packages gnome-night-shift
```

Install the [Night Shift GNOME extension](https://github.com/christophermca/gnome-shell-extension-night-shift)
separately.

## Usage

```sh
usage: nocturne-shift [-h] [--lat LATITUDE] [--lng LONGITUDE] [-c] [--json]
                      [-v] [--version]

Get the times for the sunrise/sunset

options:
  -h, --help       show this help message and exit
  --lat LATITUDE   sets the latitude coordinate
  --lng LONGITUDE  sets the longitude coordinate
  -c, --check-now  print `day` or `night` instead of times
  --json           print the result as JSON
  -v, --verbose    prints more information
  --version        prints the version and exits
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md).

[![Tests](https://github.com/christophermca/nocturne-shift/actions/workflows/test.yml/badge.svg?branch=dev)](https://github.com/christophermca/nocturne-shift/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/nocturne-shift)](https://pypi.org/project/nocturne-shift/)
