"""
Renders the trail report chart: temperature vs. elevation (top row) and
precipitation vs. elevation (bottom row), one column per peak. Temperature
is drawn as a shaded band per forecast day (that day's min-to-max at each
elevation); precipitation is a line per day sampled at several elevations
via Open-Meteo's elevation override, since it isn't a per-pressure-level
quantity the way temperature is. Always renders both metrics together --
that's the report, not an option.
"""
import io

import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

# Validated categorical palette in its fixed, CVD-safe order -- never
# cycled or reassigned per render (dataviz skill, references/palette.md).
SERIES_COLORS = ["#2a78d6", "#008300", "#e87ba4", "#eda100", "#1baf7a", "#eb6834", "#4a3aa7", "#e34948"]
REFERENCE_COLOR = "#8a8a86"
TEXT_COLOR = "#52514e"
GRID_COLOR = "#d8d8d5"


def _visible_temps(profiles: list[dict], summit_ft: float | None) -> list[float]:
    temps = []
    for day in profiles:
        for elev, tmin, tmax in day["points"]:
            if summit_ft is None or elev <= summit_ft:
                temps.append(tmin)
                temps.append(tmax)
    return temps


def _visible_precip(profiles: list[dict]) -> list[float]:
    return [precip for day in profiles for _, precip in day["points"]]


def _draw_summit_reference_horizontal(ax, summit_ft: float | None) -> None:
    """For charts with elevation on the y-axis."""
    if summit_ft is None:
        return
    ax.axhline(summit_ft, color=REFERENCE_COLOR, linestyle="--", linewidth=1)
    # x in axes-fraction, y in data coords, so the label sits at the right
    # edge of the panel but at this peak's own summit height -- correct
    # whether that's the top of the frame or partway down it.
    ax.annotate(
        f"summit ({summit_ft:.0f} ft)", xy=(0.98, summit_ft), xycoords=ax.get_yaxis_transform(),
        xytext=(0, -4), textcoords="offset points",
        fontsize=8, color=TEXT_COLOR, va="top", ha="right",
    )


def _draw_summit_reference_vertical(ax, summit_ft: float | None) -> None:
    """For charts with elevation on the x-axis."""
    if summit_ft is None:
        return
    ax.axvline(summit_ft, color=REFERENCE_COLOR, linestyle="--", linewidth=1)
    # x in data coords, y in axes-fraction, so the label sits near the top
    # of the panel but at this peak's own summit position on the x-axis.
    ax.annotate(
        f"summit ({summit_ft:.0f} ft)", xy=(summit_ft, 0.98), xycoords=ax.get_xaxis_transform(),
        xytext=(-4, -4), textcoords="offset points",
        fontsize=8, color=TEXT_COLOR, va="top", ha="right",
    )


