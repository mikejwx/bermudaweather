import datetime as dt
import numpy as np
import os
import pandas as pd
import urllib.request as urlrequest


# change to the data directory
os.chdir('/Users/mcjoh/Dropbox/Climate/data/surface/')

# download last month's climate report
current_date = dt.datetime.utcnow() - dt.timedelta(days=(dt.datetime.utcnow().day + 1))
year = current_date.year
month = current_date.month
date1 = '{}{}1'.format(year, month)
date2 = '{}{}{}'.format(year, month, [28 if (month == 2) & (year%4 != 0)
                                         else 29 if (month == 2) & (year%4 == 0)
                                         else 30 if month in [4, 6, 9, 11]
                                         else 31][0])
filename = 'BWSClimateReport_{}-{}.csv'.format(date1, date2)
url = 'http://www.weather.bm/climateReport/csv_files/' + filename

urlrequest.urlretrieve(url, filename)

# read the file we've just downloaded
bws_data = pd.read_csv(filename)

# give it a proper dt column
bws_data['dt'] = [dt.datetime.strptime(date_str, ' %m/%d/%Y') for date_str in bws_data[' Date']]

# change to the climate directory
os.chdir('/Users/mcjoh/Dropbox/Climate')

# read in my daily data
my_data = pd.read_csv('daily_new.csv')
og_col = list(my_data.columns)
my_data['dt'] = [dt.datetime.strptime(date_str, '%Y-%m-%d') for date_str in my_data['date']]

# replace my data for that month with bws data
bws_data_dict = bws_data.to_dict(orient='list')
for i, date_dt in enumerate(bws_data_dict['dt']):
    my_data.loc[my_data['dt'] == date_dt, 'Tmax'] = bws_data_dict[' Max Temp C'][i]
    my_data.loc[my_data['dt'] == date_dt, 'Tmin'] = bws_data_dict[' Min Temp C'][i]
    my_data.loc[my_data['dt'] == date_dt, 'Tmean'] = bws_data_dict[' Mean Temperature C'][i]
    my_data.loc[my_data['dt'] == date_dt, 'Precip'] = bws_data_dict[' Precip. Inches'][i]
    my_data.loc[my_data['dt'] == date_dt, 'Wind'] = bws_data_dict[' Mean Wind Kts'][i]
    my_data.loc[my_data['dt'] == date_dt, 'Gust'] = bws_data_dict[' Peak Wind Kts'][i]
    my_data.loc[my_data['dt'] == date_dt, 'BWS_SST'] = bws_data_dict[' SST DEG C'][i]

# write out the qc'd data
my_data[og_col].to_csv('daily_new.csv', index=False)
