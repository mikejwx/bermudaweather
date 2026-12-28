import matplotlib
matplotlib.use("Agg")  # Headless backend for GitHub Actions

from pathlib import Path
from datetime import datetime, timezone
import requests
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import FancyBboxPatch

# Paths relative to repo root
REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = REPO_ROOT / "docs"
DOCS_DIR.mkdir(parents=True, exist_ok=True)
OUT_FILE = DOCS_DIR / "latest_meteogram.png"

# L.F. Wade International Airport (TXKF)
LAT, LON = 32.3640, -64.6787
TZ = "Atlantic/Bermuda"

TIME_BLOCKS = [
    ("Morning Commute", 6, 9),
    ("Midday / Lunch", 11, 14),
    ("Evening Commute", 16, 19),
    ("Overnight", 21, 29),  # 21:00 to 05:00 next day
]

def fetch_ensemble_data():
    """Fetches hourly ensemble members across ECMWF, GFS, ICON, and GEM from Open-Meteo."""
    url = "https://ensemble-api.open-meteo.com/v1/ensemble"
    params = {
        "latitude": LAT,
        "longitude": LON,
        "hourly": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,wind_speed_10m,wind_gusts_10m,pressure_msl",
        "models": "ecmwf_ifs025,gfs_seamless,icon_seamless,gem_global",
        "wind_speed_unit": "kn",
        "forecast_days": 5,
        "timezone": TZ,
    }
    headers = {"User-Agent": "BermudaWeatherBot/2.0"}
    r = requests.get(url, params=params, headers=headers, timeout=45)
    r.raise_for_status()
    raw = r.json()["hourly"]
    times = pd.to_datetime(raw["time"])

    def extract_var(prefix):
        cols = [
            np.array(v, dtype=float)
            for k, v in raw.items()
            if k == prefix or k.startswith(f"{prefix}_member")
        ]
        return pd.DataFrame(np.column_stack(cols), index=times)

    return {
        "temp": extract_var("temperature_2m"),
        "rh": extract_var("relative_humidity_2m"),
        "feels": extract_var("apparent_temperature"),
        "precip": extract_var("precipitation"),
        "wind": extract_var("wind_speed_10m"),
        "gust": extract_var("wind_gusts_10m"),
        "mslp": extract_var("pressure_msl"),
    }

def translate_block(data, block_start, block_end):
    """Computes Bermuda-calibrated layman guidance for a single time window."""
    mask = (data["wind"].index >= block_start) & (data["wind"].index <= block_end)
    if not mask.any():
        return None

    w_sub = data["wind"].loc[mask].values
    g_sub = data["gust"].loc[mask].values
    p_sub = data["precip"].loc[mask].values
    f_sub = data["feels"].loc[mask].values

    w_p10, w_p90 = np.nanpercentile(w_sub, [10, 90])
    member_peak_gusts = np.nanmax(g_sub, axis=0)
    g_p90 = np.nanpercentile(member_peak_gusts, 90)

    member_rain_totals = np.nansum(p_sub, axis=0)
    rain_prob = np.mean(member_rain_totals > 0.25) * 100.0
    feels_med = np.nanmedian(f_sub)

    if w_p90 < 5 and g_p90 < 10:
        wind_txt = "Calm winds"
        card_bg = "#eef7f1"
    elif w_p90 < 20 and g_p90 < 34:
        wind_txt = "Light breeze — smooth ferry & scooter"
        card_bg = "#eef7f1"
    elif w_p90 < 27 and g_p90 < 41:
        wind_txt = "Breezy — choppy seas"
        card_bg = "#f4f8fc"
    elif w_p90 < 34 and g_p90 < 48:
        wind_txt = "Very windy — choppy seas, difficulty riding"
        card_bg = "#fff7e6"
    elif w_p90 < 48 and g_p90 < 64:
        wind_txt = "Gale conditions — locally disruptive conditions, secure loose items"
        card_bg = "#fdecea"
    elif w_p90 < 64 and g_p90 < 82:
        wind_txt = "Storm-force winds — isolated power outages, tree damage, widespread disruption"
        card_bg = "#fbe4e6"
    else:
        wind_txt = "Hurricane-force winds — widespread power outages, structural damage, life-threatening conditions"
        card_bg = "#fbe4e6"

    
    if g_p90 > 34:
        rain_gear = "rain coat"
    else:
        rain_gear = "umbrella"
    
    if rain_prob < 5:
        rain_txt = f"Dry ({rain_prob:.0f}%) — no rain gear needed"
    elif rain_prob < 30:
        rain_txt = f"Rain unlikely ({rain_prob:.0f}%) — pack {rain_gear}, just in case"
    elif rain_prob < 60:
        rain_txt = f"Rain possible ({rain_prob:.0f}%) — pack {rain_gear}"
    elif rain_prob < 75:
        rain_txt = f"Rain likely ({rain_prob:.0f}%) — bring {rain_gear}"
    else:
        rain_txt = f"Rain is coming ({rain_prob:.0f}%) — have {rain_gear} ready"

    if feels_med >= 28.0:
        cloth_txt = f"Hot ({feels_med:.0f}°C) — shorts & t-shirt/seek shade"
    elif feels_med >= 24.0:
        cloth_txt = f"Warm ({feels_med:.0f}°C) — shorts & t-shirt"
    elif feels_med >= 20.0:
        cloth_txt = f"Mild ({feels_med:.0f}°C) — light sweater or layer"
    elif feels_med >= 16.0:
        cloth_txt = f"Cool ({feels_med:.0f}°C) — sweater or jacket"
    elif feels_med >= 12.0:
        cloth_txt = f"Chilly ({feels_med:.0f}°C) — jacket & long pants"
    else:
        cloth_txt = f"Cold ({feels_med:.0f}°C) — coat & warm layers"

    return {
        "wind_range": f"{w_p10:.0f}–{w_p90:.0f} kt (gusts {g_p90:.0f} kt)",
        "wind_txt": wind_txt,
        "rain_txt": rain_txt,
        "cloth_txt": cloth_txt,
        "bg": card_bg,
    }

