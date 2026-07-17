---
name: weather-app
description: Run and extend the trail-conditions weather app in this repo (trail_forecast.py) - looks up mountain/trailhead forecasts, plots temperature vs. elevation, and emails reports. Use when the user asks to check a mountain forecast, compare peaks, plot elevation vs. temperature, or email a trail report.
---

# Weather App (trail_forecast.py)

A personal trail-conditions tool that combines two free, keyless weather
APIs into one report for hikers: **Open-Meteo** (global numeric forecast,
including a vertical temperature profile) and **NWS** (US-only, human-written
forecast text). Mountain names are resolved to coordinates via Open-Meteo's
geocoding API, with logic to prefer the actual peak over a same-named town
or park.

## File map

| File | Role |
|---|---|
| `trail_forecast.py` | Entry point: CLI + GUI, wires everything together |
| `geocode.py` | Name -> lat/lon, prefers terrain features, supports city-hint disambiguation |
| `open_meteo.py` | Daily forecast: temp min/max (F), rain/snow, freezing level (ft) |
| `nws.py` | US-only human-written forecast text (raises `NotCoveredError` outside the US) |
| `elevation_profile.py` | Vertical temperature profile (min/max per day at 8 elevation bands, ~0-30,000 ft) |
| `plot.py` | Renders the temperature-vs-elevation chart(s); PNG export for email |
| `emailer.py` | Sends the chart + report via SMTP |

## CLI usage

```bash
# Single peak, text report only
python3 trail_forecast.py "Mount Rainier"

# Multiple peaks -> automatically becomes a side-by-side subplot comparison
python3 trail_forecast.py "Mount San Jacinto" "San Gorgonio" "Mount San Antonio" --plot

# Options
--days N        # forecast length, default 5
--plot          # open the temperature-vs-elevation chart window
--email ADDRESS # email the chart (with full written report in the body) to ADDRESS
```

No arguments -> opens a Tkinter dialog box to enter a location (GUI mode),
useful when launched by double-click or an IDE Run button instead of a
terminal.

### Disambiguating a mountain name

Append `, <city or region>` to pick the right same-named result by
proximity, e.g. `"San Antonio, LA"` resolves to Mount San Antonio (Mt.
Baldy) near Los Angeles rather than the Texas city. Without a hint, bare
city-shaped names resolve to the city, not a mountain (e.g. bare `"San
Antonio"` is the Texas city) -- the hint is what signals "this is a peak."

A handful of common abbreviations (`LA`, `SF`, `NYC`, `DC`) are recognized
as hints since Open-Meteo's geocoder doesn't expand them itself; anything
else should be spelled out (e.g. `"Los Angeles"`, not a less common
abbreviation).

In the **GUI**, multiple locations are separated by `;` (not `,`), since
`,` is reserved for the disambiguation hint: `"San Antonio, LA; San
Gorgonio"`.

## Chart semantics

- Y-axis (elevation) is capped at **each peak's own summit** -- not a
  shared max across a comparison -- so a short peak isn't squashed by a
  taller neighbor's scale. The X-axis (temperature) *is* shared across a
  comparison, so slopes are honestly comparable.
- Each day is drawn as a **shaded band**, not a single line: it spans that
  day's min-to-max temperature at each elevation (matching the text
  report's min/max, not a single snapshot in time). Bands narrow toward
  the summit (less diurnal swing at altitude) and widen near the surface.
- Dashed reference lines mark freezing (32 F) and the summit elevation.

## Email setup

Credentials come from environment variables only -- never hardcode them.
See `emailer.py`'s docstring for the full list (`SMTP_HOST`, `SMTP_USER`,
`SMTP_PASSWORD` required; `SMTP_PORT`, `EMAIL_FROM` optional). For Gmail,
`SMTP_PASSWORD` must be an app password (requires 2-Step Verification),
not the account's normal login password.

**Never run a command that prints or greps `$SMTP_PASSWORD`** (or any env
var holding a secret) -- only check that it's *set*, e.g.:
```bash
python3 -c "import os; print(bool(os.environ.get('SMTP_PASSWORD')))"
```

The emailed report includes both the chart (PNG attachment) and the full
written report (daily summary + NWS text) in the body -- see
`_email_subject_and_body()` in `trail_forecast.py`.

## Gotchas learned the hard way

- Open-Meteo's geocoder doesn't expand "Mt" to "Mount", and returns **zero**
  results for some abbreviated queries -- `geocode.py`'s fallback logic
  must run even when the *first* search comes back completely empty, not
  only when it returns non-terrain results.
- Freezing level and elevation from Open-Meteo come back in meters; this
  app displays everything in feet/Fahrenheit (`* 3.28084` for ft, and
  `temperature_unit=fahrenheit` requested directly from the API).
