import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import datetime as dt


# Read in the data
daily = pd.read_csv('../Daily_old.csv', nrows=25870).to_dict(orient='list')
# Fix the dates by changing yy to yyyy
daily_dates = [date[:-2] + ['19' if int(date[-2:]) > 48 else '20'][0] + date[-2:] for date in daily['Date']]
# Convert to datetime instances
daily['Date'] = [dt.datetime.strptime(date, '%d-%b-%Y') for date in daily_dates]
for key in ['Max', 'Min', 'Mean', 'Precip', 'BWS_SST', 'BEP_SST', 'Gust']:
    daily[key] = [np.float(tmp) if tmp != '-' else np.nan for tmp in daily[key]]

daily_ncdc = pd.read_csv('../ncdc_daily.csv').to_dict(orient='list')
daily_ncdc['date'] = [dt.datetime.strptime(str(date), '%Y%m%d') for date in daily_ncdc['date']]
daily_ncdc['Tmax'] = [np.float(tmp) for tmp in daily_ncdc['Tmax']]

# Create the new dataset
new_daily = {}
all_dates = [d for d in daily_ncdc['date'] if d not in daily['Date']] + list(daily['Date'])
new_daily['date'] = [date.strftime('%Y-%m-%d') for date in all_dates]
new_daily['Tmax'] = [np.nan]*len(new_daily['date'])
new_daily['Tmin'] = [np.nan]*len(new_daily['date'])
new_daily['Tmean'] = [np.nan]*len(new_daily['date'])
new_daily['Tdmean'] = [np.nan]*len(new_daily['date'])
new_daily['Precip'] = [np.nan]*len(new_daily['date'])
new_daily['Wind'] = [np.nan]*len(new_daily['date']) #####
new_daily['Gust'] = [np.nan]*len(new_daily['date'])
new_daily['BWS_SST'] = [np.nan]*len(new_daily['date'])
new_daily['BEP_SST'] = [np.nan]*len(new_daily['date'])
new_daily['ytdPrecip'] = [np.nan]*len(new_daily['date'])

# get the Tdata
ytdPrecip = 0
data_year = 1941
for idx, date in enumerate(new_daily['date']):
    # The wind is mostly in the ncdc data
    date_dt = dt.datetime.strptime(date, '%Y-%m-%d')
    if date_dt in daily_ncdc['date']:
        # If the date isn't in daily_ncdc, then it 100% will be in daily
        df_idx = daily_ncdc['date'].index(date_dt)
        new_daily['Wind'][idx] = round(daily_ncdc['Vmax'][df_idx]/0.5144, 0)
        new_daily['Gust'][idx] = round(daily_ncdc['Gust'][df_idx]/0.5144, 0)
        new_daily['Tdmean'][idx] = round(daily_ncdc['Tdmean'][df_idx], 1)
        new_daily['ytdPrecip'][idx] = np.nan
    
    if date_dt not in daily['Date']:
        new_daily['Tmax'][idx] = round(daily_ncdc['Tmax'][df_idx], 1)
        new_daily['Tmin'][idx] = round(daily_ncdc['Tmin'][df_idx], 1)
        new_daily['Tmean'][idx] = round(daily_ncdc['Tmean'][df_idx], 1)
    else:
        df_idx = daily['Date'].index(date_dt)
        new_daily['Tmax'][idx] = round((daily['Max'][df_idx] - 32)/1.8, 1)
        new_daily['Tmin'][idx] = round((daily['Min'][df_idx] - 32)/1.8, 1)
        new_daily['Tmean'][idx] = round((daily['Mean'][df_idx] - 32)/1.8, 1)
        new_daily['Precip'][idx] = daily['Precip'][df_idx]
        new_daily['BWS_SST'][idx] = daily['BWS_SST'][df_idx]
        new_daily['BEP_SST'][idx] = daily['BEP_SST'][df_idx]
        if not np.isnan(daily['Gust'][df_idx]):
            new_daily['Gust'][idx] = daily['Gust'][df_idx]
        if date_dt.year == data_year:
            ytdPrecip += daily['Precip'][df_idx]
        else:
            ytdPrecip = daily['Precip'][df_idx]
            data_year = date_dt.year
        new_daily['ytdPrecip'][idx] = round(ytdPrecip,2)

new_daily = pd.DataFrame(new_daily)
new_daily.to_csv('../daily_new.csv', index=False)