def build_meteogram():
    print("Fetching Open-Meteo multi-model ensemble for TXKF...")
    data = fetch_ensemble_data()
    times = data["wind"].index
    start_day = times[0].normalize()

    cards = []
    for day_offset, day_label in [(0, "TODAY"), (1, "TOMORROW")]:
        day_base = start_day + pd.Timedelta(days=day_offset)
        day_str = day_base.strftime("%a %b %d")
        for label, h_start, h_end in TIME_BLOCKS:
            b_start = day_base + pd.Timedelta(hours=h_start)
            b_end = day_base + pd.Timedelta(hours=h_end)
            info = translate_block(data, b_start, b_end)
            cards.append((f"{day_label} ({day_str})", label, info))

    fig = plt.figure(figsize=(15.5, 12.5), dpi=150, facecolor="white")
    gs = fig.add_gridspec(4, 1, height_ratios=[1.6, 1.05, 1.15, 1.15], hspace=0.38)
    fig.subplots_adjust(left=0.055, right=0.945, top=0.95, bottom=0.06)

    # --- PANEL 0: LAYMAN ACTION CARDS ---
    ax_cards = fig.add_subplot(gs[0])
    ax_cards.axis("off")
    ax_cards.set_xlim(0, 4)
    ax_cards.set_ylim(0, 2)

    ax_cards.text(
        0.0, 2.05,
        "BERMUDA PRACTICAL OUTLOOK (10th–90th Percentile Consensus | L.F. Wade TXKF)",
        fontsize=11.5, fontweight="bold", color="#08306b"
    )

    for idx, (day_hdr, blk_name, info) in enumerate(cards):
        row = 1 if idx < 4 else 0
        col = idx % 4
        x0, y0 = col + 0.025, row + 0.05
        w, h = 0.95, 0.88

        bg = info["bg"] if info else "#f5f5f5"
        box = FancyBboxPatch(
            (x0, y0), w, h,
            boxstyle="round,pad=0.015,rounding_size=0.035",
            facecolor=bg, edgecolor="#cbd5e1", linewidth=1.1
        )
        ax_cards.add_patch(box)

        ax_cards.text(x0 + 0.03, y0 + h - 0.14, f"{day_hdr} • {blk_name}", fontsize=8.0, fontweight="bold", color="#1e293b")
        if info:
            ax_cards.text(x0 + 0.03, y0 + h - 0.33, f"Wind: {info['wind_range']}", fontsize=7.8, fontweight="bold", color="#0f172a")
            ax_cards.text(x0 + 0.03, y0 + h - 0.50, f"• {info['wind_txt']}", fontsize=7.4, color="#334155")
            ax_cards.text(x0 + 0.03, y0 + h - 0.66, f"• {info['rain_txt']}", fontsize=7.4, color="#334155")
            ax_cards.text(x0 + 0.03, y0 + h - 0.82, f"• {info['cloth_txt']}", fontsize=7.4, color="#334155")
        else:
            ax_cards.text(x0 + 0.03, y0 + 0.40, "Window passed", fontsize=7.8, color="#64748b")

    def pct_bands(df):
        arr = df.values
        return np.nanpercentile(arr, [10, 25, 50, 75, 90], axis=1)

    # Compute 06Z-to-06Z meteorological day boundaries (in local Atlantic/Bermuda time)
    times_utc = times.tz_localize(TZ).tz_convert("UTC")
    met_day_starts_utc = pd.date_range(
        start=times_utc[0].floor("D") - pd.Timedelta(hours=18),
        end=times_utc[-1].ceil("D") + pd.Timedelta(hours=6),
        freq="24h"
    )
    met_boundaries = [
        (t.replace(hour=6, minute=0, second=0)).tz_convert(TZ).tz_localize(None)
        for t in met_day_starts_utc
    ]
    met_boundaries = sorted(list(set(met_boundaries)))

    def apply_met_day_shading(ax):
        for i in range(len(met_boundaries) - 1):
            b0, b1 = met_boundaries[i], met_boundaries[i + 1]
            if b1 < times[0] or b0 > times[-1]:
                continue
            if i % 2 == 1:
                ax.axvspan(max(b0, times[0]), min(b1, times[-1]), color="#e2e8f0", alpha=0.45, zorder=0)
            ax.axvline(b0, color="#cbd5e1", linestyle=":", linewidth=0.9, zorder=1)

    # --- ROW 1: TEMPERATURE & RELATIVE HUMIDITY ---
    ax1 = fig.add_subplot(gs[1])
    apply_met_day_shading(ax1)
    t_p = pct_bands(data["temp"])
    rh_med = np.nanmedian(data["rh"].values, axis=1)

    ax1.fill_between(times, t_p[0], t_p[4], color="#e34a33", alpha=0.18, label="Air Temp (10th–90th Pct)", zorder=2)
    ax1.fill_between(times, t_p[1], t_p[3], color="#e34a33", alpha=0.34, label="Air Temp (25th–75th Pct)", zorder=2)
    ax1.plot(times, t_p[2], color="#b30000", linewidth=2.0, label="Median Temp (°C)", zorder=3)
    ax1.set_ylabel("Temperature (°C)", fontweight="bold", fontsize=9.5, color="#b30000")
    ax1.set_xlim(times[0], times[-1])
    ax1.grid(True, linestyle="--", alpha=0.3, zorder=1)

    ax1_rh = ax1.twinx()
    ax1_rh.plot(times, rh_med, color="b", linewidth=1, label="Median Relative Humidity (%)", zorder=3)
    ax1_rh.set_ylabel("Relative Humidity (%)", fontweight="bold", fontsize=9.5, color="b")
    ax1_rh.set_ylim(30, 100)

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax1_rh.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=4, fontsize=8, frameon=True, borderaxespad=0)

    # --- ROW 2: WIND SPEED & THRESHOLDS ---
    ax2 = fig.add_subplot(gs[2], sharex=ax1)
    apply_met_day_shading(ax2)
    w_p = pct_bands(data["wind"])
    g_p = pct_bands(data["gust"])

    ax2.fill_between(times, w_p[0], w_p[4], color="#94a3b8", alpha=0.30, label="Sustained Wind (10th–90th Pct)", zorder=2)
    ax2.fill_between(times, w_p[1], w_p[3], color="#64748b", alpha=0.45, label="Sustained Wind (25th–75th Pct)", zorder=2)
    ax2.plot(times, w_p[2], color="#000000", linewidth=2, label="Median Wind (kt)", zorder=4)
    ax2.plot(times, g_p[4], color="darkred", linestyle="--", linewidth=1.5, label="90th Pct Peak Gusts (kt)", zorder=3)

    # Wind Threshold Lines
    ax2.axhline(20, color="#1d4ed8", linestyle=":", linewidth=1, zorder=2)
    ax2.axhline(34, color="#eab308", linestyle=":", linewidth=1, zorder=2)

    peak_signal = max(np.nanmax(g_p[4]), np.nanmax(w_p[4]))
    if peak_signal >= 42:
        ax2.axhline(48, color="#f97316", linestyle=":", linewidth=1, zorder=2)
    
    if peak_signal >= 58:
        ax2.axhline(64, color="#dc2626", linestyle=":", linewidth=1, zorder=2)
    
    ax2.set_ylabel("Wind Speed (knots)", fontweight="bold", fontsize=9.5, color="#0f172a")
    ax2.set_ylim(bottom=0, top=max(38, peak_signal * 1.12))
    ax2.grid(True, linestyle="--", alpha=0.3, zorder=1)
    ax2.legend(loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=4, fontsize=8, frameon=True, borderaxespad=0)

    # --- ROW 3: CUMULATIVE PRECIPITATION (06Z-06Z ANNOTATIONS) & MSLP ---
    ax3 = fig.add_subplot(gs[3], sharex=ax1)
    apply_met_day_shading(ax3)
    cum_rain_in = data["precip"].cumsum() / 25.4
    r_p = pct_bands(cum_rain_in)
    ax3.fill_between(times, r_p[0], r_p[4], color="#31a354", alpha=0.20, label="Total Precipitation (10th–90th Pct)", zorder=2)
    ax3.fill_between(times, r_p[1], r_p[3], color="#31a354", alpha=0.38, label="Total Precipitation (25th–75th Pct)", zorder=2)
    ax3.plot(times, r_p[2], color="#006d2c", linewidth=2.1, label="Median Total Precipitation (in)", zorder=3)
    y3_max = max(0.5, np.nanmax(r_p[4]) * 1.25)
    ax3.set_ylim(0, y3_max)
    ax3.set_ylabel("Total Precipitation (in)", fontweight="bold", fontsize=9.5, color="#006d2c")
    ax3.grid(True, linestyle="--", alpha=0.3, zorder=1)
    # Annotate 06Z-to-06Z daily totals above each meteorological day
    precip_in_hourly = data["precip"] / 25.4
    for i in range(len(met_boundaries) - 1):
        b0, b1 = met_boundaries[i], met_boundaries[i + 1]
        if b1 <= times[0] or b0 >= times[-1]:
            continue

        day_mask = (times >= b0) & (times < b1)

        if day_mask.sum() < 12:
            continue

        member_day_totals = np.nansum(precip_in_hourly.loc[day_mask].values, axis=0)
        d_p10, d_med, d_p90 = np.nanpercentile(member_day_totals, [10, 50, 90])
        mid_t = max(b0, times[0]) + (min(b1, times[-1]) - max(b0, times[0])) / 2
        label_str = rf"$\mathbf{{{d_med:.2f}}}$" + "\n" + f"({d_p10:.2f}–{d_p90:.2f})"
        ax3.text(mid_t, y3_max * 0.86, label_str, ha="center", va="center", fontsize=8.0, color="#064e3b", bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor="#a7f3d0", alpha=0.88), zorder=5)
    ax3_p = ax3.twinx()
    mslp_med = np.nanmedian(data["mslp"].values, axis=1)
    ax3_p.plot(times, mslp_med, color="#54278f", linestyle="-.", linewidth=1.7, label="Median MSLP (hPa)", zorder=3)
    ax3_p.set_ylabel("MSLP (hPa)", fontweight="bold", fontsize=9.5, color="#54278f")
    lines3, labels3 = ax3.get_legend_handles_labels()
    lines4, labels4 = ax3_p.get_legend_handles_labels()
    ax3.legend(lines3 + lines4, labels3 + labels4, loc="lower center", bbox_to_anchor=(0.5, 1.02), ncol=4, fontsize=8, frameon=True, borderaxespad=0)
    ax3.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 12]))
    ax3.xaxis.set_major_formatter(mdates.DateFormatter("%a %b %d\n%H:%M"))
    # Footer
    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    n_members = data["wind"].shape[1]
    fig.text(0.01, 0.008, f"BermudaWeather • Updated {now_utc} • Multi-Model Ensemble ({n_members} members: ECMWF IFS, GFS, ICON, GEM via Open-Meteo) • Shaded bands denote 06Z–06Z meteorological days", fontsize=8, color="#475569")
    plt.savefig(OUT_FILE, bbox_inches="tight")
    plt.close(fig)
    print(f"Successfully saved meteogram to {OUT_FILE}")


if __name__ == "__main__":
    build_meteogram()