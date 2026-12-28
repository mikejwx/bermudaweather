import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import datetime as dt
import matplotlib.dates as mdates
from matplotlib.legend import Legend
import matplotlib.patheffects as pe


def last_day_of_month(any_day):
    next_month = any_day.replace(day=28) + dt.timedelta(days=4)
    return next_month - dt.timedelta(days=next_month.day)


# Read in the data
daily = pd.read_csv('../daily_sounding_qc.csv').to_dict(orient='list')

# Convert the dates to datetime instances
daily['date'] = [dt.datetime.strptime(date, '%Y-%m-%d') for date in daily['date']]

# Select the current year
current_date = daily['date'][-1]
current_daily = {}
for key in daily.keys():
    current_daily[key] = [t for i, t in enumerate(daily[key]) if daily['date'][i].year == current_date.year]

# create and populate the climatology
climo = {}
for stat in ['min', '10th', '25th', 'mean', 'median', '75th', '90th', 'max']:
    climo[stat] = {}
    for key in [k for k in list(daily.keys()) if k != 'date']:
        climo[stat][key] = [np.nan]*365 # Screw Feb 29th

#sample_year = [date for date in daily['date'] if date.year == 2001] # arbitrary non leap year
sample_year = [dt.datetime(2001, 1, 1) + dt.timedelta(days=i) for i in range(365)]
# define climo range
climo_range = [1991, 2020]
# Get the extremes
for key in [k for k in list(daily.keys()) if k != 'date']:
    for i, date in enumerate(sample_year):
        variable = [t for j, t in enumerate(daily[key]) if (daily['date'][j].month == date.month) and (daily['date'][j].day == date.day) and (daily['date'][j].year < current_date.year) and (daily['date'][j].year >= 1942)]
        variable_wmo = [t for j, t in enumerate(daily[key]) if (date.month == daily['date'][j].month) and (date.day == daily['date'][j].day) and (daily['date'][j].year >= climo_range[0]) and (daily['date'][j].year <= climo_range[1])]
        # compute the statistics
        #climo['min'][key][i], climo['max'][key][i] = np.nanmin(variable), np.nanmax(variable)
        climo['10th'][key][i], climo['25th'][key][i], climo['median'][key][i], climo['75th'][key][i], climo['90th'][key][i] = np.nanpercentile(variable_wmo, [10, 25, 50, 75, 90])
        climo['mean'][key][i] = np.nanmean(variable_wmo)

# compute 31-day running means for the ranges
for stat in ['10th', '25th', 'mean', 'median', '75th', '90th']:
    for var in [k for k in list(daily.keys()) if k != 'date']:
        climo[stat][var] = [np.array(climo[stat][var])[[idx%len(sample_year) for idx in np.arange(i-15, i+16)]].mean() for i in range(len(sample_year))]

### Start plotting ###
climo_year = [date.replace(year=current_date.year) for date in sample_year]

### Assign ylabels ###
ylabels = {'Showalter': 'Showalter Index', 'Lifted': 'Lifted Index ($^{\circ}$C)',
           'SWEAT': 'SWEAT Index', 'K-index': 'K-index', 'TotalTotals': 'Total Totals',
           'CAPE': 'Convective Available Potential Energy (J/kg)', 'CIN': 'Convective Inhibition (J/kg)',
           'BRN': 'Bulk Richardson Number', 'Plcl': 'Pressure of the Lifting Condensation Level (hPa)',
           'MLtheta': 'Mixed Layer Mean Potential Temperature (K)', 'MLq': 'Mixed Layer Mean Mixing Ratio (g/kg)',
           'thickness': '1000-500 hPa thickness (m)', 'PWAT': 'Precipitable Water (mm)'}

for p in [1000, 850, 700, 500]:
    ylabels['T{:04d}'.format(p)] = 'Temperature at ' + str(p) + ' hPa ($^{\circ}$C)'
    ylabels['Z{:04d}'.format(p)] = 'Geopotential Height at ' + str(p) + ' hPa (m)'
    ylabels['U{:04d}'.format(p)] = 'Wind Speed at ' + str(p) + ' hPa (kts)'
    ylabels['D{:04d}'.format(p)] = 'Wind Direction at ' + str(p) + ' hPa ($^{\circ}$)'


