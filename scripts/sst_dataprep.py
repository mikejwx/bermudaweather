import datetime as dt
import matplotlib.pyplot as plt
import numpy as np
import os
import pandas as pd

# read the sst datasheet
sst_data = pd.read_csv('../1950_To_2020_SST_VariousSources.csv')

# create a datetime column
sst_data['datetime'] = [dt.datetime.strptime(date[:-2] + ['20' if int(date[-2:]) < 21 else '19'][0] + date[-2:], '%d-%b-%Y') for date in sst_data['TheDate']]

# sort by date
sst_data = sst_data.sort_values(by='datetime', ignore_index=True)

"""
Define a Hierarchy or observations:
 1. Bermuda Weather Service
 2. BIOS
 3. NOCF
 4. Ferry Reach
 5. Esso Pier
"""

sst_data_dict = sst_data.to_dict(orient='list')
sst_data_dict['hierarchy'] = np.zeros(sst_data.shape[0])
sst_data_dict['source'] = ['']*sst_data.shape[0]
for idx in range(sst_data.shape[0]):
    all_data = sst_data.iloc[idx]
    if not np.isnan(all_data['Bermuda Weather Service SST(C)']):
        sst_data_dict['hierarchy'][idx] = all_data['Bermuda Weather Service SST(C)'].item()
        sst_data_dict['source'][idx] = 'Bermuda Weather Service SST(C)'
    elif not np.isnan(all_data['BIOS SST(C)']):
        sst_data_dict['hierarchy'][idx] = all_data['BIOS SST(C)'].item()
        sst_data_dict['source'][idx] = 'BIOS SST(C)'
    elif not np.isnan(all_data['BIOS SST(F)']):
        sst_data_dict['hierarchy'][idx] = (all_data['BIOS SST(F)'].item() - 32)/1.8
        sst_data_dict['source'][idx] = 'BIOS SST(F)'
    elif not np.isnan(all_data['NOCF REP SST(C)']):
        sst_data_dict['hierarchy'][idx] = all_data['NOCF REP SST(C)'].item()
        sst_data_dict['source'][idx] = 'NOCF REP SST(C)'
    elif not np.isnan(all_data['NOCF LOG SST(F)']):
        sst_data_dict['hierarchy'][idx] = (all_data['NOCF LOG SST(F)'].item() - 32)/1.8
        sst_data_dict['source'][idx] = 'NOCF LOG SST(F)'
    elif not np.isnan(all_data['NOAA Ferry Reach Daily Avg SST (C)']):
        sst_data_dict['hierarchy'][idx] = all_data['NOAA Ferry Reach Daily Avg SST (C)'].item()
        sst_data_dict['source'][idx] = 'NOAA Ferry Reach Daily Avg SST (C)'
    elif not np.isnan(all_data['NOAA ESSO Pier Daily Avg SST(C)']):
        sst_data_dict['hierarchy'][idx] = all_data['NOAA ESSO Pier Daily Avg SST(C)'].item()
        sst_data_dict['source'][idx] = 'NOAA ESSO Pier Daily Avg SST(C)'

sst_data_dict['hierarchy'][sst_data_dict['hierarchy'] == 0] = np.nan
sst_data = pd.DataFrame(sst_data_dict)

colors = []
for s in sst_data_dict['source']:
    if s == 'Bermuda Weather Service SST(C)':
        colors.append('r')
    elif s == 'BIOS SST(C)' or s == 'BIOS SST(F)':
        colors.append('orange')
    elif s == 'NOCF REP SST(C)' or s == 'NOCF LOG SST(F)':
        colors.append('gold')
    elif s == 'NOAA Ferry Reach Daily Avg SST (C)':
        colors.append('k')
    elif s == 'NOAA ESSO Pier Daily Avg SST(C)':
        colors.append('olive')
    else:
        colors.append('k')

fig = plt.figure()
ax = fig.add_subplot(1, 1, 1)
ax.scatter(sst_data['datetime'], sst_data['hierarchy'], c=colors, marker='.', s=1)
ax.scatter([np.nan], [np.nan], c=['r'], marker='.', label='BWS')
ax.scatter([np.nan], [np.nan], c=['orange'], marker='.', label='BIOS')
ax.scatter([np.nan], [np.nan], c=['gold'], marker='.', label='NOCF')
ax.scatter([np.nan], [np.nan], c=['k'], marker='.', label='Ferry Reach')
ax.scatter([np.nan], [np.nan], c=['olive'], marker='.', label='ESSO Pier')
ax.legend(ncol=5, prop=dict(size=7.5), loc='upper center')
ax.set_xlim([sst_data['datetime'].min(), sst_data['datetime'].max()])
ax.set_ylim([10, 35])
ax.set_yticks(np.arange(15, 36, 5))
ax.grid()
ax.set_ylabel('Sea Surface Temperature ($^{\circ}$C)')
plt.savefig('../sst_prep.png', dpi=250, bbox_inches='tight')
plt.show()

