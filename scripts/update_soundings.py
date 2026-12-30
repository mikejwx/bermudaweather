import matplotlib

matplotlib.use("Agg")

import datetime as dt
import html
import logging
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote

import matplotlib.dates as mdates
import matplotlib.patheffects as path_effects
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests


REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
DOCS_DIR = REPO_ROOT / "docs"
USER_AGENT_HEADERS = {"User-Agent": "BermudaWeatherBot/2.0"}
WYOMING_SOUNDING_URL = "https://weather.uwyo.edu/wsgi/sounding"
PRESSURE_LEVELS = [1000, 850, 700, 500]
PROFILE_FIELDS = [
    "PRES",
    "HGHT",
    "TEMP",
    "DWPT",
    "RELH",
    "MIXR",
    "DRCT",
    "SKNT",
    "THTA",
    "THTE",
    "THTV",
]
PROFILE_EXTRA_FIELDS = ["DWPT", "RELH", "MIXR", "THTA", "THTE", "THTV"]
INDEX_COLUMNS = [
    "Showalter",
    "Lifted",
    "SWEAT",
    "K-index",
    "TotalTotals",
    "CAPE",
    "CIN",
    "BRN",
    "Plcl",
    "MLtheta",
    "MLq",
    "thickness",
    "PWAT",
]
INDEX_LABELS = {
    "Showalter index": "Showalter",
    "Lifted index": "Lifted",
    "SWEAT index": "SWEAT",
    "K index": "K-index",
    "Totals totals index": "TotalTotals",
    "Convective Available Potential Energy": "CAPE",
    "Convective Inhibition": "CIN",
    "Bulk Richardson Number": "BRN",
    "Pres [hPa] of the Lifted Condensation Level": "Plcl",
    "Mean mixed layer potential temperature": "MLtheta",
    "Mean mixed layer mixing ratio": "MLq",
    "1000 hPa to 500 hPa thickness": "thickness",
    "Precipitable water [mm] for entire sounding": "PWAT",
}
SOUNDING_COLUMNS = (
    INDEX_COLUMNS
    + ["date", "timestamp"]
    + [
        f"{prefix}{level:04d}"
        for level in PRESSURE_LEVELS
        for prefix in ("T", "Z", "D", "U")
    ]
    + [
        f"{field}{level:04d}"
        for level in PRESSURE_LEVELS
        for field in PROFILE_EXTRA_FIELDS
    ]
)
EPS = 0.018 / 0.0289
LOGGER = logging.getLogger(__name__)


def _deduplicate_soundings(data: pd.DataFrame) -> pd.DataFrame:
    if data.empty:
        return data

    time_column = "timestamp" if "timestamp" in data.columns else "date"
    if time_column not in data.columns:
        raise ValueError("Sounding data must contain a date or timestamp column")

    key_columns = [time_column]
    pressure_column = next(
        (column for column in ("pressure", "level", "PRES") if column in data.columns),
        None,
    )
    if pressure_column:
        key_columns.append(pressure_column)
    result = data.drop_duplicates(subset=key_columns, keep="last").copy()
    result["_sort_time"] = pd.to_datetime(result[time_column], errors="raise")
    result = result.sort_values("_sort_time").drop(columns="_sort_time")
    return result.reset_index(drop=True)


def _read_sounding_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=SOUNDING_COLUMNS)
    data = pd.read_csv(path)
    if "date" not in data.columns:
        raise ValueError(f"{path} is missing its date column")
    data["date"] = pd.to_datetime(data["date"], format="%Y-%m-%d").dt.strftime(
        "%Y-%m-%d"
    )
    if "timestamp" not in data.columns:
        data["timestamp"] = data["date"] + " 12:00:00"
    else:
        timestamps = pd.to_datetime(data["timestamp"], errors="raise")
        if not timestamps.dt.hour.isin((0, 12)).all() or not (
            timestamps.dt.minute.eq(0) & timestamps.dt.second.eq(0)
        ).all():
            raise ValueError(f"{path} contains a non-00Z/12Z sounding timestamp")
        if not timestamps.dt.strftime("%Y-%m-%d").eq(data["date"]).all():
            raise ValueError(f"{path} contains dates that do not match timestamps")
        data["timestamp"] = timestamps.dt.strftime("%Y-%m-%d %H:%M:%S")
    return _deduplicate_soundings(data)


