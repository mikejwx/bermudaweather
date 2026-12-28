import urllib.request as urllib
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import datetime as dt
import pandas as pd


dropbox_path = '/mnt/c/Users/mcjoh/Dropbox/CurrentWeather/'
#figure_path = r'C:\Users\mcjoh\Dropbox\CurrentWeather\\'
figure_path = dropbox_path

my_url = "http://www.weather.bm/climateReportHourly/climateReportHourly.asp"

### variables of interest ###
# all keys from the url
keys = ['datetimes', 'datetimes_utc', 'winddirection', 'windspeed', 'windgust', 'temperature', 
        'dewpoint', 'humidity', 'pressure', 'weather', 'cloudlayers', 
        'skycover', 'remarks', 'age_days']

# keys that contain integers
keys_int = ['winddirection', 'windspeed', 'windgust', 'humidity', 'skycover']

# keys that contain floats
keys_float = ['temperature', 'dewpoint', 'pressure']

# read in the previous observations
my_observations = pd.read_csv(dropbox_path + 'lastWeek.csv', usecols=keys[:-1])
my_observations = my_observations.to_dict(orient='list')
if 'datetimes_utc' not in list(my_observations.keys()):
    my_observations['datetimes_utc'] = ['' for i in range(len(my_observations['datetimes']))]

# read the url
f = urllib.urlopen(my_url)
myfile = str(f.read())
f.close()

### Start parsing the url's table ###
myfile = myfile.split('<tr')

### the tabulated observations start at line 19 ###
myfile = myfile[19:]
counter = 0

# Read the most recent observations
for line in myfile:
    observation = [ob.replace('>', '').replace('</', '') for ob in line.split('td')]
    if len(observation) == 33:
        # we are working with the numbers
        # get the datetime in Local Time
        my_observations['datetimes'].append(str(dt.datetime.strptime(observation[1], '%m/%d/%Y %H:%M')))
        # get the datetime in UTC
        my_observations['datetimes_utc'].append(str(dt.datetime.strptime(observation[3], '%m/%d/%Y %H:%M')))
        # get the wind direction in degrees true
        if observation[5] == 'VRB':
            my_observations['winddirection'].append(np.nan)
        else:
            my_observations['winddirection'].append(int(observation[5]))
        # get the wind speed in knots
        my_observations['windspeed'].append(int(observation[7]))
        # get the wind gust in knots
        if observation[13] != '&nbsp;':
            my_observations['windgust'].append(int(observation[13]))
        else:
            my_observations['windgust'].append(np.nan)
        # get the air temperature in C
        my_observations['temperature'].append(float(observation[19]))
        # get the dewpoint in C
        my_observations['dewpoint'].append(float(observation[23]))
        # get the relative humidity in %
        my_observations['humidity'].append(int(observation[27]))
        # get the pressure in hPa
        my_observations['pressure'].append(float(observation[29]))
    elif len(observation) == 15:
        if counter == 0:
            counter += 1
        else:
            # we are working with sky cover
            # get the weather
            my_observations['weather'].append(observation[5])
            # get the cloud layers
            my_observations['cloudlayers'].append(observation[7].replace(' style=d"text-align:left;"', ''))
            # get the sky cover in oktas
            my_observations['skycover'].append(int(observation[9]))
            # get any remarks
            my_observations['remarks'].append(observation[11].replace(' style="text-align:left;"', ''))

# convert back to pd.DataFrame
my_observations = pd.DataFrame(my_observations)

# drop duplicates by date
my_observations = my_observations.drop_duplicates(subset='datetimes_utc')

# convert the datetimes into datetime objs
my_observations['datetimes'] = pd.to_datetime(list(my_observations['datetimes']))

# sort by date
my_observations = my_observations.sort_values(by='datetimes', ignore_index=True, ascending=True)

# remove observations more than 7 days old
my_observations['age_days'] = np.array([(dt.datetime.now().date() - obs_date['datetimes'].date()).days for i, obs_date in my_observations.iterrows()])
my_observations = my_observations[my_observations['age_days'] < 5].reset_index()

end_date = dt.datetime.now()
start_date = end_date - dt.timedelta(days=5)

##### make the figure #####
# formatting parameters
days = mdates.HourLocator(interval = 12)
hours = mdates.HourLocator(interval = 3)
myFmt = mdates.DateFormatter('%H:%M\n%d-%b')
datemin = my_observations['datetimes'][0].date()
datemax = my_observations['datetimes'].iloc[-1].date() + dt.timedelta(1)
fsize = 10

