# Mountain Weather

A trail-conditions weather tool for hikers and climbers. Look up a mountain by
name, get a text forecast combining two free weather sources, and generate
temperature/precipitation-vs-elevation charts you can view or email.

## Features

- **Two data sources combined**: [Open-Meteo](https://open-meteo.com) (free,
  keyless, global) for numeric daily forecasts and a vertical
  temperature/precipitation profile; the [National Weather Service](https://www.weather.gov)
  for human-written forecast text (US locations only).
- **Smart mountain name resolution**: typing a mountain name resolves to the
  actual peak, not a same-named town or park (e.g. "Mount Rainier" correctly
  finds the Washington peak, not the town in Maryland). Handles abbreviations
  ("Mt San Jacinto") and city-hint disambiguation ("San Antonio, LA" resolves
  to the peak near Los Angeles, not the Texas city).
- **Temperature vs. elevation chart**: shows how temperature varies with
  altitude on the mountain, with a shaded band per forecast day (the day's
  full min-to-max range at each elevation, not just a single reading).
- **Precipitation vs. elevation chart**: shows the orographic effect --
  how precipitation differs between the base and summit of the mountain.
- **Multi-peak comparison**: give more than one mountain and get a
  side-by-side chart grid, one column per peak, each capped at its own
  summit elevation.
- **CLI and GUI**: run from the terminal with arguments, or with no
  arguments to get a simple dialog-box interface.
- **Email delivery**: send the charts and full written report to an email
  address via SMTP.

## Installation

```bash
pip install -r requirements.txt
```

Requires Python 3.10+.

## Usage

### Command line

```bash
# Single peak, text report only
python3 trail_forecast.py "Mount Rainier"

# Multiple peaks -> side-by-side comparison charts
python3 trail_forecast.py "Mount San Jacinto" "San Gorgonio" "Mount San Antonio" --plot

# Disambiguate a mountain name by nearby city
python3 trail_forecast.py "San Antonio, LA" --plot

# Options
python3 trail_forecast.py "Mount Rainier" --days 7 --plot --email you@example.com
```

| Flag | Description |
|---|---|
| `--days N` | Forecast length in days (default 5) |
| `--plot` | Show the temperature/precipitation-vs-elevation charts |
| `--email ADDRESS` | Email the charts and full written report to this address |

### GUI

Run with no arguments to get a dialog-box interface (useful when launched by
double-click or an IDE's Run button instead of a terminal):

```bash
python3 trail_forecast.py
```

Enter one or more mountain names separated by semicolons (`;`) -- commas are
reserved for the city-disambiguation hint, e.g. `San Antonio, LA; San
Gorgonio`. Use the "Show Plots" and "Email Plots" buttons in the results
window to view or send the charts.

## Email setup

Email credentials are read from environment variables -- nothing is
hardcoded. Set these before running with `--email` or using the "Email
Plots" button:

| Variable | Required | Description |
|---|---|---|
| `SMTP_HOST` | yes | e.g. `smtp.gmail.com` |
| `SMTP_USER` | yes | the account to authenticate as |
| `SMTP_PASSWORD` | yes | an app password for that account |
| `SMTP_PORT` | no | defaults to 587 (STARTTLS) |
| `EMAIL_FROM` | no | defaults to `SMTP_USER` |

For Gmail, `SMTP_PASSWORD` must be an
[app password](https://myaccount.google.com/apppasswords) (requires
2-Step Verification) -- your normal account password will not work.

```bash
export SMTP_HOST=smtp.gmail.com
export SMTP_USER=youraddress@gmail.com
export SMTP_PASSWORD="your16charapppassword"
```

## Project layout

| File | Role |
|---|---|
| `trail_forecast.py` | Entry point -- CLI and GUI, wires everything together |
| `geocode.py` | Mountain name -> coordinates, with disambiguation logic |
| `open_meteo.py` | Daily forecast: temperature, rain/snow, freezing level |
| `nws.py` | US-only human-written forecast text |
| `elevation_profile.py` | Vertical temperature profile for the elevation chart |
| `precipitation_profile.py` | Elevation-sampled precipitation profile |
| `plot.py` | Chart rendering (display, PNG export for email) |
| `emailer.py` | Sends the report via SMTP |

## Notes

- NWS coverage is US-only; outside the US you'll still get the Open-Meteo
  numeric forecast and charts, just no written forecast text.
- All temperatures are in Fahrenheit and elevations in feet.