class _SoundingHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows = []
        self.text_parts = []
        self.current_row = None
        self.current_cell = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self.current_row = []
            self.text_parts.append("\n")
        elif tag in ("td", "th"):
            self.current_cell = []
            self.text_parts.append("\t")
        elif tag == "br":
            self.text_parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.text_parts.append(data)
        if self.current_cell is not None:
            self.current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self.current_cell is not None:
            if self.current_row is not None:
                self.current_row.append(" ".join(self.current_cell).strip())
            self.current_cell = None
        elif tag == "tr" and self.current_row is not None:
            self.rows.append(self.current_row)
            self.current_row = None
            self.text_parts.append("\n")


def _profile_rows(body: str) -> tuple[list[list[str]], list[str]]:
    parser = _SoundingHTMLParser()
    parser.feed(body)
    text = html.unescape("".join(parser.text_parts))
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    rows = []
    for row in parser.rows:
        if len(row) == 1:
            rows.extend(
                [line.split() for line in row[0].splitlines() if line.split()]
            )
        elif row:
            rows.append(row)
    if not rows:
        rows = [line.split() for line in lines]
    return rows, lines


def _header_fields(row: list[str]) -> list[str]:
    fields = []
    for value in row:
        matches = re.findall(r"[A-Z]+", value.upper())
        fields.append(matches[0] if matches else "")
    return fields


def _parse_wyoming_response(
    body: str, sounding_datetime: dt.datetime
) -> dict | None:
    if not body.strip():
        return None

    rows, lines = _profile_rows(body)
    header_index = next(
        (
            index
            for index, row in enumerate(rows)
            if all(field in _header_fields(row) for field in PROFILE_FIELDS)
        ),
        None,
    )
    if header_index is None:
        return None

    header = _header_fields(rows[header_index])
    profile_by_pressure = {}
    for row in rows[header_index + 1 :]:
        fields = row
        if len(fields) == 1:
            fields = fields[0].split()
        if len(fields) < len(header):
            continue
        try:
            values = {
                name: float(value)
                for name, value in zip(header, fields)
                if name in PROFILE_FIELDS
            }
        except ValueError:
            continue
        if not all(name in values for name in PROFILE_FIELDS):
            continue
        pressure = values["PRES"]
        if pressure > 400:
            profile_by_pressure[pressure] = values

    selected_levels = {}
    for pressure, values in profile_by_pressure.items():
        rounded_pressure = int(round(pressure))
        if rounded_pressure in PRESSURE_LEVELS:
            selected_levels[rounded_pressure] = values
    if any(level not in selected_levels for level in PRESSURE_LEVELS):
        return None

    body_text = "\n".join(lines)
    parsed_indices = {}
    number_pattern = r"([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][-+]?\d+)?)"
    for source_label in INDEX_LABELS:
        match = re.search(
            rf"{re.escape(source_label)}\s*:\s*{number_pattern}",
            body_text,
            flags=re.IGNORECASE,
        )
        if match:
            parsed_indices[source_label] = float(match.group(1))
    if any(label not in parsed_indices for label in INDEX_LABELS):
        return None

    record = {
        output_column: parsed_indices[source_label]
        for source_label, output_column in INDEX_LABELS.items()
    }
    record["date"] = sounding_datetime.strftime("%Y-%m-%d")
    record["timestamp"] = sounding_datetime.strftime("%Y-%m-%d %H:%M:%S")
    for pressure, values in selected_levels.items():
        record[f"T{pressure:04d}"] = values["TEMP"]
        record[f"Z{pressure:04d}"] = values["HGHT"]
        record[f"D{pressure:04d}"] = values["DRCT"]
        record[f"U{pressure:04d}"] = values["SKNT"]
        for field in PROFILE_EXTRA_FIELDS:
            record[f"{field}{pressure:04d}"] = values[field]
    return record


def _request_wyoming_sounding(sounding_datetime: dt.datetime) -> dict | None:
    datetime_query = quote(
        sounding_datetime.strftime("%Y-%m-%d %H:00:00"),
        safe=":",
    )
    url = (
        f"{WYOMING_SOUNDING_URL}?datetime={datetime_query}"
        "&id=78016&src=FM35&type=TEXT%3ALIST"
    )
    try:
        response = requests.get(url, headers=USER_AGENT_HEADERS, timeout=45)
        response.raise_for_status()
    except requests.RequestException as exc:
        LOGGER.warning(
            "Unable to fetch Bermuda sounding for %s UTC: %s",
            sounding_datetime.strftime("%Y-%m-%d %H00Z"),
            exc,
        )
        return None

    if not response.text.strip() or "Can't get 78016" in response.text:
        LOGGER.warning(
            "No Bermuda sounding is posted for %s UTC",
            sounding_datetime.strftime("%Y-%m-%d %H00Z"),
        )
        return None
    record = _parse_wyoming_response(response.text, sounding_datetime)
    if record is None:
        LOGGER.warning(
            "Incomplete Bermuda sounding response for %s UTC; skipping",
            sounding_datetime.strftime("%Y-%m-%d %H00Z"),
        )
    return record


