import matplotlib

matplotlib.use("Agg")

import calendar
import datetime as dt
from pathlib import Path
from urllib import request as urlrequest

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.legend import Legend


REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
DOCS_DIR = REPO_ROOT / "docs"
SURFACE_REPORT_DIR = DATA_DIR / "surface"
USER_AGENT_HEADERS = {"User-Agent": "BermudaWeatherBot/2.0"}


def _download_surface_report(url: str, destination: Path) -> None:
    report_request = urlrequest.Request(url, headers=USER_AGENT_HEADERS)
    with urlrequest.urlopen(report_request, timeout=45) as response:
        destination.write_bytes(response.read())


def run_surface_qc() -> None:
    daily_file = DATA_DIR / "daily_new.csv"
    SURFACE_REPORT_DIR.mkdir(parents=True, exist_ok=True)

    my_data = pd.read_csv(daily_file)
    original_columns = list(my_data.columns)
    my_data["dt"] = pd.to_datetime(my_data["date"], format="%Y-%m-%d")
    my_data["month"] = my_data["dt"].dt.strftime("%Y-%m")

    date_now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
    current_date = dt.datetime(date_now.year, date_now.month, 1) - dt.timedelta(days=90)
    end_date = (dt.datetime(date_now.year, date_now.month, 1) + dt.timedelta(days=32)).replace(day=1)

    while current_date < end_date:
        year, month = current_date.year, current_date.month
        print(f"QC'ing {current_date:%Y-%m-%d}")
        date1 = f"{year}{month}1"
        if date_now.month == month and date_now.year == year:
            date2 = f"{year}{month}{date_now.day - 1}"
        else:
            date2 = f"{year}{month}{calendar.monthrange(year, month)[1]}"
        filename = f"BWSClimateReport_{date1}-{date2}.csv"
        report_file = SURFACE_REPORT_DIR / filename
        url = f"https://www.weather.bm/climateReport/csv_files/{filename}"

        if not report_file.exists():
            _download_surface_report(url, report_file)

        bws_data = pd.read_csv(report_file)
        bws_data["dt"] = pd.to_datetime(bws_data[" Date"], format=" %m/%d/%Y")
        bws_data_for = pd.DataFrame({
            "date": bws_data["dt"].dt.strftime("%Y-%m-%d"),
            "Tmax": bws_data[" Max Temp C"],
            "Tmin": bws_data[" Min Temp C"],
            "Tmean": bws_data[" Mean Temperature C"],
            "Tdmean": np.nan,
            "Precip": bws_data[" Precip. Inches"],
            "Wind": bws_data[" Mean Wind Kts"],
            "Gust": bws_data[" Peak Wind Kts"],
            "BWS_SST": bws_data[" SST DEG C"],
            "BEP_SST": np.nan,
            "ytdPrecip": np.nan,
            "365Precip": np.nan,
            "90Precip": np.nan,
            "7Precip": np.nan,
            "30Precip": np.nan,
            "dt": bws_data["dt"],
            "month": bws_data["dt"].dt.strftime("%Y-%m"),
        })

        month_key = f"{year}-{month:02d}"
        my_data = my_data.loc[my_data["month"] != month_key]
        my_data = pd.concat((my_data, bws_data_for), ignore_index=True)
        my_data = my_data.sort_values(by="dt", ignore_index=True)

        while current_date.month == month and current_date.year == year:
            current_date += dt.timedelta(days=1)

    my_data["date"] = my_data["dt"].dt.strftime("%Y-%m-%d")
    my_data = my_data.drop_duplicates(subset="date", keep="last")
    my_data = my_data.sort_values(by="dt", ignore_index=True)
    my_data["ytdPrecip"] = my_data.groupby(my_data["dt"].dt.year)["Precip"].cumsum().round(2)

    current_month_prefix = f"BWSClimateReport_{date_now.year}{date_now.month}"
    for report_file in SURFACE_REPORT_DIR.glob(f"{current_month_prefix}*.csv"):
        report_file.unlink()

    my_data[original_columns].to_csv(daily_file, index=False)


