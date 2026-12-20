# Nocturne Shift

Nocturne Shift will lookup the time of the sunrise and sunset for the provided location.

- `nocturne-shift` can also check if the current state of the 24hr period is day or night

## Features

* Looks up today's sunrise and sunset times for a location
    * from GeoClue (`-g`) or fixed coordinates (`--lat` / `--lng`)
* Checks whether it's currently day or night (`-c`)

## How It Works

**Nocturne Shift** Using the provided`latitude` and `longitude`.  **Nocturne Shift** will determine the time for sunrise and sunset.

Then **Nocturne Shift** will attempt to create a Gsettings Object to store the data.

## Requirements
- Python 3.10+
- `gsettings` and `glib-compile-schemas` (Debian/Ubuntu: `libglib2.0-bin`)

## Installation

```bash
pipx install nocturne-shift
```


### With GNOME

Install [`gnome-night-shift`](https://github.com/christophermca/gnome-night-shift)
instead. It includes `nocturne-shift` and adds systemd timers that update the
times and switch day/night automatically:

```bash
pipx install --system-site-packages gnome-night-shift
```

Install the [Night Shift GNOME extension](https://github.com/christophermca/gnome-shell-extension-night-shift)
separately; nocturne-shift saves its data in the extension's settings.

## Usage

```sh
usage: nocturne-shift [-h] [--lat LATITUDE] [--lng LONGITUDE] [-c] [--json] [-v] [--version]

Get the times for the sunrise/sunset


options:
  -h, --help            show this help message and exit
  --lat [LATITUDE]      sets the latitude coordinate
  --lng [LONGITUDE]     sets the longitude coordinate
  -c , --check-now      print `day` or `night` instead of times
  --json                print the result as JSON
  -v, --verbose         prints additional information
  --version             prints the version and exit
```

[![Publish to PyPI](https://github.com/christophermca/nocturne-shift/actions/workflows/publish-pypi.yml/badge.svg?branch=dev)](https://github.com/christophermca/nocturne-shift/actions/workflows/publish-pypi.yml)

[![Publish to TestPyPI](https://github.com/christophermca/nocturne-shift/actions/workflows/publish-testpypi.yml/badge.svg?branch=dev&event=workflow_dispatch)](https://github.com/christophermca/nocturne-shift/actions/workflows/publish-testpypi.yml)

[![PyPI](https://img.shields.io/pypi/v/nocturne-shift)](https://pypi.org/project/nocturne-shift/)