def fetch_wyoming_soundings() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    daily_file = DATA_DIR / "daily_sounding.csv"
    data = _read_sounding_csv(daily_file)
    now_utc = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    if data.empty:
        first_datetime = dt.datetime(1979, 1, 1, 0)
    else:
        latest_datetime = pd.to_datetime(data["timestamp"]).max().to_pydatetime()
        first_datetime = max(
            dt.datetime(1979, 1, 1, 0),
            latest_datetime - dt.timedelta(days=2),
        )

    latest_cycle_hour = 12 if now_utc.hour >= 12 else 0
    last_datetime = now_utc.replace(
        hour=latest_cycle_hour, minute=0, second=0, microsecond=0
    )
    new_records = []
    current_date = first_datetime.date()
    while current_date <= last_datetime.date():
        for cycle_hour in (0, 12):
            sounding_datetime = dt.datetime.combine(
                current_date, dt.time(hour=cycle_hour)
            )
            if first_datetime <= sounding_datetime <= last_datetime:
                LOGGER.info(
                    "Fetching Bermuda %02dZ sounding for %s",
                    cycle_hour,
                    current_date,
                )
                record = _request_wyoming_sounding(sounding_datetime)
                if record is not None:
                    new_records.append(record)
        current_date += dt.timedelta(days=1)

    if new_records:
        data = pd.concat((data, pd.DataFrame(new_records)), ignore_index=True)
    data = _deduplicate_soundings(data)
    data.to_csv(daily_file, index=False)
    LOGGER.info("Saved %s unique sounding timestamps to %s", len(data), daily_file)


def _specific_humidity(temperature_c: np.ndarray, pressure_hpa: float) -> np.ndarray:
    temperature_k = temperature_c + 273.15
    coefficients = (
        0.6105851e3,
        0.4440316e2,
        0.1430341e1,
        0.2641412e-1,
        0.2995057e-3,
        0.2031998e-5,
        0.6936113e-8,
        0.2564861e-11,
        -0.3704404e-13,
    )
    c0, c1, c2, c3, c4, c5, c6, c7, c8 = coefficients
    saturation_pressure = c0 + temperature_c * (
        c1
        + temperature_c
        * (
            c2
            + temperature_c
            * (
                c3
                + temperature_c
                * (
                    c4
                    + temperature_c
                    * (
                        c5
                        + temperature_c
                        * (c6 + temperature_c * (c7 + temperature_c * c8))
                    )
                )
            )
        )
    )
    vapor_pressure = saturation_pressure / 100.0
    humidity = vapor_pressure * EPS / (
        pressure_hpa - vapor_pressure * (1 - EPS)
    )
    return np.where(temperature_k < 193.15, 0.0, humidity)


def _sounding_qc_mask(data: pd.DataFrame) -> pd.Series:
    numeric_columns = [
        column for column in data.columns if column not in ("date", "timestamp")
    ]
    numeric = data[numeric_columns].apply(pd.to_numeric, errors="coerce")
    required = INDEX_COLUMNS + [
        f"{prefix}{level:04d}"
        for level in PRESSURE_LEVELS
        for prefix in ("T", "Z", "D", "U")
    ]
    complete = numeric[required].notna().all(axis=1)

    temperature_1000 = numeric["T1000"]
    q_1000 = _specific_humidity(temperature_1000.to_numpy(), 1000.0) * 1000
    pwat_max = q_1000 * 7.5 * 0.7 * 0.5
    rejected = ~complete
    rejected |= np.column_stack(
        [
            numeric[f"U{level:04d}"].to_numpy()
            > (250 - 50) * (1017 - level) / (1017 - 250) + 50
            for level in PRESSURE_LEVELS
        ]
    ).any(axis=1)
    rejected |= (numeric["PWAT"] <= 0).to_numpy()
    rejected |= (numeric["MLq"] < 0.3 * q_1000)
    rejected |= (numeric["MLq"] > q_1000)
    rejected |= (numeric["PWAT"] > pwat_max)
    rejected |= np.column_stack(
        [
            numeric[f"T{level:04d}"].to_numpy()
            > 35 - 0.0065 * 100 * (1017 - level) / 9.81
            for level in PRESSURE_LEVELS
        ]
    ).any(axis=1)
    rejected |= np.column_stack(
        [
            numeric[f"T{level:04d}"].to_numpy()
            < 4 - 0.0065 * 100 * (1017 - level) / 9.81
            for level in PRESSURE_LEVELS
        ]
    ).any(axis=1)
    rejected |= (numeric["MLtheta"] > temperature_1000 + 273.15 + 1)
    rejected |= (numeric["MLtheta"] < temperature_1000 + 273.15 - 1)
    rejected |= (numeric["thickness"] > 5900)
    rejected |= (numeric["thickness"] < 5300)
    return pd.Series(~np.asarray(rejected), index=data.index)