# write the results
sst_data[['datetime', 'hierarchy']].to_csv('../daily_sst.csv', index=False)

# create a figure to demonstrate data availability each month
availability = {'month': [],
                'n_obs': [],
                'n_days': []}
dates = np.array([dt.datetime(1950, 1, 1) + dt.timedelta(days=i) 
                      for i in range(int((dt.datetime(2021, 1, 1) -  dt.datetime(1950, 1, 1)).total_seconds()/86400))])
sst_dates = [date.strftime('%Y-%m-%d') for date in list(pd.to_datetime(sst_data[['datetime', 'mean']].dropna()['datetime']))]
for date in dates:
    month = date.strftime('%Y-%m')
    if month in availability['month']:
        idx = availability['month'].index(month)
        availability['n_days'][idx] += 1
        if date.strftime('%Y-%m-%d') in sst_dates:
            availability['n_obs'][idx] += 1
    else:
        availability['month'].append(month)
        availability['n_days'].append(1)
        if date.strftime('%Y-%m-%d') in sst_dates:
            availability['n_obs'].append(1)
        else:
            availability['n_obs'].append(0)

availability = pd.DataFrame(availability)
availability['pct'] = 100*availability['n_obs']/availability['n_days']
availability['datetime'] = [dt.datetime.strptime(d, '%Y-%m') for d in availability['month']]

fig = plt.figure()
ax = fig.add_subplot(1, 1, 1)
ax.plot(availability['datetime'], availability['pct'], color='k', lw=1)
ax.set_ylim([0, 101])
ax.set_xlim([availability['datetime'].iloc[0], availability['datetime'].iloc[-1]])
ax.set_ylabel('Percentage (%)')
ax.set_xlabel('Year')
ax.set_title('Percentage of Month with Observations (1950-2020)')
ax.grid()
plt.savefig('../sst_meta.png', dpi=300, bbox_inches='tight')
plt.show()

### what's going on with ESSO Pier?
sst_data['diff'] = sst_data['NOAA ESSO Pier Daily Avg SST(C)'] - sst_data['Bermuda Weather Service SST(C)']
sst_datasel = sst_data[(sst_data['datetime'] >= dt.datetime(1995, 1, 1)) & (sst_data['datetime'] <= dt.datetime(2020, 1, 1))]

fig = plt.figure(figsize=(6, 13.5))
# row 1: the full data availability
ax = fig.add_subplot(3, 1, 1)
ax.scatter(sst_data['datetime'], sst_data['Bermuda Weather Service SST(C)'], c=['darkgreen'], s=1, label='BWS')
ax.scatter(sst_data['datetime'], sst_data['NOAA ESSO Pier Daily Avg SST(C)'], c=['purple'], s=1, label='ESSO Pier')
ax.grid()
ax.legend(fontsize=10)
ax.set_ylim([10, 35])
ax.fill_betweenx(x1=dt.datetime(2005, 1, 1), x2=dt.datetime(2007, 9, 15), y=[10, 35], facecolor='k', edgecolor='none', alpha=1/5)
ax.set_ylabel('Sea Surface Temperature ($^{\circ}$C)')

# row 2: zoomed to the weird data
ax = fig.add_subplot(3, 1, 2)
ax.scatter(sst_data['datetime'], sst_data['Bermuda Weather Service SST(C)'], c=['darkgreen'], s=1, label='BWS')
ax.scatter(sst_data['datetime'], sst_data['NOAA ESSO Pier Daily Avg SST(C)'], c=['purple'], s=1, label='ESSO Pier')
ax.grid()
ax.legend(fontsize=10)
ax.annotate(xy=(dt.datetime(2006, 2, 1), 12.5), xytext=(dt.datetime(2006, 6, 15), 10), ha='center', va='bottom',
            text='ESSO Pier up to 5$^{\circ}$C lower than BWS')
ax.set_xlim([dt.datetime(2003, 1, 1), dt.datetime(2010, 1, 1)])
ax.fill_betweenx(x1=dt.datetime(2005, 1, 1), x2=dt.datetime(2007, 9, 15), y=[10, 35], facecolor='k', edgecolor='none', alpha=1/5)
ax.set_ylim([10, 35])
ax.set_ylabel('Sea Surface Temperature ($^{\circ}$C)')

# row 3: the difference for the zoomed period
ax = fig.add_subplot(3, 1, 3)
ax.scatter(sst_data['datetime'], sst_data['diff'], c=['k'], s=1)
ax.grid()
ax.set_xlim([dt.datetime(2003, 1, 1), dt.datetime(2010, 1, 1)])
ax.fill_betweenx(x1=dt.datetime(2005, 1, 1), x2=dt.datetime(2007, 9, 15), y=[-7, 7], facecolor='k', edgecolor='none', alpha=1/5)
ax.set_ylim([-7, 7])
ax.set_ylabel('ESSO Pier - BWS ($^{\circ}$C)')
plt.savefig('../BWS_vs_ESSO.png', dpi=300, bbox_inches='tight')
plt.show()


