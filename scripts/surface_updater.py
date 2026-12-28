import numpy as np
import urllib.request as request
import pandas as pd
import datetime as dt


# Read the existing data
data = pd.read_csv('../daily_new.csv').to_dict(orient='list')

latest_txkf = pd.read_csv('../../CurrentWeather/lastWeek.csv')
latest_txkf['dt'] = [dt.datetime.strptime(dstr, '%Y-%m-%d %H:%M:%S') for dstr in latest_txkf['datetimes']]

# Read the BWS climate page
with request.urlopen('http://www.weather.bm/climate.asp') as climate_in:
    lines = str(climate_in.read()).split('\\n')

# Find the date of this report
pattern = 'Climate data recorded '
lineNum = [idx for idx in range(len(lines)) if pattern in lines[idx]][0]
date_str = lines[lineNum].split(pattern)[1].split(', \\r')[0]
new_date = dt.datetime.strptime(date_str, '%A, %B %d, %Y')
if new_date.strftime('%Y-%m-%d') not in data['date']:
    # yesterday's rain is two lines after the line with Yesterday
    pattern = 'Yesterday'
    lineNum = [idx for idx in range(len(lines)) if pattern in lines[idx]][0] + 2
    new_rain = lines[lineNum].split('<div class="right2">')[1].split('</div>')[0]
    if 'TR' in new_rain:
      new_rain = 0
    else:
      new_rain = float(new_rain[:-1])
    # Temperatures
    pattern = '\\t\\t\\t\\t\\t\\t\\t\\t<div class="right1">'
    entries = [line for line in lines if pattern in line]
    # Entries are, Tmax, Tmin, AvgTmax, ExtTmax, AvgTmin, ExtTmin, Precip(mm), etc. SST
    Tmax = entries[0].replace(pattern, '').split('&')[0]
    Tmin = entries[1].replace(pattern, '').split('&')[0]
    SST = entries[-1].replace(pattern, '').split('&')[0]
    new_data = {}
    new_data['date'], new_data['Tmax'], new_data['Tmin'], new_data['Precip'], new_data['BWS_SST'] = new_date.strftime('%Y-%m-%d'), float(Tmax), float(Tmin), new_rain, float(SST)

    # Approximate wind and Gust
    date_min = new_date + dt.timedelta(hours=3)
    date_max = new_date + dt.timedelta(days=1, hours=3)
    new_data['Wind'], new_data['Gust'] = np.max(latest_txkf.loc[(latest_txkf['dt'] >= date_min) & (latest_txkf['dt'] <= date_max), 'windspeed']), np.nanmax(latest_txkf.loc[(latest_txkf['dt'] >= date_min) & (latest_txkf['dt'] <= date_max), 'windgust'])
    
    if np.isnan(new_data['Gust']):
        new_data['Gust'] = new_data['Wind'] + 10
    
    # Append new data to the existing data
    data_keys = [key for key in data.keys()]
    for key in data_keys:
        if key in new_data.keys():
            data[key].append(new_data[key])
        else:
            data[key].append(np.nan)
    
    # Update the year to date precipitation
    if new_date.year == int(data['date'][-1][:4]):
        data['ytdPrecip'][-1] = round(data['ytdPrecip'][-2] + new_rain, 2)
    else:
        data['ytdPrecip'][-1] = round(new_rain, 2)
    
    # Update the multi-day accumulations
    for idx in range(len(data['Precip'])):
        data['7Precip'][idx] = round(np.nansum(data['Precip'][(idx-7):idx]), 2)
        data['30Precip'][idx] = round(np.nansum(data['Precip'][(idx-30):idx]), 2)
        data['90Precip'][idx] = round(np.nansum(data['Precip'][(idx-90):idx]), 2)
        data['365Precip'][idx] = round(np.nansum(data['Precip'][(idx-365):idx]), 2)
        
    # save back to daily_new.csv
    new_daily = pd.DataFrame(data)
    new_daily.to_csv('../daily_new.csv', index=False)


"""
# manually add obs
data = pd.read_csv('../daily_new.csv').to_dict(orient='list')
new_data = {}
new_data['date'] = '2023-05-06'
new_data['Tmax'] = 20.5
new_data['Tmin'] = 14.5
new_data['Precip'] = 0.47
new_data['BWS_SST'] = 22.2
for key in data.keys():
    if key in new_data.keys():
        data[key].append(new_data[key])
    else:
        data[key].append(np.nan)

data = pd.DataFrame(data)
data = data.sort_values(by='date', ignore_index=True)
data.loc[data['date'].str.startswith('2023'), 'ytdPrecip'] = np.round(np.cumsum(data.loc[data['date'].str.startswith('2023'), 'Precip']), 2)
data = data.to_dict(orient='list')
# save back to daily_new.csv
new_daily = pd.DataFrame(data)
new_daily.to_csv('../daily_new.csv', index=False)
"""