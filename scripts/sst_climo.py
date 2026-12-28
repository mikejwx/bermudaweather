import datetime as dt
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import os
import pandas as pd

from matplotlib.legend import Legend


home_pth = r'C:\\Users\\mcjoh\\'

# prepare the 1991-2020 sst climatology
sst_data = pd.read_csv(home_pth + '/Dropbox/Climate/daily_sst.csv')

# add a datetime columns
sst_data['dt'] = [dt.datetime.strptime(date, '%Y-%m-%d') for date in sst_data['datetime']]
sst_data['year'] = [date.year for date in sst_data['dt']]
sst_data['month'] = [date.month for date in sst_data['dt']]
sst_data['day'] = [date.day for date in sst_data['dt']]

sst_data_dict = sst_data.to_dict(orient='list')

# init a new dict and collect the 10th, 25th, median, 75th, and 90th percentiles for each day
stats = [10, 25, 50, 75, 90]
sst_climo = {}
sst_climo['date'] = []
for p in stats:
    sst_climo['p'+str(p)] = []

# for each day find each statistic
date = dt.datetime(2020, 1, 1)
while date < dt.datetime(2021, 1, 1):
    sst_climo['date'].append(date.strftime('%Y-%m-%d'))
    obs = np.array(sst_data_dict['hierarchy'])[(np.array(sst_data_dict['month']) == date.month)*(np.array(sst_data_dict['day']) == date.day)*(np.array(sst_data_dict['year']) >= 1991)*(np.array(sst_data_dict['year']) <= 2020)]
    for stat in stats:
        sst_climo['p' + str(stat)].append(np.nanpercentile(obs, stat))
    
    date += dt.timedelta(days=1)

# plot the unsmoothed data
col = 'darkblue'
x = [dt.datetime.strptime('2023-' + '-'.join(d.split('-')[1:]), '%Y-%m-%d') for d in sst_climo['date'] if d != '2020-02-29']
month_locator = mdates.MonthLocator()
month_formats = mdates.DateFormatter('%d %b')

lgd_items = []
fig = plt.figure(figsize=(10, 6))
ax = fig.add_subplot(1, 1, 1)
lgd_items += ax.plot(x, sst_climo['p10'], color=col, alpha=1/3, label='10th/90th Percentile')
lgd_items += [ax.fill_between(x, sst_climo['p25'], sst_climo['p75'], facecolor=col, edgecolor=None, alpha=2/3, label='25th-75th Percentile')]
lgd_items += ax.plot(x, sst_climo['p50'], color=col, label='Median (1991-2020)')
ax.plot(x, sst_climo['p90'], color=col, alpha=1/3)
ax.set_xlim([x[0], x[-1]])
ax.set_ylim([16, 32])
ax.set_ylabel('Sea Surface Temperature ($^{\circ}$C)')
lgd = ax.legend(lgd_items, ['10th/90th Percentile', '25th-75th Percentile', 'Median (1991-2020)'], bbox_to_anchor=(1, 1), loc='upper left', frameon=False)
ax.xaxis.set_major_locator(month_locator)
ax.xaxis.set_major_formatter(month_formats)
ax.set_title('Raw Data')
plt.grid(axis='x', ls=':')
plt.savefig(home_pth + '/Dropbox/Climate/raw_sst_climatology.png', bbox_inches='tight', bbox_extra_artists=[lgd])
plt.show()

# smoothify it with centred 31-day running mean
sst_smoothed = {}
sst_smoothed['date'] = sst_climo['date']
for stat in stats:
    key = 'p' + str(stat)
    sst_smoothed[key] = [np.nanmean([sst_climo[key][j%len(sst_climo[key])] for j in np.arange(i-15,i+16)]) for i in range(len(sst_climo[key]))]

sst_smoothed = pd.DataFrame(sst_smoothed)
sst_smoothed = sst_smoothed[sst_smoothed['date'] != '2020-02-29']
sst_smoothed['datetime'] = pd.to_datetime(sst_smoothed['date'])
x = list(sst_smoothed['datetime'])
### read some sst data
daily = pd.read_csv('../daily_new.csv')
daily_sst = daily.loc[daily['date'].str.startswith('2023'), ['date', 'BWS_SST']]

# plot the smoothed data
lgd_items = []
fig = plt.figure(figsize=(10, 6))
ax = fig.add_subplot(1, 1, 1)
lgd_items += ax.plot(x, sst_smoothed['p10'], color=col, alpha=1/4, label='10th/90th Percentile')
lgd_items += [ax.fill_between(x, sst_smoothed['p25'], sst_smoothed['p75'], facecolor=col, edgecolor=None, alpha=1/2, label='25th-75th Percentile')]
lgd_items += ax.plot(x, sst_smoothed['p50'], color='k', label='Median (1991-2020)')
lgd_items += ax.plot(x[:daily_sst.shape[0]], daily_sst['BWS_SST'], color=col, label='2023 Observations')
ax.plot(x, sst_smoothed['p90'], color=col, alpha=1/4)
ax.set_ylim([15, 35])
ax.set_xlim([x[0], x[-1]])
ax.set_ylabel('Sea Surface Temperature ($^{\circ}$C)')
lgd = ax.legend(lgd_items, ['10th/90th Percentile', '25th-75th Percentile', 'Median (1991-2020)', '2023 Observations'], 
                bbox_to_anchor=(1, 1), loc='upper left', frameon=False)
ax.xaxis.set_major_locator(month_locator)
ax.xaxis.set_major_formatter(month_formats)
ax.set_title('Bermuda daily Sea Surface Temperature', loc='left')
plt.grid(ls=':')
plt.savefig('../smoothed_sst_climatology.png', dpi=300, bbox_inches='tight', bbox_extra_artists=[lgd,])
plt.show()

# combine the raw and smoothed data
sst_climo_combined = pd.DataFrame(sst_climo)
for stat in stats:
    sst_climo_combined['p' + str(stat) + '_sm'] = sst_smoothed['p' + str(stat)]

sst_climo_combined.to_csv(home_pth + '/sst_climo_data.csv', index=False)