### Make the figure ###
month_locator = mdates.MonthLocator()
month_formats = mdates.DateFormatter('1 %b\n%Y')
my_a = 1/3
# Loop through each variable in the data and create a climo figure
# not including the date, or wind direction variables
for key in [k for k in daily.keys() if (k != 'date') & (k[0] != "D")]:
    lgd_items = []
    print(key)
    fig = plt.figure()
    ax = fig.add_subplot(1, 1, 1)
    ax.set_title('Bermuda 1200 UTC {}'.format(key), loc='left')
    ax.set_xlim([dt.datetime(current_date.year, 1, 1), dt.datetime(current_date.year, 12, 31)])

    # Make the background climatology part of the plot
    lgd_items += ax.plot(climo_year, climo['90th'][key], color='grey', alpha=my_a)
    lgd_items += [ax.fill_between(climo_year, climo['25th'][key], climo['75th'][key], facecolor='grey', edgecolor='none', alpha=my_a)]
    lgd_items += ax.plot(climo_year, climo['median'][key], color='grey')
    lgd_items += ax.plot(climo_year, climo['10th'][key], color='grey', alpha=my_a)
    
    # Plot the current data
    lgd_items += ax.plot(current_daily['date'], current_daily[key], lw=1.5, color='black')
    lgd_items += ax.plot([current_date], [current_daily[key][-1]], color='r', ls='None', marker='o')
    # Plot the legend
    lgd = ax.legend(lgd_items, ['90th Percentile', '25th-75th Percentile', 'Median ({}-{})'.format(climo_range[0], climo_range[1]), '10th Percentile', '{} Observations'.format(current_daily['date'][-1].year), 'Latest Observation'], bbox_to_anchor=(1, 1), loc='upper left', frameon=False)
    lgd.set_title(key, prop={'weight': 'bold'})

    # format the figure
    ax.xaxis.set_major_locator(month_locator)
    ax.xaxis.set_major_formatter(month_formats)
    ax.set_ylabel(ylabels[key])
    fig.autofmt_xdate()
    ymin = np.min([np.min(climo['10th'][key]), np.min(current_daily[key])])
    ymax = np.max([np.max(climo['90th'][key]), np.max(current_daily[key])])
    ax.text(dt.datetime(current_daily['date'][-1].year,1,1), 5*(ymin//5) + (ymax-ymin)/100, 'Period of Record: 1979-{}'.format(current_daily['date'][-1].year - 1), fontsize='x-small', color='grey', va='bottom', ha='left')
    ax.set_ylim([5*(ymin//5), 5*(ymax//5+1)])
    ax.text(dt.datetime(current_daily['date'][-1].year,12,31), 5*(ymax//5+1), '{}: {:.1f} {}'.format(current_date.strftime('%d %b'),
                                      current_daily[key][-1],
                                      ylabels[key].split('(')[-1].split(')')[0]), va='bottom', ha='right', weight='bold', fontsize=8)
    
    # Add some reference lines for interpreting indexes
    if key.startswith('T') & (key != 'T1000') & (5*(ymin//5) < 0):
        ax.plot(climo_year, np.zeros_like(climo_year), color='lightgrey', ls=':')
    elif (key == 'thickness') & (5*(ymin//5) < 5400):
        ax.plot(climo_year, 5400*np.ones_like(climo_year), color='lightgrey', ls=':')
    elif (key == 'K-index'):
        ax.plot(climo_year, 30*np.ones_like(climo_year), color='lightgrey', ls=':')
        ax.plot(climo_year, 40*np.ones_like(climo_year), color='lightgrey', ls=':')
        ax.text(climo_year[0], 25, 'Limited potential for thunderstorms with heavy rain', va='top', ha='left', color='black', path_effects=[pe.withStroke(linewidth=2, foreground='white')])
        ax.text(climo_year[0], 35, 'Better potential for thunderstorms with heavy rain', va='center', ha='left', color='black', path_effects=[pe.withStroke(linewidth=2, foreground='white')])
        if (5*(ymax//5+1) > 45):
            ax.text(climo_year[0], 45, 'Best potential for thunderstorms with heavy rain', va='bottom', ha='left')
    elif key == 'Lifted':
        ax.text(climo_year[0], 1.5, 'Stable, forced convection still possible', va='center', ha='left', color='white', path_effects=[pe.withStroke(linewidth=2, foreground='lightgrey')])
        ax.plot(climo_year, np.zeros_like(climo_year), color='cyan', ls=':')
        ax.text(climo_year[0], -1.5, 'Marginally unstable', va='center', ha='left', color='white', path_effects=[pe.withStroke(linewidth=2, foreground='cyan')])
        ax.plot(climo_year, -3*np.ones_like(climo_year), color='gold', ls=':')
        ax.text(climo_year[0], -4.5, 'Moderately unstable', va='center', ha='left', color='white', path_effects=[pe.withStroke(linewidth=2, foreground='gold')])
        if (5*(ymin//5) < -5):
            ax.plot(climo_year, -6*np.ones_like(climo_year), color='orange', ls=':')
            ax.text(climo_year[0], -7.5, 'Very unstable', va='center', ha='left', color='white', path_effects=[pe.withStroke(linewidth=2, foreground='orange')])
            ax.plot(climo_year, -9*np.ones_like(climo_year), color='red', ls=':')
        if (5*(ymin//5) < -10):
            ax.text(climo_year[0], -10.5, 'Extremely unstable', va='center', ha='left', color='white', path_effects=[pe.withStroke(linewidth=2, foreground='red')])
    
    plt.grid(axis='x', ls=':')
    plt.savefig('../latest_climo_{}.png'.format(key), bbox_inches='tight', bbox_extra_artists=[lgd,])
    plt.close('all')

for key in [k for k in daily.keys() if (k != 'date') & (k[0] == "D")]:
    lgd_items = []
    fig = plt.figure()
    ax = fig.add_axes([0.1, 0.1, 0.9, 0.75])
    ax.set_title('Bermuda 1200 UTC {}'.format(key), loc='left')
    
    # Make the background climatology part of the plot
    D = 11.25
    wind_dir_breaks = np.array([D + i*22.5 for i in range(17)])
    month_breaks = np.array([0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334, 366])
    counts, xedges, yedges = np.histogram2d(x=[int(date.strftime('%j')) for date in daily['date']], y=[d if d > D else d + 360 for d in daily[key]], bins=[month_breaks, wind_dir_breaks], density=True)
    
    im = ax.pcolormesh(xedges, yedges, counts.T, cmap='Greys')
    
    # Plot the colorbar
    cbax = fig.add_axes([1.05, 0.1, 0.05, 0.5])
    cb = fig.colorbar(im, cax=cbax, label='Probability Density', ticks=[counts.min(), counts.max()])
    cb.ax.set_yticklabels(['Rare', 'Common'], rotation=90, va='center')
    
    # Plot the current data
    lgd_items += ax.plot([int(date.strftime('%j')) for date in current_daily['date']], [d if d > D else d + 360 for d in current_daily[key]], color='b', ls='None', marker='.')
    lgd_items += ax.plot([int(current_date.strftime('%j'))], [current_daily[key][-1]], color='r', ls='None', marker='o')
    
    # Plot the legend
    lgd = ax.legend(lgd_items, ['{} Observations'.format(current_daily['date'][-1].year), 'Latest Observation'], bbox_to_anchor=(1, 1), loc='upper left', frameon=False)
    lgd.set_title(key, prop={'weight': 'bold'})
    
    # format the figure
    ax.set_xticks(0.5*(month_breaks[1:] + month_breaks[:-1]))
    ax.set_xticklabels(['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'])
    ax.set_yticks(0.5*(wind_dir_breaks[1:] + wind_dir_breaks[:-1]))
    ax.set_yticklabels(['NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW', 'N'])
    ax.text(0.5*month_breaks[1], D + 360/100, 'Period of Record: 1979-{}'.format(current_daily['date'][-1].year - 1), fontsize='x-small', color='grey', va='bottom', ha='left')
    ax.text(365, 360+D, '{}: {:.1f} {}'.format(current_date.strftime('%d %b'),
                                      current_daily[key][-1],
                                      ylabels[key].split('(')[-1].split(')')[0]), va='bottom', ha='right', weight='bold', fontsize=8)
    plt.savefig('../latest_climo_{}.png'.format(key), bbox_inches='tight', bbox_extra_artists=[lgd,])
    plt.close('all')