def _plot_qc_completeness(raw_dates: pd.Series, qc_dates: pd.Series) -> None:
    if raw_dates.empty:
        return
    raw_dates = raw_dates.drop_duplicates()
    qc_dates = qc_dates.drop_duplicates()
    raw_counts = raw_dates.dt.to_period("M").value_counts().sort_index()
    qc_counts = qc_dates.dt.to_period("M").value_counts().sort_index()
    months = raw_counts.index.union(qc_counts.index).sort_values()
    expected = np.array(
        [pd.Period(month, freq="M").days_in_month for month in months], dtype=float
    )
    raw_percent = (
        raw_counts.reindex(months, fill_value=0).to_numpy() / expected * 100
    )
    qc_percent = qc_counts.reindex(months, fill_value=0).to_numpy() / expected * 100

    plt.figure()
    plt.plot(months.to_timestamp(), raw_percent, color="grey", label="Raw")
    plt.plot(months.to_timestamp(), qc_percent, color="black", label="Quality controlled")
    plt.xlabel("Year")
    plt.ylabel("Completeness (%)")
    plt.title(
        "Sounding completeness "
        f"({months[0].strftime('%b %Y')} - {months[-1].strftime('%b %Y')})"
    )
    plt.ylim(bottom=0, top=100)
    plt.legend(loc="lower right")
    plt.grid(axis="x", linestyle=":")
    plt.savefig(DOCS_DIR / "sounding_qc_score.png", bbox_inches="tight")
    plt.close("all")


def qc_soundings() -> None:
    raw_file = DATA_DIR / "daily_sounding.csv"
    qc_file = DATA_DIR / "daily_sounding_qc.csv"
    raw = _read_sounding_csv(raw_file)
    if raw.empty:
        pd.DataFrame(columns=SOUNDING_COLUMNS).to_csv(qc_file, index=False)
        print("No sounding observations available for quality control")
        return

    raw_dates = pd.to_datetime(raw["date"], format="%Y-%m-%d").drop_duplicates()
    accepted = raw.loc[_sounding_qc_mask(raw)].copy()
    accepted = _deduplicate_soundings(accepted)
    accepted.to_csv(qc_file, index=False)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    qc_dates = pd.to_datetime(accepted["date"]).drop_duplicates()
    _plot_qc_completeness(raw_dates, qc_dates)
    print(f"Saved {len(accepted)} quality-controlled soundings to {qc_file}")


def _climatology_percentiles(
    daily: pd.DataFrame, column: str, sample_year: list[dt.datetime]
) -> dict[int, np.ndarray]:
    values = {percentile: np.full(365, np.nan) for percentile in (10, 25, 50, 75, 90)}
    dates = pd.to_datetime(daily["date"])
    years = dates.dt.year
    for index, sample_date in enumerate(sample_year):
        matches = (
            dates.dt.month.eq(sample_date.month)
            & dates.dt.day.eq(sample_date.day)
            & years.between(1991, 2020)
        )
        observations = pd.to_numeric(daily.loc[matches, column], errors="coerce")
        observations = observations[np.isfinite(observations)]
        if not observations.empty:
            for percentile, value in zip(
                values, np.nanpercentile(observations, list(values))
            ):
                values[percentile][index] = value
    return values