fig = plt.figure(figsize=(10, 12))
ax1 = plt.subplot(311)
lgd1, = ax1.plot(my_observations['datetimes'], my_observations['temperature'], 'k', label = 'Temperature ($^{\circ}$C)')
lgd2, = ax1.plot(my_observations['datetimes'], my_observations['dewpoint'], 'r', label = 'Dewpoint ($^{\circ}$C)')
ax2 = ax1.twinx()
lgd3, = ax2.plot(my_observations['datetimes'], my_observations['humidity'], 'b', lw=1, label = 'Relative Humidity (%)')
plt.legend([lgd1, lgd2, lgd3], ['Temperature', 'Dewpoint', 'Relative Humidity'], loc='upper center', bbox_to_anchor=(0.5, 1.15), ncol=4)
ax1.set_xticklabels([], fontsize=fsize)
ax1.xaxis.set_major_locator(days)
ax1.xaxis.set_major_formatter(myFmt)
ax1.xaxis.set_minor_locator(hours)
ax1.set_xlim(datemin, datemax)
ax1.set_ylabel('Temperature ($^{\circ}$C)', fontsize = fsize)
ax1.grid(color='lightgrey', ls=':', lw=1)
ax2.set_ylabel('Relative Humidity (%)', fontsize = fsize)
ax2.set_ylim([np.max([5*int(np.min(my_observations['humidity'])/5)-5, 0]), np.min([5*int(np.max(my_observations['humidity'])/5)+5, 101])])

ax3 = plt.subplot(312)
lgd4, = ax3.plot(my_observations['datetimes'], my_observations['windspeed'], 'k', label='Wind Speed (kts)')
lgd5, = ax3.plot(my_observations['datetimes'], my_observations['windgust'], color='darkred', marker='x', ls='none', label='Wind Gusts (kts)')
ax3.grid(color='lightgrey', ls=':', lw=1)
beaufort_x = [datemin, datemax]
wind_max = 5*int(np.nanmax([my_observations['windspeed'], my_observations['windgust']])/5)+5
if wind_max >= 34:
    ax3.fill_between(beaufort_x, [34, 34], [48, 48], facecolor='r', edgecolor='none', alpha=0.25)
    ax3.text(x=beaufort_x[0], y=35, s='Gale', color='darkred', weight='bold', alpha=1/3)
    if wind_max >= 48:
        ax3.fill_between(beaufort_x, [48, 48], [64, 64], facecolor='r', edgecolor='none', alpha=0.5)
        ax3.text(x=beaufort_x[0], y=49, s='Storm', color='darkred', weight='bold', alpha=2/3)
        if wind_max >= 64:
            ax3.fill_between(beaufort_x, [64, 64], [200, 200], facecolor='r', edgecolor='none', alpha=0.75)
            ax3.text(x=beaufort_x[0], y=65, s='Hurricane', color='darkred', weight='bold')
ax4 = ax3.twinx()
lgd6, = ax4.plot(my_observations['datetimes'], my_observations['winddirection'], 'bo', markersize=10/3, label='Wind Direction')
plt.legend([lgd4, lgd5, lgd6], ['Wind Speed', 'Wind Gust', 'Wind Direction'], loc='upper center', bbox_to_anchor=(0.5, 1.15), ncol = 3)
ax3.set_xticklabels([], fontsize=fsize)
ax3.xaxis.set_major_locator(days)
ax3.xaxis.set_major_formatter(myFmt)
ax3.xaxis.set_minor_locator(hours)
ax3.set_xlim(datemin, datemax)
ax3.set_ylabel('Wind Speed (kts)', fontsize = fsize)
ax3.set_ylim([0, wind_max])
ax4.set_ylabel('Wind Direction ($^{\circ}$)', fontsize = fsize)
ax4.set_ylim([0, 360])
ax4.set_yticks(np.arange(0, 360.1, 45.))
ax4.set_yticklabels(['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW', 'N'])

ax = plt.subplot(313)
ax.plot(my_observations['datetimes'], my_observations['pressure'], 'k', label = 'Pressure (hPa)')
ax.grid(color='lightgrey', ls=':', lw=1)
ax.set_xticklabels([], fontsize=fsize)
ax.xaxis.set_major_locator(days)
ax.xaxis.set_major_formatter(myFmt)
ax.xaxis.set_minor_locator(hours)
ax.set_xlim(datemin, datemax)
ax.set_ylabel('Pressure (hPa)', fontsize = fsize)
ax.set_xlabel('Local Time', fontsize = fsize)
plt.legend(loc='upper center', bbox_to_anchor=(0.5, 1.15))

plt.suptitle('Observations at TXKF for the last 5-days\nSource: Bermuda Weather Service (www.weather.bm)\nLast Updated: ' + my_observations['datetimes'].iloc[-1].strftime('%I:%M%p %d-%b-%Y'), fontsize = fsize)

fig.subplots_adjust(hspace=0.3)
plt.savefig(figure_path + 'latest_TXKF.png', dpi=300, bbox_inches='tight')
plt.close('all')

# write the updated lastWeek.csv
my_observations.to_csv(dropbox_path + 'lastWeek.csv', index=False)
print("Completed updating current weather.")

##### get the tides #####
start_date = end_date - dt.timedelta(days=2)
wl_data = {}

