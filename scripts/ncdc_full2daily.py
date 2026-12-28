import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import datetime as dt


# Read the ncdc sub-daily data
colnames = ['DATE', 'TIME', 'WIND, DIR', 'WIND, SPD', 'TEMP', 'DEWPT', 'SLP?', 'ALT?', '913']
dtypes = {}
for key in colnames:
    dtypes[key] = float

dtypes['DATE'], dtypes['TIME'] = str, int
subdaily = pd.read_csv('/Users/michaeljohnston/Dropbox/Climate/78016TXKF_1941-2006_reduced.txt', usecols=colnames, dtype=dtypes)

subdaily['dt'] = [dt.datetime.strptime(subdaily['DATE'].iloc[idx] + "{0:04d}".format(subdaily['TIME'].iloc[idx]), '%Y%m%d%H%M') for idx in range(subdaily['DATE'].size)]

# Run QC on the temperatures
qc_temp = [0]*subdaily['TEMP'].size
idx = 1
while idx < (subdaily['TEMP'].size-1):
    raw_temp = subdaily['TEMP'].iloc[idx]
    raw_time = subdaily['dt'].iloc[idx]
    if raw_temp == 999.9:
        qc_temp[idx] = 999.9
    else:
        curr_temp = raw_temp
        l, r = (1, 1)
        while subdaily['TEMP'].iloc[idx-l] == 999.9:
            l += 1
        while subdaily['TEMP'].iloc[idx+r] == 999.9:
            r += 1
        prev_temp, next_temp = subdaily['TEMP'].iloc[idx-l], subdaily['TEMP'].iloc[idx+r]
        prev_time, next_time = subdaily['dt'].iloc[idx-l], subdaily['dt'].iloc[idx+r]
        left_rate = abs(curr_temp - prev_temp)/((raw_time - prev_time).total_seconds()/3600)
        right_rate = abs(next_temp - curr_temp)/((next_time - raw_time).total_seconds()/3600)
        if (left_rate < 4) and (right_rate < 4):
            qc_temp[idx] = curr_temp
        else:
            qc_temp[idx] = 999.9
    idx += 1
qc_temp[0] = subdaily['TEMP'].iloc[0]
qc_temp[-1] = subdaily['TEMP'].iloc[-1]

subdaily['TEMP'] = qc_temp
# Run QC on the winds, if the one-hour change is less than a doubling
qc_wind = [0]*subdaily['WIND, SPD'].size
qc_wind[0] = subdaily['WIND, SPD'].iloc[0]
for i in range(1, subdaily['WIND, SPD'].size):
    raw_time = subdaily['dt'].iloc[i]
    raw_wind = subdaily['WIND, SPD'].iloc[i]
    if raw_wind == 999.9:
        qc_wind[i] = raw_wind
    else:
        back = 1
        while (qc_wind[i-back] == 999.9) or ((raw_time - subdaily['dt'][i-back]).total_seconds()/3600 < 1):
            back += 1
        if qc_wind[i-back] >= 10:
            if (raw_wind - qc_wind[i-back])/((raw_time - subdaily['dt'].iloc[i-back]).total_seconds()/3600) < 20:
                qc_wind[i] = raw_wind
            else:
                qc_wind[i] = raw_wind/10
        else:
            if (raw_wind - qc_wind[i-back])/((raw_time - subdaily['dt'].iloc[i-back]).total_seconds()/3600) < 15:
                qc_wind[i] = raw_wind
            else:
                qc_wind[i] = raw_wind/10

subdaily['WIND, SPD'] = qc_wind

# Aggregate to daily
daily = {}
# date
daily['date'] = [0]
# Tmax = maximum subdaily temp obs
daily['Tmax'] = [0]
# Tmin = minimum subdaily temp obs
daily['Tmin'] = [0]
# Tmean = 0.5(Tmax + Tmin)
daily['Tmean'] = [0]
# Tmean1 = mean of subdaily obs
daily['Tmean1'] = [0]
# Tdmean = mean of subdaily dewpoints
daily['Tdmean'] = [0]
# Vmax = maximum subdaily wind speed obs
daily['Vmax'] = [0]
daily['Gust'] = [0] # stored in '913'
# Pressure
# SLP?max = maximum of subdaily sea level pressure obs
daily['SLPmax'] = [0]
# SLP?min = minimum of subdaily sea level pressure obs
daily['SLPmin'] = [0]
# SLP?mean = mean of subdaily sea level pressure obs
daily['SLPmean'] = [0]
daily['ALTmax'] = [0]
daily['ALTmin'] = [0]
daily['ALTmean'] = [0]