def last_day_of_month(any_day: dt.datetime) -> dt.datetime:
    next_month = any_day.replace(day=28) + dt.timedelta(days=4)
    return next_month - dt.timedelta(days=next_month.day)


def generate_surface_climatology() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    # Read in the data
    daily = pd.read_csv(DATA_DIR / 'daily_new.csv').to_dict(orient='list')

    # Convert the dates to datetime instances
    daily['date'] = [dt.datetime.strptime(date, '%Y-%m-%d') for date in daily['date']]

    # Select the current year
    current_date = dt.datetime.now().date() - dt.timedelta(days=1)
    current_daily = {}
    for key in daily.keys():
        current_daily[key] = [t for i, t in enumerate(daily[key]) if daily['date'][i].year == current_date.year]

    # create and populate the climatology
    climo = {}
    for stat in ['min', '10th', '25th', 'mean', 'median', '75th', '90th', 'max']:
        climo[stat] = {}
        for key in ['Tmax', 'Tmin', 'Tmean', 'Gust', 'BWS_SST', 'ytdPrecip', '7Precip', '30Precip', '90Precip', '365Precip']:
            climo[stat][key] = [np.nan]*365 # Screw Feb 29th

    #sample_year = [date for date in daily['date'] if date.year == 2001] # arbitrary non leap year
    sample_year = [dt.datetime(2001, 1, 1) + dt.timedelta(days=i) for i in range(365)]
    # define climo range
    climo_range = [1991, 2020]
    # Get the extremes
    for key in ['Tmax', 'Tmin', 'Tmean', 'Gust', 'BWS_SST', 'ytdPrecip', '7Precip', '30Precip', '90Precip', '365Precip']:
        for i, date in enumerate(sample_year):
            variable = [t for j, t in enumerate(daily[key]) if (daily['date'][j].month == date.month) and (daily['date'][j].day == date.day) and (daily['date'][j].year < current_date.year) and (daily['date'][j].year >= 1942)]
            variable_wmo = [t for j, t in enumerate(daily[key]) if (date.month == daily['date'][j].month) and (date.day == daily['date'][j].day) and (daily['date'][j].year >= climo_range[0]) and (daily['date'][j].year <= climo_range[1])]
            # compute the statistics
            climo['min'][key][i], climo['max'][key][i] = np.nanmin(variable), np.nanmax(variable)
            climo['10th'][key][i], climo['25th'][key][i], climo['median'][key][i], climo['75th'][key][i], climo['90th'][key][i] = np.nanpercentile(variable_wmo, [10, 25, 50, 75, 90])
            climo['mean'][key][i] = np.nanmean(variable_wmo)

    # compute 31-day running means for the ranges in Tmax and Tmin
    for stat in ['10th', '25th', 'mean', '75th', '90th']:
        for var in ['Tmax', 'Tmin', 'Gust', 'BWS_SST']:
            climo[stat][var] = [np.array(climo[stat][var])[[idx%len(sample_year) for idx in np.arange(i-15, i+16)]].mean() for i in range(len(sample_year))]

    ### Start plotting ###
    climo_year = [date.replace(year=current_date.year) for date in sample_year]

    ### Make the temperature figure ###
    month_locator = mdates.MonthLocator()
    month_formats = mdates.DateFormatter('1 %b\n%Y')
    my_a = 1/3
    tmax_lgd_items = []
    fig = plt.figure(figsize=(9, 5))
    ax = fig.add_subplot(1, 1, 1)
    ax.set_title('Bermuda daily maximum/minimum air temperatures', loc='left')
    ax.set_ylim([5, 35])
    ax.set_xlim([dt.datetime(current_date.year, 1, 1), 
                 dt.datetime(current_date.year, 12, 31)])

    # Max temperatures
    tmax_lgd_items += ax.plot(climo_year, climo['max']['Tmax'], color='red', alpha=my_a, ls=':')
    tmax_lgd_items += ax.plot(climo_year, climo['90th']['Tmax'], color='red', alpha=my_a)
    tmax_lgd_items += [ax.fill_between(climo_year, climo['25th']['Tmax'], climo['75th']['Tmax'], facecolor='red', edgecolor='none', alpha=my_a)]
    tmax_lgd_items += ax.plot(climo_year, climo['mean']['Tmax'], color='grey')
    tmax_lgd_items += ax.plot(current_daily['date'], current_daily['Tmax'], lw=1.5, color='red')
    tmax_lgd_items += ax.plot(current_daily['date'], [t if t >= climo['max']['Tmax'][i] else np.nan for i, t in enumerate(current_daily['Tmax'])], marker='o', markerfacecolor='none', markeredgecolor='k', ls='none')
    lgd_tmax = ax.legend(tmax_lgd_items, ['Max', '90th Percentile', '25th-75th Percentile', 'Mean ({}-{})'.format(climo_range[0], climo_range[1]), '{} Observations'.format(current_daily['date'][-1].year), 'Daily Record in {}'.format(current_daily['date'][-1].year)], bbox_to_anchor=(1, 1), loc='upper left', frameon=False)
    lgd_tmax.set_title('Max Temperature', prop={'weight': 'bold'})

    # Min temperatures
    tmin_lgd_items = []
    tmin_lgd_items += ax.plot(climo_year, climo['min']['Tmin'], color='teal', alpha=my_a, ls=':')
    tmin_lgd_items += ax.plot(climo_year, climo['10th']['Tmin'], color='teal', alpha=my_a)
    tmin_lgd_items += [ax.fill_between(climo_year, climo['25th']['Tmin'], climo['75th']['Tmin'], facecolor='teal', edgecolor='none', alpha=my_a)]
    tmin_lgd_items += ax.plot(climo_year, climo['mean']['Tmin'], color='grey')
    tmin_lgd_items += ax.plot(current_daily['date'], current_daily['Tmin'], lw=1.5, color='blue')
    tmin_lgd_items += ax.plot(current_daily['date'], [t if t <= climo['min']['Tmin'][i] else np.nan for i, t in enumerate(current_daily['Tmin'])], marker='o', markerfacecolor='none', markeredgecolor='k', ls='none')
    lgd_tmin = Legend(ax, tmin_lgd_items, ['Min', '10th Percentile', '25th-75th Percentile', 'Mean ({}-{})'.format(climo_range[0], climo_range[1]), '{} Observations'.format(current_daily['date'][-1].year), 'Daily Record in {}'.format(current_daily['date'][-1].year)], bbox_to_anchor=(1, 0), loc='lower left', frameon=False)
    lgd_tmin.set_title('Min Temperature', prop={'weight': 'bold'})
    ax.add_artist(lgd_tmin)

    ax.xaxis.set_major_locator(month_locator)
    ax.xaxis.set_major_formatter(month_formats)
    ax.set_ylabel('Temperature ($^{\circ}$C)')
    #fig.autofmt_xdate()
    t_min = np.min([np.min(climo['min']['Tmin'][:(int(current_date.strftime('%j'))+1)]), np.min(current_daily['Tmin'])])
    t_max = np.max([np.max(climo['max']['Tmax'][:(int(current_date.strftime('%j'))+1)]), np.max(current_daily['Tmax'])])
    ax.text(dt.datetime(current_daily['date'][-1].year,1,1), 5*(t_min//5)*1.01, 'Records based on 1942-{} period of record'.format(current_daily['date'][-1].year - 1), fontsize='x-small', color='grey', va='bottom', ha='left')
    ax.plot([current_date, current_date], [5*(t_min//5), 5*(t_max//5+1)], color='k', ls = '--')
    if current_daily['date'][-1].month > 1:
        ax.text(current_date - dt.timedelta(days=3), 5*(t_max//5+1)*0.99, '{}\nHi: {:.1f}$^\circ$C\nLo: {:.1f}$^\circ$C'.format(current_date.strftime('%d %b'), current_daily['Tmax'][-1], current_daily['Tmin'][-1]), va='top', ha='right', weight='bold', fontsize=8)
    else:
        ax.text(current_date + dt.timedelta(days=1), 5*(t_max//5+1)*0.99, '{}\nHi: {:.1f}$^\circ$C\nLo: {:.1f}$^\circ$C'.format(current_date.strftime('%d %b'), current_daily['Tmax'][-1], current_daily['Tmin'][-1]), va='top', ha='left', weight='bold', fontsize=8)
    plt.grid(ls=':')
    plt.savefig(DOCS_DIR / 'latest_climo_temperatures.png', bbox_inches='tight', bbox_extra_artists=[lgd_tmax, lgd_tmin], dpi=300)
    plt.close("all")

    ### Make the precipitation figure ###
    fig = plt.figure(figsize=(9, 5))
    ax = fig.add_subplot(1, 1, 1)
    ax.set_title('Bermuda year-to-date rainfall total', loc='left')
    ax.set_xlim([dt.datetime(current_date.year, 1, 1), 
                 dt.datetime(current_date.year, 12, 31)])
    ax.set_ylim([0, 85])
    prcp_legend_items = []
    prcp_legend_items += ax.plot(climo_year, climo['max']['ytdPrecip'], color='seagreen', ls=':', alpha=0.5)
    prcp_legend_items += ax.plot(climo_year, climo['90th']['ytdPrecip'], color='seagreen', alpha=0.5)
    prcp_legend_items += [ax.fill_between(climo_year, climo['25th']['ytdPrecip'], climo['75th']['ytdPrecip'], facecolor='seagreen', edgecolor='none', alpha=0.5)]
    ax.plot(climo_year, climo['10th']['ytdPrecip'], color='seagreen', alpha=0.5)
    ax.plot(climo_year, climo['min']['ytdPrecip'], color='seagreen', ls=':', alpha=0.5)
    prcp_legend_items += ax.plot(climo_year, climo['median']['ytdPrecip'], color='grey')
    prcp_legend_items += ax.plot(current_daily['date'], current_daily['ytdPrecip'], lw=1.5, color='darkgreen')
    lgd_prcp = ax.legend(prcp_legend_items, ['Min/Max', '10/90th Percentile', '25th-75th Percentile', 'Median ({}-{})'.format(climo_range[0], climo_range[1]), '{} Observations'.format(current_daily['date'][-1].year)], bbox_to_anchor=(1, 0.5), loc='center left', frameon=False)
    lgd_prcp.set_title('Year-to-Date Rainfall', prop={'weight': 'bold'})
    ax.xaxis.set_major_locator(month_locator)
    ax.xaxis.set_major_formatter(month_formats)
    ax.set_ylabel('Year-to-Date Rainfall Total (inches)')
    p_max = np.max([np.nanmax(climo['max']['ytdPrecip'][:(int(current_date.strftime('%j'))+1)]), np.nanmax(current_daily['ytdPrecip'])])
    ax.text(dt.datetime(current_date.year,1,1), 85*0.99, 'Records based on 1949-{} period of record'.format(current_daily['date'][-1].year - 1), fontsize='x-small', color='grey', va='top', ha='left')
    if current_daily['date'][-1].month > 1:
        ax.annotate(current_date.strftime('%d %b') + ': {}"'.format(current_daily['ytdPrecip'][-1]), 
                    (current_date, current_daily['ytdPrecip'][-1]), 
                    (current_date - dt.timedelta(days=14), 0.5*(current_daily['ytdPrecip'][-1] + p_max)), 
                    ha='center', va='bottom', arrowprops=dict(arrowstyle='->', connectionstyle="arc3"), weight='bold')
    else:
        ax.annotate(current_date.strftime('%d %b'), 
                    (current_date, current_daily['ytdPrecip'][-1]), 
                    (current_date, 0.5*(current_daily['ytdPrecip'][-1] + p_max)), 
                    ha='center', va='bottom', arrowprops=dict(arrowstyle='->', connectionstyle="arc3"), weight='bold')
    plt.grid(ls=':')
    plt.savefig(DOCS_DIR / 'latest_climo_precipitation.png', bbox_inches='tight', bbox_extra_artists=[lgd_prcp], dpi=300)
    plt.close("all")

    ### Make the precipitation accumulation figure ###
    fig = plt.figure(figsize=(12.8, 9.6))
    axa = fig.add_subplot(2, 2, 1)
    axb = fig.add_subplot(2, 2, 2)
    axc = fig.add_subplot(2, 2, 3)
    axd = fig.add_subplot(2, 2, 4)
    axes = [axa, axb, axc, axd]

    for panel_no, key in enumerate(['7Precip', '30Precip', '90Precip', '365Precip']):
        ax = axes[panel_no]
        ax.set_title('Bermuda {}-day rainfall total'.format(key.replace('Precip', '')), loc='left')
        ax.set_xlim([dt.datetime(current_date.year,1,1), last_day_of_month(current_date) + dt.timedelta(days=[0 if current_date.month == 12 else 1][0])])
        prcp_legend_items = []
        prcp_legend_items += ax.plot(climo_year, climo['max'][key], color='seagreen', ls=':', alpha=0.5)
        prcp_legend_items += ax.plot(climo_year, climo['90th'][key], color='seagreen', alpha=0.5)
        prcp_legend_items += [ax.fill_between(climo_year, climo['25th'][key], climo['75th'][key], facecolor='seagreen', edgecolor='none', alpha=0.5)]
        prcp_legend_items += ax.plot(current_daily['date'], current_daily[key], lw=1.5, color='darkgreen')
        ax.plot(climo_year, climo['10th'][key], color='seagreen', alpha=0.5)
        ax.plot(climo_year, climo['min'][key], color='seagreen', ls=':', alpha=0.5)
        prcp_legend_items += ax.plot(climo_year, climo['median'][key], color='grey')
        prcp_legend_items += ax.plot(current_daily['date'], current_daily[key], lw=1.5, color='darkgreen')
        ax.xaxis.set_major_locator(month_locator)
        ax.xaxis.set_major_formatter(month_formats)
        ax.set_ylabel('Rainfall Sum (inches)')
        fig.autofmt_xdate()
        p_max = np.nanmax([np.nanmax(climo['max'][key][:(int(current_date.strftime('%j'))+1)]), np.nanmax(current_daily[key])])
        p_min = np.nanmin([np.nanmin(climo['min'][key][:(int(current_date.strftime('%j'))+1)]), np.nanmin(current_daily[key])])
        step = [5 if (p_max/5 > 3)*(p_max/5 < 10) else 10 if p_max/10 > 4 else 2][0]
        ax.set_ylim([np.max([0, step*(p_min//step)]), step*(p_max//step+1)])
        ax.set_yticks(range(int(np.max([0, step*(p_min//step)])), int(step*(p_max//step+1))+1, step))
        ax.text(dt.datetime(current_date.year,1,1), 5*(p_max//5+1)*0.99, 'Records based on 1950-{} period of record'.format(current_daily['date'][-1].year - 1), fontsize='x-small', color='grey', va='top', ha='left')
        if current_daily['date'][-1].month > 1:
            ax.annotate(current_date.strftime('%d %b'), (current_date, current_daily[key][-1]), (current_date - dt.timedelta(days=14), 0.5*(current_daily[key][-1] + p_max)), ha='center', va='bottom', arrowprops=dict(arrowstyle='->', connectionstyle="arc3"), weight='bold')
        else:
            ax.annotate(current_date.strftime('%d %b'), (current_date, current_daily[key][-1]), (current_date, 0.5*(current_daily[key][-1] + p_max)), ha='center', va='bottom', arrowprops=dict(arrowstyle='->', connectionstyle="arc3"), weight='bold')
        ax.grid(ls=':')

    lgd_prcp = ax.legend(prcp_legend_items, ['Min/Max', '10/90th Percentile', '25th-75th Percentile', 'Median ({}-{})'.format(climo_range[0], climo_range[1]), '{} Observations'.format(current_daily['date'][-1].year - 1)], bbox_to_anchor=(-0.1, -0.2), loc='upper center', ncol=5, frameon=False)
    lgd_prcp.set_title('Rainfall Sums', prop={'weight': 'bold'})
    plt.savefig(DOCS_DIR / 'latest_climo_precipitation_accum.png', bbox_inches='tight', bbox_extra_artists=[lgd_prcp])
    plt.close("all")

    ### Make the sst plot ###
    col = 'darkblue'
    lgd_items = []
    fig = plt.figure(figsize=(9, 5))
    ax = fig.add_subplot(1, 1, 1)
    ax.set_xlim([dt.datetime(current_date.year, 1, 1), 
                 dt.datetime(current_date.year, 12, 31)])
    lgd_items += ax.plot(climo_year, climo['10th']['BWS_SST'], color=col, alpha=0.5, label='10th/90th Percentile')
    lgd_items += [ax.fill_between(climo_year, climo['25th']['BWS_SST'], climo['75th']['BWS_SST'], facecolor=col, edgecolor=None, alpha=1/2, label='25th-75th Percentile')]
    lgd_items += ax.plot(climo_year, climo['median']['BWS_SST'], color='k', ls='--', lw=1, label='Median (1991-2020)')
    lgd_items += ax.plot(current_daily['date'], current_daily['BWS_SST'], color=col, label='{} Observations'.format(current_daily['date'][-1].year))
    ax.plot(climo_year, climo['90th']['BWS_SST'], color=col, alpha=0.5)
    ax.set_ylim([15, 32.5])
    ax.set_ylabel('Sea Surface Temperature ($^{\circ}$C)')
    lgd = ax.legend(lgd_items, ['10th/90th Percentile', '25th-75th Percentile', 'Median ({}-{})'.format(climo_range[0], climo_range[1]), '{} Observations'.format(current_daily['date'][-1].year)], 
                    bbox_to_anchor=(1, 1), loc='upper left', frameon=False)
    ax.xaxis.set_major_locator(month_locator)
    ax.xaxis.set_major_formatter(month_formats)
    ax.set_title('Bermuda daily Sea Surface Temperature', loc='left')
    ax.text(dt.datetime(current_daily['date'][-1].year,1,1), 15*1.01, 'Records based on 1950-{} period of record'.format(current_daily['date'][-1].year - 1), fontsize='x-small', color='grey', va='bottom', ha='left')
    ax.plot([current_date, current_date], [15, 32.5], color='k', ls = '--')
    if current_daily['date'][-1].month > 1:
        ax.text(current_date - dt.timedelta(days=3), 32.5*0.99, '{}\nSST: {:.1f}$^\circ$C'.format(current_date.strftime('%d %b'), current_daily['BWS_SST'][-1]), va='top', ha='right', weight='bold', fontsize=8)
    else:
        ax.text(current_date + dt.timedelta(days=1), 32.5*0.99, '{}\nSST: {:.1f}$^\circ$C'.format(current_date.strftime('%d %b'), current_daily['BWS_SST'][-1]), va='top', ha='left', weight='bold', fontsize=8)
    plt.grid(ls=':')
    plt.savefig(DOCS_DIR / 'latest_climo_sst.png', dpi=300, bbox_inches='tight', bbox_extra_artists=[lgd,])
    plt.close("all")


    #### Make the wind plot ####
    col = 'purple'
    lgd_items = []
    fig = plt.figure(figsize=(9, 5))
    ax = fig.add_subplot(1, 1, 1)
    ax.set_xlim([dt.datetime(current_date.year, 1, 1), 
                 dt.datetime(current_date.year, 12, 31)])
    lgd_items += ax.plot(climo_year, climo['max']['Gust'], color=col, alpha=my_a, ls=':')
    lgd_items += ax.plot(climo_year, climo['90th']['Gust'], color=col, alpha=1/4, label='90th Percentile')
    lgd_items += [ax.fill_between(climo_year, climo['25th']['Gust'], climo['75th']['Gust'], facecolor=col, edgecolor=None, alpha=1/2, label='25th-75th Percentile')]
    lgd_items += ax.plot(climo_year, climo['median']['Gust'], color='k', label='Median (1991-2020)')
    lgd_items += ax.plot(current_daily['date'], current_daily['Gust'], ls='none', marker='.', color=col, label='{} Observations'.format(current_daily['date'][-1].year))
    ax.set_ylim([0, 100])
    ax.set_ylabel('Peak Wind Gust (kts)')
    lgd = ax.legend(lgd_items, ['Max', '90th Percentile', '25th-75th Percentile', 'Median ({}-{})'.format(climo_range[0], climo_range[1]), '{} Observations'.format(current_daily['date'][-1].year)], 
                    bbox_to_anchor=(1, 1), loc='upper left', frameon=False)
    ax.xaxis.set_major_locator(month_locator)
    ax.xaxis.set_major_formatter(month_formats)
    ax.set_title('Bermuda daily Peak Wind Gusts', loc='left')
    ax.plot([current_date, current_date], [0, 100], color='k', ls = '--')
    if current_daily['date'][-1].month > 1:
        ax.text(current_date - dt.timedelta(days=3), 100*0.99, '{}\nGust: {:d} kts'.format(current_date.strftime('%d %b'), int(current_daily['Gust'][-1])), va='top', ha='right', weight='bold', fontsize=8)
    else:
        ax.text(current_date + dt.timedelta(days=1), 100*0.99, '{}\nGust: {:d} kts'.format(current_date.strftime('%d %b'), int(current_daily['Gust'][-1])), va='top', ha='left', weight='bold', fontsize=8)
    # Add horizontal lines for gale, storm, and hurricane
    ax.plot(climo_year, 34*np.ones_like(climo_year), color='r', alpha=1/3, lw=1, ls='--')
    ax.plot(climo_year, 48*np.ones_like(climo_year), color='r', alpha=2/3, lw=1, ls='--')
    ax.plot(climo_year, 64*np.ones_like(climo_year), color='r', lw=1, ls='--')
    yax2 = ax.secondary_yaxis('right')
    yax2.set_yticks([34, 48, 64])
    yax2.set_yticklabels(['Gale', 'Storm', 'Hurricane'])
    plt.grid(ls=':')
    plt.savefig(DOCS_DIR / 'latest_climo_wind.png', dpi=300, bbox_inches='tight', bbox_extra_artists=[lgd,])
    plt.close("all")


def export_climate_data() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    climo_data = pd.read_csv(DATA_DIR / "daily_new.csv")

    with pd.ExcelWriter(DOCS_DIR / "Bermuda Climate Data.xlsx", engine="openpyxl") as writer:
        readme = pd.DataFrame({
            "Change Log": ["2024-10-16"],
            "Version": ["v1.0"],
            "Description": ["This is the initial release of the climate data used for the BermudaWeather Wordpress site."],
            "Notes": ["Temperatures reported in celsius, Precipitation in inches, and Gust in knots"],
            "Sources": ["Temperature and precipitation via National Oceanic and Atmospheric Administration (NOAA) National Climate Data Centre (NCDC) Daily and Hourly/Subhourly datasets for WMO:780016, and Bermuda Weather Service since 2006. Sea surface temperatures via Bermuda Weather Service."],
        })
        readme.to_excel(writer, sheet_name="README")

        for year in range(1942, dt.datetime.now().year + 1):
            annual_data = climo_data[climo_data["date"].str.contains(str(year))].reset_index(drop=True)
            annual_data_subset = annual_data[
                ["date", "Tmax", "Tmin", "Tmean", "Precip", "BWS_SST", "Gust"]
            ].rename(columns={
                "date": "Date (YYYY-MM-DD)",
                "Tmax": "Daily Maximum 2m Air Temperature",
                "Tmin": "Daily Minimum 2m Air Temperature",
                "Tmean": "Daily Mean 2m Air Temperature",
                "Precip": "Daily Total Liquid Equivalent Precipitation",
                "BWS_SST": "Sea Surface Temperature (Bermuda Weather Service)",
                "Gust": "Daily Maximum 10m Wind Gust",
            })

            for column in annual_data_subset.columns[1:]:
                annual_data_subset.loc[np.isnan(annual_data_subset[column]), column] = -999.99

            annual_data_subset.to_excel(writer, sheet_name=f"{year} Climate Data")


if __name__ == "__main__":
    run_surface_qc()
    generate_surface_climatology()
    export_climate_data()
