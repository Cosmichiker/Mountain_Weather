"""
Combines Open-Meteo (primary, global, numeric) with NWS (secondary, US-only,
human-written text) into a single trail-conditions report.

Usage:
    python trail_forecast.py "Mount Rainier" --days 5

Run with no arguments to be prompted for a location via a dialog box
instead (e.g. when launched by double-click or an IDE's Run button).
"""
import argparse
import smtplib

import requests

import elevation_profile
import emailer
import geocode
import nws
import open_meteo
import plot
import precipitation_profile


def get_trail_forecast(lat: float, lon: float, days: int = 5) -> dict:
    """
    Returns {"daily": [...], "nws_periods": [...] or None}.
    "daily" comes from Open-Meteo and always present.
    "nws_periods" comes from NWS and is None outside US coverage.
    """
    result = open_meteo.get_forecast(lat, lon, days=days)

    try:
        result["nws_periods"] = nws.get_forecast(lat, lon)
    except (nws.NotCoveredError, requests.HTTPError):
        result["nws_periods"] = None

    return result


def format_header(place: dict) -> str:
    location_label = f"{place['name']}, {place['admin1'] or place['country']}"
    elevation = place["elevation_ft"]
    elevation_str = f" ({elevation:.0f} ft)" if elevation is not None else ""
    return f"Forecast for {location_label}{elevation_str} [{place['latitude']}, {place['longitude']}]"


def format_report(forecast: dict) -> str:
    lines = ["=== Daily summary (Open-Meteo) ==="]
    for day in forecast["daily"]:
        freezing_level = day["freezing_level_ft"]
        freezing_level_str = f"{freezing_level:.0f} ft" if freezing_level is not None else "n/a"
        lines.append(
            f"{day['date']}: "
            f"{day['temp_min_f']:.0f} to {day['temp_max_f']:.0f} F, "
            f"rain {day['rain_mm']:.1f} mm, snow {day['snowfall_cm']:.1f} cm, "
            f"freezing level {freezing_level_str}"
        )

    if forecast["nws_periods"] is None:
        lines.append("\n(No NWS coverage for this location -- outside the US.)")
        return "\n".join(lines)

    lines.append("\n=== NWS forecast text ===")
    for period in forecast["nws_periods"]:
        precip = period["precipitation_probability_pct"]
        precip_str = f", {precip:.0f}% precip" if precip is not None else ""
        lines.append(f"{period['name']} ({period['temperature_f']} F{precip_str}): {period['detailed_forecast']}")

    return "\n".join(lines)


def _email_subject_and_body(places: list[dict], report_text: str) -> tuple[str, str]:
    subject = "Trail forecast: " + ", ".join(p["name"] for p in places)
    body = "Temperature & precipitation vs. elevation chart attached.\n\n" + report_text
    return subject, body


def _build_report_entries(places: list[dict], days: int) -> list[tuple[list[dict], list[dict], dict]]:
    entries = []
    for place in places:
        temp_profile = elevation_profile.get_elevation_profile(place["latitude"], place["longitude"], days=days)
        summit_ft = place.get("elevation_ft")
        precip_profile = (
            precipitation_profile.get_precipitation_profile(
                place["latitude"], place["longitude"], summit_ft=summit_ft, days=days
            )
            if summit_ft is not None else []
        )
        entries.append((temp_profile, precip_profile, place))
    return entries


def run_cli(locations: list[str], days: int, show_plot: bool, email_to: str | None = None) -> None:
    parser_error_prefix = "trail_forecast.py: error: "
    places = []
    report_sections = []
    for location in locations:
        try:
            place = geocode.geocode(location)
        except (geocode.NotFoundError, requests.HTTPError) as e:
            raise SystemExit(f"{parser_error_prefix}{e}")

        header = format_header(place)
        forecast = get_trail_forecast(place["latitude"], place["longitude"], days=days)
        report = format_report(forecast)
        print(header + "\n")
        print(report)
        print()
        report_sections.append(header + "\n\n" + report)
        places.append(place)

    if not show_plot and not email_to:
        return

    entries = _build_report_entries(places, days)

    if email_to:
        png_bytes = plot.png_bytes_report(entries)
        subject, body = _email_subject_and_body(places, "\n\n".join(report_sections))
        try:
            emailer.send_plot(email_to, subject, body, png_bytes)
        except (emailer.EmailNotConfiguredError, smtplib.SMTPException, OSError) as e:
            raise SystemExit(f"{parser_error_prefix}failed to send email: {e}")
        print(f"Emailed plot to {email_to}")

    if show_plot:
        plot.show_report(entries)


