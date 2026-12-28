"""
Create plots of wind gusts
- EEF of wind gusts (all data)
"""
import datetime as dt
import numpy as np
import matplotlib.pyplot as plt
import pandas as pd


# read the daily_new.csv
data = pd.read_csv(r'C:\Users\mcjoh\Dropbox\Climate\daily_new.csv')

# extract the wind gust data
gusts = data[['date', 'Gust']]
gusts['dt'] = [dt.datetime.strptime(date, '%Y-%m-%d') for date in gusts['date'].to_list()]

##### Do the analysis ####
# replace the NaN with -1 so that it gets sorted properly
gusts['Gust'] = [gust if not np.isnan(gust) else -1 for gust in gusts['Gust'].to_list()]

# only retain gusts since 1949
gusts = gusts[gusts['dt'] > dt.datetime(1949,1,1)]

# sort the gusts and give a return period
gusts_sort = gusts.sort_values(by='Gust', ascending=False)
gusts_sort['Return Period'] = 75/(np.arange(gusts_sort.shape[0]) + 1)

##### Make the Plot #####
fig = plt.figure()
ax = fig.add_subplot(111)
ax.scatter(gusts_sort['Return Period'], gusts_sort['Gust'])
ax.semilogx()
ax.grid()