def _finish_axes(ax, title: str, xlabel: str, ylabel: str | None) -> None:
    ax.set_xlabel(xlabel, color=TEXT_COLOR)
    if ylabel is not None:
        ax.set_ylabel(ylabel, color=TEXT_COLOR)
    ax.set_title(title, color=TEXT_COLOR)
    ax.grid(True, color=GRID_COLOR, linewidth=0.8)
    ax.legend(loc="best", fontsize=8, frameon=False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.tick_params(colors=TEXT_COLOR)


def _draw_temp(
    ax, profiles: list[dict], place: dict, title: str,
    x_range: tuple[float, float] | None = None, show_ylabel: bool = True,
) -> None:
    # A shaded band per day (min-to-max temperature at each elevation)
    # rather than a single line, since the daily summary elsewhere in the
    # app reports a min/max range too -- a single line would understate
    # how much temperature swings at a given elevation over the day.
    for i, day in enumerate(profiles):
        color = SERIES_COLORS[i % len(SERIES_COLORS)]
        elevations = [p[0] for p in day["points"]]
        temp_mins = [p[1] for p in day["points"]]
        temp_maxs = [p[2] for p in day["points"]]
        ax.fill_betweenx(
            elevations, temp_mins, temp_maxs,
            color=color, alpha=0.25, edgecolor=color, linewidth=1.2, label=day["date"],
        )

    summit_ft = place.get("elevation_ft")
    ax.set_ylim(0, summit_ft)

    if x_range is not None:
        ax.set_xlim(*x_range)
    else:
        visible_temps = _visible_temps(profiles, summit_ft)
        if visible_temps:
            margin = (max(visible_temps) - min(visible_temps)) * 0.05 or 1
            ax.set_xlim(min(visible_temps) - margin, max(visible_temps) + margin)

    ax.axvline(32, color=REFERENCE_COLOR, linestyle="--", linewidth=1)
    ax.annotate(
        "freezing (32 F)", (32, ax.get_ylim()[0]),
        xytext=(4, 6), textcoords="offset points", fontsize=8, color=TEXT_COLOR,
    )
    _draw_summit_reference_horizontal(ax, summit_ft)
    _finish_axes(ax, title, "Temperature (F)", "Elevation (ft)" if show_ylabel else None)


def _draw_precip(
    ax, profiles: list[dict], place: dict, title: str,
    y_range: tuple[float, float] | None = None, show_ylabel: bool = True,
) -> None:
    # Elevation on the x-axis here (unlike the temperature chart) -- this
    # one reads more naturally as "precipitation rising with elevation"
    # left to right than as a vertical profile.
    for i, day in enumerate(profiles):
        color = SERIES_COLORS[i % len(SERIES_COLORS)]
        elevations = [p[0] for p in day["points"]]
        precips = [p[1] for p in day["points"]]
        ax.plot(elevations, precips, color=color, linewidth=2, marker="o", markersize=5, label=day["date"])

    summit_ft = place.get("elevation_ft")
    ax.set_xlim(0, summit_ft)

    if y_range is not None:
        ax.set_ylim(*y_range)
    else:
        visible_precip = _visible_precip(profiles)
        if visible_precip:
            lo, hi = min(visible_precip), max(visible_precip)
            margin = (hi - lo) * 0.05 or 1
            ax.set_ylim(max(0, lo - margin), hi + margin)

    _draw_summit_reference_vertical(ax, summit_ft)
    _finish_axes(ax, title, "Elevation (ft)", "Precipitation (mm)" if show_ylabel else None)


def _populate_report_figure(fig, entries: list[tuple[list[dict], list[dict], dict]]) -> None:
    """
    entries: a list of (temp_profiles, precip_profiles, place) tuples, one
    per mountain. Elevation is capped at each peak's own summit (not a
    shared max), so a short peak isn't squashed by a taller neighbor's
    scale. Temperature and precipitation are each shared across peaks in
    their own row, so a given x-position means the same value in every
    column of that row.
    """
    n = len(entries)

    all_temps = [
        temp for temp_profiles, _, place in entries
        for temp in _visible_temps(temp_profiles, place.get("elevation_ft"))
    ]
    temp_x_range = None
    if all_temps:
        margin = (max(all_temps) - min(all_temps)) * 0.05 or 1
        temp_x_range = (min(all_temps) - margin, max(all_temps) + margin)

    all_precip = [precip for _, precip_profiles, _ in entries for precip in _visible_precip(precip_profiles)]
    precip_y_range = None
    if all_precip:
        lo, hi = min(all_precip), max(all_precip)
        margin = (hi - lo) * 0.05 or 1
        precip_y_range = (max(0, lo - margin), hi + margin)

    # No grid-wide sharex/sharey: the two rows now have different axis
    # orientations (temperature row has elevation on y, precipitation row
    # has it on x), so each axis's range is instead set explicitly below
    # to match across peaks within its own row.
    axes = fig.subplots(2, n, squeeze=False)
    for col, (temp_profiles, precip_profiles, place) in enumerate(entries):
        name = place["name"]
        _draw_temp(
            axes[0][col], temp_profiles, place, title=f"{name} -- Temperature",
            x_range=temp_x_range, show_ylabel=(col == 0),
        )
        _draw_precip(
            axes[1][col], precip_profiles, place, title=f"{name} -- Precipitation",
            y_range=precip_y_range, show_ylabel=(col == 0),
        )
    fig.suptitle("Temperature & Precipitation vs. Elevation", color=TEXT_COLOR)
    fig.set_size_inches(6 * n, 11)
    fig.tight_layout()


def _figure_to_png_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
    return buf.getvalue()


def png_bytes_report(entries: list[tuple[list[dict], list[dict], dict]]) -> bytes:
    """
    Renders the report chart(s) to PNG bytes without displaying it. Uses a
    bare Figure rather than pyplot's plt.subplots(), which would register
    the figure in pyplot's global state -- harmless standalone, but a
    figure left open there while the GUI also has one embedded via
    embed_report_in_tk can hang the Tk event loop.
    """
    fig = Figure()
    _populate_report_figure(fig, entries)
    return _figure_to_png_bytes(fig)


def show_report(entries: list[tuple[list[dict], list[dict], dict]]) -> None:
    """Opens the report chart(s) in its own window and blocks until closed."""
    fig = plt.figure()
    _populate_report_figure(fig, entries)
    plt.show()


def embed_report_in_tk(entries: list[tuple[list[dict], list[dict], dict]], master) -> None:
    """Embeds the report chart(s) as a Tk canvas inside an existing Tkinter widget."""
    fig = Figure()
    _populate_report_figure(fig, entries)
    canvas = FigureCanvasTkAgg(fig, master=master)
    canvas.draw()
    canvas.get_tk_widget().pack(fill="both", expand=True)