for product in ['water_level', 'predictions']:
    my_url = 'https://tidesandcurrents.noaa.gov/api/datagetter?product=' + product + '&application=NOS.COOPS.TAC.WL&begin_date=' + start_date.strftime('%Y%m%d') + '&end_date=' + end_date.strftime('%Y%m%d') + '&datum=MHHW&station=2695535&time_zone=lst_ldt&units=metric&interval=6&format=csv'
    
    urllib.urlretrieve(my_url, dropbox_path + product + '.csv')
    
    wl_data[product] = pd.read_csv(dropbox_path + product + '.csv', usecols=[0, 1]).to_dict(orient='list')
    
    wl_data[product]['Date Time'] = [dt.datetime.strptime(date_in, '%Y-%m-%d %H:%M') for date_in in wl_data[product]['Date Time']]

# figure formatting
myFmt = mdates.DateFormatter('%H:%M\n%d-%b')

# make the figure
fig = plt.figure(figsize=(10,5))
ax = fig.add_subplot(1, 2, 1)
ax.plot(wl_data['water_level']['Date Time'], wl_data['water_level'][' Water Level'], color='r', lw=1.5, label='Water Level')
ax.plot(wl_data['predictions']['Date Time'], wl_data['predictions'][' Prediction'], color='k', lw=0.75, label='Astronomical Tide')
ax.plot([wl_data['predictions']['Date Time'][0] - dt.timedelta(days=1), wl_data['predictions']['Date Time'][-1] + dt.timedelta(days=1)], [0.0, 0.0], color='k', lw = 0.75, ls='--')
ax.text(wl_data['water_level']['Date Time'][0], 0.0, 'Normally dry coastal areas begin to flood above this height', size='small', va='bottom', ha='left', color='grey')
ax.plot([wl_data['predictions']['Date Time'][0] - dt.timedelta(days=1), wl_data['predictions']['Date Time'][-1] + dt.timedelta(days=1)], [0.4572, 0.4572], color='k', lw = 0.75, ls='--')
ax.text(wl_data['water_level']['Date Time'][0], 0.4572, 'Minor coastal flooding has historically occurred above this height', size='small', va='bottom', ha='left', color='grey')
ax.set_title('Latest: {:+.2f}m | Max: {:+.2f}m'.format(wl_data['water_level'][' Water Level'][-1], np.nanmax(wl_data['water_level'][' Water Level'])), loc='left')
ax.set_ylabel('Water Level (m)')
ax.set_xlim([wl_data['predictions']['Date Time'][0], wl_data['predictions']['Date Time'][-1]])
ax.set_xticklabels([], fontsize = fsize)
ax.xaxis.set_major_locator(days)
ax.xaxis.set_major_formatter(myFmt)
ax.xaxis.set_minor_locator(hours)
lgd = ax.legend(loc='lower center', bbox_to_anchor=(0.5, -0.3), ncol=2)

ax = fig.add_subplot(1, 2, 2)
wl_data['residual'] = (np.array(wl_data['water_level'][' Water Level']) - np.array(wl_data['predictions'][' Prediction'][:len(wl_data['water_level'][' Water Level'])]))
ax.plot(wl_data['water_level']['Date Time'], wl_data['residual'], color='b', lw=1.5, label='Residual')
ax.plot([wl_data['predictions']['Date Time'][0] - dt.timedelta(days=1), wl_data['predictions']['Date Time'][-1] + dt.timedelta(days=1)], [0.0, 0.0], color='k', lw = 0.75, ls='--')
ax.set_title('Latest: {:+.2f}m | Max: {:+.2f}m'.format(wl_data['residual'][-1], np.nanmax(wl_data['residual'])), loc='left')
ax.set_ylabel('Residual Water Level (m)')
ax.set_ylim([np.nanmin([np.nanmin(wl_data['residual'])-0.05, -0.1]), np.nanmax(wl_data['residual'])+0.05])
ax.set_xlim([wl_data['predictions']['Date Time'][0], wl_data['predictions']['Date Time'][-1]])
ax.set_xticklabels([], fontsize = fsize)
ax.xaxis.set_major_locator(days)
ax.xaxis.set_major_formatter(myFmt)
ax.xaxis.set_minor_locator(hours)
fig.get_axes()[0].annotate('Water Levels at Ferry Reach for the last 2-days\nSource: https://tidesandcurrents.noaa.gov/stationhome.html?id=2695535\nLast Updated: ' + wl_data['water_level']['Date Time'][-1].strftime('%I:%M%p %d-%b-%Y'), (0.5, 0.95),
xycoords='figure fraction', ha='center', va='top')
fig.subplots_adjust(wspace=0.3, top=0.8, bottom=0.2, left=0.1, right=0.975)
plt.savefig(figure_path + 'tides.png', bbox_extra_artists=(lgd,), dpi=300)
plt.close('all')