current_date = dt.datetime.strptime(subdaily['DATE'].iloc[0], '%Y%m%d')
end_date = dt.datetime(2007, 1, 1)
ndays = int((end_date - current_date).total_seconds()//86400)
for key in daily.keys():
    daily[key] = daily[key]*ndays

year_month = 'blah'
for idx in range(ndays):
    # Date
    if year_month != current_date.strftime('%Y-%b'):
        year_month = current_date.strftime('%Y-%b')
        print('--> [', dt.datetime.now().strftime('%H:%M:%S'), '] :', year_month)
    daily['date'][idx] = current_date.strftime('%Y%m%d')
    
    # Temperatures
    subdaily_temps = [temp if temp != 999.9 else np.nan for temp in list(subdaily[subdaily['DATE'] == current_date.strftime('%Y%m%d')]['TEMP'])]
    if len(subdaily_temps) == 0:
        subdaily_temps = [np.nan]
    daily['Tmax'][idx] = np.nanmax(subdaily_temps)
    daily['Tmin'][idx] = np.nanmin(subdaily_temps)
    daily['Tmean'][idx] = 0.5*(daily['Tmax'][idx] + daily['Tmin'][idx])
    daily['Tmean1'][idx] = round(np.nanmean(subdaily_temps),1)
    
    # Dewpoint
    subdaily_temps = [temp if temp != 999.9 else np.nan for temp in list(subdaily[subdaily['DATE'] == current_date.strftime('%Y%m%d')]['DEWPT'])]
    if len(subdaily_temps) == 0:
        subdaily_temps = [np.nan]
    daily['Tdmean'][idx] = round(np.nanmean(subdaily_temps),1)
    
    # Wind speed
    subdaily_winds = [temp if temp != 999.9 else np.nan for temp in list(subdaily[subdaily['DATE'] == current_date.strftime('%Y%m%d')]['WIND, SPD'])]
    if len(subdaily_winds) == 0:
        subdaily_winds = [np.nan]
    daily['Vmax'][idx] = np.nanmax(subdaily_winds)
    
    # Wind gust
    subdaily_gust = [temp if temp != 999.9 else np.nan for temp in list(subdaily[subdaily['DATE'] == current_date.strftime('%Y%m%d')]['913'])]
    if len(subdaily_gust) == 0:
        subdaily_gust = [np.nan]
    daily['Gust'][idx] = np.nanmax(subdaily_gust)
    
    # SLP
    subdaily_slp = [temp if temp != 9999.9 else np.nan for temp in list(subdaily[subdaily['DATE'] == current_date.strftime('%Y%m%d')]['SLP?'])]
    if len(subdaily_slp) == 0:
        subdaily_slp = [np.nan]
    daily['SLPmax'][idx] = np.nanmax(subdaily_slp)
    daily['SLPmin'][idx] = np.nanmin(subdaily_slp)
    daily['SLPmean'][idx] = round(np.nanmean(subdaily_slp),1)
    
    # ALT
    subdaily_alt = [temp if temp != 9999.9 else np.nan for temp in list(subdaily[subdaily['DATE'] == current_date.strftime('%Y%m%d')]['ALT?'])]
    if len(subdaily_alt) == 0:
        subdaily_alt = [np.nan]
    daily['ALTmax'][idx] = np.nanmax(subdaily_alt)
    daily['ALTmin'][idx] = np.nanmin(subdaily_alt)
    daily['ALTmean'][idx] = round(np.nanmean(subdaily_alt),1)
    
    current_date = current_date + dt.timedelta(days=1)

daily = pd.DataFrame(daily)
daily.to_csv('../ncdc_daily.csv')