def _rolling_climatology(values: np.ndarray) -> np.ndarray:
    result = np.full_like(values, np.nan, dtype=float)
    for index in range(len(values)):
        window = values[np.arange(index - 15, index + 16) % len(values)]
        if np.isfinite(window).any():
            result[index] = np.nanmean(window)
    return result


def _plot_sounding_climatology(daily: pd.DataFrame, current_year: int) -> None:
    sample_year = [dt.datetime(2001, 1, 1) + dt.timedelta(days=i) for i in range(365)]
    plot_dates = [day.replace(year=current_year) for day in sample_year]
    labels = {
        "Showalter": "Showalter Index",
        "Lifted": "Lifted Index ($^{\\circ}$C)",
        "SWEAT": "SWEAT Index",
        "K-index": "K-index",
        "TotalTotals": "Total Totals",
        "CAPE": "Convective Available Potential Energy (J/kg)",
        "CIN": "Convective Inhibition (J/kg)",
        "BRN": "Bulk Richardson Number",
        "Plcl": "Pressure of the Lifting Condensation Level (hPa)",
        "MLtheta": "Mixed Layer Mean Potential Temperature (K)",
        "MLq": "Mixed Layer Mean Mixing Ratio (g/kg)",
        "thickness": "1000-500 hPa thickness (m)",
        "PWAT": "Precipitable Water (mm)",
    }
    for level in PRESSURE_LEVELS:
        labels[f"T{level:04d}"] = f"Temperature at {level} hPa ($^\\circ$C)"
        labels[f"Z{level:04d}"] = f"Geopotential Height at {level} hPa (m)"
        labels[f"U{level:04d}"] = f"Wind Speed at {level} hPa (kts)"
        labels[f"D{level:04d}"] = f"Wind Direction at {level} hPa ($^\\circ$)"

    dates = pd.to_datetime(daily["date"])
    current_daily = daily.loc[dates.dt.year.eq(current_year)].copy()
    current_daily["date"] = pd.to_datetime(current_daily["date"])
    plot_columns = set(INDEX_COLUMNS)
    plot_columns.update(
        f"{prefix}{level:04d}"
        for level in PRESSURE_LEVELS
        for prefix in ("T", "Z", "D", "U")
    )
    for column in daily.columns:
        if column not in plot_columns or column.startswith("D"):
            continue
        climatology = _climatology_percentiles(daily, column, sample_year)
        tenth = _rolling_climatology(climatology[10])
        lower = _rolling_climatology(climatology[25])
        median = _rolling_climatology(climatology[50])
        upper = _rolling_climatology(climatology[75])
        ninetieth = _rolling_climatology(climatology[90])
        current_values = pd.to_numeric(current_daily[column], errors="coerce")
        finite = np.concatenate(
            (
                tenth[np.isfinite(tenth)],
                ninetieth[np.isfinite(ninetieth)],
                current_values[np.isfinite(current_values)],
            )
        )
        if finite.size == 0:
            continue
        ymin = np.floor(np.min(finite) / 5) * 5
        ymax = np.ceil(np.max(finite) / 5) * 5
        if ymin == ymax:
            ymin -= 5
            ymax += 5

        figure, axis = plt.subplots()
        axis.set_title(f"Bermuda 1200 UTC {column}", loc="left")
        axis.set_xlim(
            [dt.datetime(current_year, 1, 1), dt.datetime(current_year, 12, 31)]
        )
        axis.fill_between(plot_dates, lower, upper, color="grey", alpha=1 / 3)
        axis.plot(plot_dates, ninetieth, color="grey", alpha=1 / 3)
        axis.plot(plot_dates, median, color="grey", label="Median (1991-2020)")
        axis.plot(plot_dates, tenth, color="grey", alpha=1 / 3)
        axis.plot(
            current_daily["date"],
            current_values,
            color="black",
            linewidth=1.5,
            label=f"{current_year} Observations",
        )
        latest = current_daily.iloc[-1]
        latest_date = pd.to_datetime(latest["date"])
        axis.plot([latest_date], [current_values.iloc[-1]], color="red", marker="o")
        axis.xaxis.set_major_locator(mdates.MonthLocator())
        axis.xaxis.set_major_formatter(mdates.DateFormatter("1 %b\n%Y"))
        axis.set_ylabel(labels.get(column, column))
        axis.set_ylim(ymin, ymax)
        axis.grid(axis="x", linestyle=":")
        axis.legend(frameon=False, loc="upper left")
        axis.text(
            dt.datetime(current_year, 1, 1),
            ymax,
            f"Period of Record: 1979-{current_year - 1}",
            fontsize="x-small",
            color="grey",
            va="top",
        )
        axis.text(
            dt.datetime(current_year, 12, 31),
            ymax,
            f"{latest_date:%d %b}: {current_values.iloc[-1]:.1f}",
            va="top",
            ha="right",
            weight="bold",
            fontsize=8,
        )
        if column == "K-index":
            axis.axhline(30, color="lightgrey", linestyle=":")
            axis.axhline(40, color="lightgrey", linestyle=":")
        elif column == "Lifted":
            axis.axhline(0, color="cyan", linestyle=":")
            axis.axhline(-3, color="gold", linestyle=":")
            axis.axhline(-6, color="orange", linestyle=":")
            axis.axhline(-9, color="red", linestyle=":")
            axis.text(
                plot_dates[0],
                ymax,
                "Stability thresholds",
                color="black",
                path_effects=[path_effects.withStroke(linewidth=2, foreground="white")],
            )
        plt.savefig(
            DOCS_DIR / f"latest_climo_{column}.png",
            bbox_inches="tight",
        )
        plt.close("all")

    _plot_wind_direction_climatology(daily, current_daily, current_year, labels)