def run_gui(days: int) -> None:
    import tkinter as tk
    from tkinter import messagebox, scrolledtext, simpledialog

    root = tk.Tk()
    root.withdraw()

    raw_input = simpledialog.askstring(
        "Trail Forecast",
        "Enter mountain or trailhead name(s), separated by semicolons.\n"
        "Add ', <city>' to disambiguate, e.g. 'San Antonio, LA; San Gorgonio'.",
        parent=root,
    )
    if not raw_input:
        root.destroy()
        return
    locations = [loc.strip() for loc in raw_input.split(";") if loc.strip()]

    places = []
    body_sections = []
    for location in locations:
        try:
            place = geocode.geocode(location)
        except (geocode.NotFoundError, requests.HTTPError) as e:
            messagebox.showerror("Trail Forecast", str(e), parent=root)
            root.destroy()
            return
        forecast = get_trail_forecast(place["latitude"], place["longitude"], days=days)
        body_sections.append(format_header(place) + "\n\n" + format_report(forecast))
        places.append(place)

    body = "\n\n".join(body_sections)

    root.deiconify()
    root.title("Trail Forecast -- " + ", ".join(p["name"] for p in places))

    def show_elevation_plot() -> None:
        entries = _build_report_entries(places, days)
        plot_window = tk.Toplevel(root)
        plot_window.title("Temperature & Precipitation vs. Elevation -- " + ", ".join(p["name"] for p in places))
        plot.embed_report_in_tk(entries, plot_window)

    def email_plot() -> None:
        to_address = simpledialog.askstring("Email Plot", "Send the chart to:", parent=root)
        if not to_address:
            return
        entries = _build_report_entries(places, days)
        png_bytes = plot.png_bytes_report(entries)
        subject, body_text = _email_subject_and_body(places, body)
        try:
            emailer.send_plot(to_address, subject, body_text, png_bytes)
        except (emailer.EmailNotConfiguredError, smtplib.SMTPException, OSError) as e:
            messagebox.showerror("Email Plot", f"Failed to send email: {e}", parent=root)
            return
        messagebox.showinfo("Email Plot", f"Chart emailed to {to_address}.", parent=root)

    button_row = tk.Frame(root)
    tk.Button(button_row, text="Show Plots", command=show_elevation_plot).pack(side=tk.LEFT, padx=4)
    tk.Button(button_row, text="Email Plots", command=email_plot).pack(side=tk.LEFT, padx=4)
    button_row.pack(pady=4)

    text = scrolledtext.ScrolledText(root, wrap=tk.WORD, width=100, height=35)
    text.insert(tk.END, body)
    text.configure(state=tk.DISABLED)
    text.pack(fill=tk.BOTH, expand=True)
    root.mainloop()


def main() -> None:
    parser = argparse.ArgumentParser(description="Trail-conditions weather report.")
    parser.add_argument(
        "locations",
        nargs="*",
        help=(
            "One or more mountain or trailhead names, e.g. 'Mount Rainier' or "
            "'Mount San Jacinto' 'San Gorgonio' 'Mount San Antonio'. Omit to be "
            "prompted with a dialog box. Given more than one, --plot produces a "
            "side-by-side comparison."
        ),
    )
    parser.add_argument("--days", type=int, default=5, help="Number of days for the Open-Meteo summary.")
    parser.add_argument(
        "--plot", action="store_true",
        help="Show temperature- and precipitation-vs-elevation charts after the report.",
    )
    parser.add_argument(
        "--email", metavar="ADDRESS", help="Email the charts to this address (see emailer.py for SMTP setup)."
    )
    args = parser.parse_args()

    if not args.locations:
        run_gui(days=args.days)
    else:
        run_cli(args.locations, days=args.days, show_plot=args.plot, email_to=args.email)


if __name__ == "__main__":
    main()
