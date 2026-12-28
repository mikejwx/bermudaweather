import datetime as dt
import numpy as np
import os
import pandas as pd
import urllib.request as urlrequest

from pandas.tseries.offsets import MonthBegin


# change to the climate directory
os.chdir('/mnt/c/Users/mcjoh/Dropbox/Climate')

# read in my daily data
my_data = pd.read_csv('daily_new.csv')
og_col = list(my_data.columns)
my_data['dt'] = [dt.datetime.strptime(date_str, '%Y-%m-%d') for date_str in my_data['date']]
my_data['month'] = [d.strftime('%Y-%m') for d in list(my_data['dt'])]

# change to the data directory
os.chdir('/mnt/c/Users/mcjoh/Dropbox/Climate/data/surface/')

# back-fill all available data!
date_now = dt.datetime.utcnow()
current_date = dt.datetime(date_now.year, date_now.month, 1) - dt.timedelta(days=90)
end_date = dt.datetime.strptime(str(date_now + MonthBegin(1)).split(' ')[0], '%Y-%m-%d')
while current_date < end_date:
    print("qc'ing " + current_date.strftime('%Y-%m-%d'))
    year = current_date.year
    month = current_date.month
    date1 = '{}{}1'.format(year, month)
    if date_now.month == month:
        date2  ='{}{}{}'.format(year, month, date_now.day - 1)
    else:
        date2 = '{}{}{}'.format(year, month, [28 if (month == 2) & (year%4 != 0)
                                                    else 29 if (month == 2) & (year%4 == 0)
                                                    else 30 if month in [4, 6, 9, 11]
                                                    else 31][0])
    filename = 'BWSClimateReport_{}-{}.csv'.format(date1, date2)
    url = 'https://www.weather.bm/climateReport/csv_files/' + filename
    
    if filename not in os.listdir():
        urlrequest.urlretrieve(url, filename)
    
    # read the file we've just downloaded
    bws_data = pd.read_csv(filename)
    
    # give it a proper dt column
    bws_data['dt'] = [dt.datetime.strptime(date_str, ' %m/%d/%Y') for date_str in bws_data[' Date']]
    bws_data_dict = bws_data.to_dict(orient='list')
    
    # format the bws data to align with my_data
    bws_data_for = {'date': [d.strftime('%Y-%m-%d') for d in bws_data_dict['dt']], 
                    'Tmax': [tx for tx in bws_data_dict[' Max Temp C']], 
                    'Tmin': [tx for tx in bws_data_dict[' Min Temp C']], 
                    'Tmean': [tx for tx in bws_data_dict[' Mean Temperature C']], 
                    'Tdmean': ['' for d in bws_data_dict['dt']], 
                    'Precip': [pr for pr in bws_data_dict[' Precip. Inches']], 
                    'Wind': [spd for spd in bws_data_dict[' Mean Wind Kts']], 
                    'Gust': [gust for gust in bws_data_dict[' Peak Wind Kts']],
                    'BWS_SST': [sst for sst in bws_data_dict[' SST DEG C']], 
                    'BEP_SST': ['' for d in bws_data_dict['dt']], 
                    'ytdPrecip': ['' for d in bws_data_dict['dt']], 
                    '365Precip': ['' for d in bws_data_dict['dt']], 
                    '90Precip': ['' for d in bws_data_dict['dt']], 
                    '7Precip': ['' for d in bws_data_dict['dt']],
                    '30Precip': ['' for d in bws_data_dict['dt']], 
                    'dt': [d for d in bws_data_dict['dt']],
                    'month': [d.strftime('%Y-%m') for d in bws_data_dict['dt']]}
    
    bws_data_for_df = pd.DataFrame(bws_data_for)
    
    # remove my data for this month
    my_data = my_data[my_data['month'] != '{}-{:02d}'.format(year, month)]
    
    # concat the new data
    my_data = pd.concat((my_data, bws_data_for_df))
    
    # sort
    my_data = my_data.sort_values(by='dt', ascending=True, ignore_index=True)
    
    # go to the next month
    while current_date.month == month:
        current_date += dt.timedelta(days=1)

# if this is for the current month, remove all other files for this month
fnames = [fname for fname in os.listdir() if fname.endswith('.csv')]
for fname in fnames:
    if fname.startswith('BWSClimateReport_{}{}'.format(date_now.year, date_now.month)):
        os.remove(fname)

# recalculate the precipitation metrics
unique_years = np.unique(my_data['dt'].dt.year)
for year in unique_years:
    my_data.loc[my_data['dt'] >= dt.datetime(year, 1, 1), 'ytdPrecip'] = np.cumsum(my_data.loc[my_data['dt'] >= dt.datetime(year, 1, 1), 'Precip']).round(2)

# change back to the climate directory
os.chdir('/mnt/c/Users/mcjoh/Dropbox/Climate')

# write out the qc'd data
my_data[og_col].to_csv('daily_new.csv', index=False)
