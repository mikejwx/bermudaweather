import datetime as dt
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import os
import pandas as pd

from matplotlib.legend import Legend


home_pth = '/mnt/c/Users/mcjoh/'

# prepare the 1991-2020 sst climatology
wind_data = pd.read_csv(home_pth + '/Dropbox/Climate/daily_new.csv')

# add a datetime columns
wind_data['dt'] = [dt.datetime.strptime(date, '%Y-%m-%d') for date in wind_data['date']]
wind_data['year'] = [date.year for date in wind_data['dt']]
wind_data['month'] = [date.month for date in wind_data['dt']]
wind_data['day'] = [date.day for date in wind_data['dt']]

wind_data_dict = wind_data.to_dict(orient='list')

# init a new dict and collect the 10th, 25th, median, 75th, and 90th percentiles for each day
stats = [10, 25, 50, 75, 90]
wind_climo = {}
wind_climo['date'] = []
for p in stats:
    wind_climo['p'+str(p)] = []

# for each day find each statistic
date = dt.datetime(2019, 1, 1)
while date < dt.datetime(2020, 1, 1):
    wind_climo['date'].append(date.strftime('%Y-%m-%d'))
    obs = wind_data.loc[(wind_data['month'] == date.month) & (wind_data['day'] == date.day) &  (wind_data['year'] >= 1991) & (wind_data['year'] <= 2020), 'Gust'].to_numpy()
    for stat in stats:
        wind_climo['p' + str(stat)].append(np.nanpercentile(obs, stat))
    
    date += dt.timedelta(days=1)

# plot the unsmoothed data
col = 'purple'
x = [dt.datetime.strptime('2023-' + '-'.join(d.split('-')[1:]), '%Y-%m-%d') for d in wind_climo['date'] if d != '2020-02-29']
month_locator = mdates.MonthLocator()
month_formats = mdates.DateFormatter('%d %b')

lgd_items = []
fig = plt.figure(figsize=(10, 6))
ax = fig.add_subplot(1, 1, 1)
lgd_items += ax.plot(x, wind_climo['p10'], color=col, alpha=1/3, label='10th/90th Percentile')
lgd_items += [ax.fill_between(x, wind_climo['p25'], wind_climo['p75'], facecolor=col, edgecolor=None, alpha=2/3, label='25th-75th Percentile')]
lgd_items += ax.plot(x, wind_climo['p50'], color=col, label='Median (1991-2020)')
ax.plot(x, wind_climo['p90'], color=col, alpha=1/3)
ax.set_xlim([x[0], x[-1]])
ax.set_ylim([0, 100])
ax.set_ylabel('Peak Wind Gust (kts)')
lgd = ax.legend(lgd_items, ['10th/90th Percentile', '25th-75th Percentile', 'Median (1991-2020)'], bbox_to_anchor=(1, 1), loc='upper left', frameon=False)
ax.xaxis.set_major_locator(month_locator)
ax.xaxis.set_major_formatter(month_formats)
ax.set_title('Raw Data')
plt.grid(axis='x', ls=':')
plt.savefig(home_pth + '/Dropbox/Climate/raw_wind_climatology.png', bbox_inches='tight', bbox_extra_artists=[lgd])
plt.show()

# smoothify it with centred 31-day running mean
wind_smoothed = {}
wind_smoothed['date'] = wind_climo['date']
for stat in stats:
    key = 'p' + str(stat)
    wind_smoothed[key] = [np.nanmean([wind_climo[key][j%len(wind_climo[key])] for j in np.arange(i-15,i+16)]) for i in range(len(wind_climo[key]))]

wind_smoothed = pd.DataFrame(wind_smoothed)
wind_smoothed = wind_smoothed[wind_smoothed['date'] != '2020-02-29']
wind_smoothed['datetime'] = pd.to_datetime(wind_smoothed['date'])
x = list(wind_smoothed['datetime'])
### read some sst data
daily = pd.read_csv('../daily_new.csv')
daily_wind = daily.loc[daily['date'].str.startswith('2024'), ['date', 'Gust']]

# plot the smoothed data
lgd_items = []
fig = plt.figure(figsize=(10, 6))
ax = fig.add_subplot(1, 1, 1)
lgd_items += ax.plot(x, wind_smoothed['p10'], color=col, alpha=1/4, label='10th/90th Percentile')
lgd_items += [ax.fill_between(x, wind_smoothed['p25'], wind_smoothed['p75'], facecolor=col, edgecolor=None, alpha=1/2, label='25th-75th Percentile')]
lgd_items += ax.plot(x, wind_smoothed['p50'], color='k', label='Median (1991-2020)')
lgd_items += ax.plot(x[:daily_wind.shape[0]], daily_wind['Gust'], ls='none', marker='.', color=col, label='2024 Observations')
ax.plot(x, wind_smoothed['p90'], color=col, alpha=1/4)
ax.set_ylim([0, 100])
ax.set_xlim([x[0], x[-1]])
ax.set_ylabel('Peak Wind Gust (kts)')
lgd = ax.legend(lgd_items, ['10th/90th Percentile', '25th-75th Percentile', 'Median (1991-2020)', '2023 Observations'], 
                bbox_to_anchor=(1, 1), loc='upper left', frameon=False)
ax.xaxis.set_major_locator(month_locator)
ax.xaxis.set_major_formatter(month_formats)
ax.set_title('Bermuda daily Peak Wind Gusts', loc='left')
plt.grid(ls=':')
plt.savefig('../smoothed_wind_climatology.png', dpi=300, bbox_inches='tight', bbox_extra_artists=[lgd,])
plt.show()

# combine the raw and smoothed data
wind_climo_combined = pd.DataFrame(wind_climo)
for stat in stats:
    wind_climo_combined['p' + str(stat) + '_sm'] = wind_smoothed['p' + str(stat)]

wind_climo_combined.to_csv(home_pth + '/wind_climo_data_1991-2020.csv', index=False)


