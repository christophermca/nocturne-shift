# Nocturne Shift

Nocturne Shift will lookup the time of the sunrise and sunset for the provided location.

- `nocturne-shift` can also check if the current state of the 24hr period is day or night

## Features

* Looks up today's sunrise and sunset times for a location (`-w`)
    * from GeoClue (`-g`) or fixed coordinates (`--lat` / `--lng`)
* Checks whether it's currently day or night (`-c`)

## How It Works

**Night Shift** can use the provided `latitude` and `longitude` OR will use `geoclue` to determine your systems geolocation.
Next **Night shift** will determine the time for sunrise and sunset.

Then **Night Shift** will attempt to create a Gsettings Object to store the data.

## Requirements
- Python 3.10+
- GLib / GSettings and PyGObject (usually installed with your desktop; on Debian/Ubuntu: `python3-gi`)
- `glib-compile-schemas` to compile the schema (Debian/Ubuntu: `libglib2.0-bin`)
- Optional, for `-g` / `--geoclue`: GeoClue 2 and its demo programs
  (`/usr/lib/geoclue-2.0/demos/where-am-i`; Debian/Ubuntu: `geoclue-2-demo`),
  with Location Services on (Settings > Privacy & Security > Location)

## Installation

```bash
pipx install --system-site-packages nocturne-shift
```

`--system-site-packages` uses your distro's PyGObject instead of building it.

### With GNOME

For the systemd timers and the Night Shift GNOME extension, install
[`gnome-night-shift`](https://github.com/christophermca/gnome-night-shift)
instead; it includes `nocturne-shift`:

```bash
pipx install --system-site-packages gnome-night-shift
```
## Usage

```sh
usage: nocturne-shift [-h] [--lat [LATITUDE]] [--lng [LONGITUDE]]
                      [-c [SCHEMA_PATH]] [-f] [-g] [-w [SCHEMA_PATH]] [-v]
                      [--version]
                      {services} ...

Get the times for the sunrise/sunset

positional arguments:
  {services}
    services            handle Night-Shift services

options:
  -h, --help            show this help message and exit
  --lat [LATITUDE]      sets the latitude coordinate
  --lng [LONGITUDE]     sets the longitude coordinate
  -c [SCHEMA_PATH], --check-now [SCHEMA_PATH]
                        compares current time with sunrise/sunset time
  -f, --force           ignores cached data
  -g, --geoclue         use geoclue to determine location
  -w [SCHEMA_PATH], --watch [SCHEMA_PATH]
                        watch for changes in data_store
  -v, --verbose         prints additional information
  --version             prints the version and exit
```

[![Publish to PyPI](https://github.com/christophermca/nocturne-shift/actions/workflows/publish-pypi.yml/badge.svg?branch=dev)](https://github.com/christophermca/nocturne-shift/actions/workflows/publish-pypi.yml)

[![Publish to TestPyPI](https://github.com/christophermca/nocturne-shift/actions/workflows/publish-testpypi.yml/badge.svg?branch=dev&event=workflow_dispatch)](https://github.com/christophermca/nocturne-shift/actions/workflows/publish-testpypi.yml)

[![PyPI](https://img.shields.io/pypi/v/nocturne-shift)](https://pypi.org/project/nocturne-shift/)