def _plot_wind_direction_climatology(
    daily: pd.DataFrame,
    current_daily: pd.DataFrame,
    current_year: int,
    labels: dict[str, str],
) -> None:
    day_of_year = pd.to_datetime(daily["date"]).dt.dayofyear
    direction_breaks = np.arange(11.25, 371.26, 22.5)
    month_breaks = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 366])
    for column in (name for name in daily.columns if name.startswith("D")):
        directions = pd.to_numeric(daily[column], errors="coerce")
        valid = directions.notna()
        adjusted_directions = np.where(
            directions[valid] > 11.25, directions[valid], directions[valid] + 360
        )
        counts, x_edges, y_edges = np.histogram2d(
            day_of_year[valid],
            adjusted_directions,
            bins=[month_breaks, direction_breaks],
            density=True,
        )
        figure, axis = plt.subplots()
        image = axis.pcolormesh(x_edges, y_edges, counts.T, cmap="Greys")
        colorbar = figure.colorbar(image, ax=axis, label="Probability Density")
        colorbar.set_ticks([np.nanmin(counts), np.nanmax(counts)])
        current_dates = pd.to_datetime(current_daily["date"])
        current_directions = pd.to_numeric(current_daily[column], errors="coerce")
        current_adjusted = np.where(
            current_directions > 11.25, current_directions, current_directions + 360
        )
        axis.plot(
            current_dates.dt.dayofyear,
            current_adjusted,
            color="blue",
            linestyle="None",
            marker=".",
        )
        latest = current_daily.iloc[-1]
        latest_direction = float(latest[column])
        if latest_direction <= 11.25:
            latest_direction += 360
        axis.plot(
            [pd.to_datetime(latest["date"]).dayofyear],
            [latest_direction],
            color="red",
            marker="o",
            linestyle="None",
        )
        axis.set_title(f"Bermuda 1200 UTC {column}", loc="left")
        axis.set_xticks(0.5 * (month_breaks[1:] + month_breaks[:-1]))
        axis.set_xticklabels(
            ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        )
        axis.set_yticks(0.5 * (direction_breaks[1:] + direction_breaks[:-1]))
        axis.set_yticklabels(
            ["NNE", "NE", "ENE", "E", "ESE", "SE", "SSE", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW", "N"]
        )
        axis.set_ylabel(labels[column])
        plt.savefig(DOCS_DIR / f"latest_climo_{column}.png", bbox_inches="tight")
        plt.close("all")


def generate_sounding_climatology() -> None:
    qc_file = DATA_DIR / "daily_sounding_qc.csv"
    daily = _read_sounding_csv(qc_file)
    if daily.empty:
        print("No quality-controlled soundings available for climatology")
        return
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    daily = _deduplicate_soundings(daily)
    timestamps = pd.to_datetime(daily["timestamp"])
    daily = daily.loc[timestamps.dt.hour.eq(12)].copy()
    if daily.empty:
        LOGGER.warning("No quality-controlled 12Z soundings are available to plot")
        return
    current_year = pd.to_datetime(daily["date"]).max().year
    _plot_sounding_climatology(daily, current_year)


if __name__ == "__main__":
    fetch_wyoming_soundings()
    qc_soundings()
    generate_sounding_climatology()
