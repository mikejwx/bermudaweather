import datetime as dt
import matplotlib.pyplot as plt
import numpy as np
import os
import pandas as pd


# create a dashboard for the current conditions
os.chdir('/mnt/c/Users/mcjoh/Dropbox/CurrentWeather/')

# Read the current conditions
header = ['datetime', 'wind_direction', 'wind_speed', 'wind_gust', 'temperature', 'dewpoint', 'humidity', 'pressure', 'wx_code', 'cloud_layers', 'sky_cover', 'description']
current_wx = pd.read_csv('lastWeek.csv').to_dict(orient='list')

# Format the time string
obs_time = current_wx['datetimes'][-1]
fancy_time = dt.datetime.strptime(obs_time, '%Y-%m-%d %H:%M:%S')
fancy_time = dt.datetime.strftime(fancy_time, '%I:%M %p %a %d %b %Y')

# gather the current meteorological variables
pressure = current_wx['pressure'][-1]
humidity = current_wx['humidity'][-1]
temperature = current_wx['temperature'][-1]
wind_speed = current_wx['windspeed'][-1]
wind_gust = current_wx['windgust'][-1]
wind_direction = current_wx['winddirection'][-1]

# gather meteorological variables from 24hours ago
time24 = dt.datetime.strptime(obs_time, '%Y-%m-%d %H:%M:%S') - dt.timedelta(days=1)
td24 = [abs(dt.datetime.strptime(ot, '%Y-%m-%d %H:%M:%S') - time24).total_seconds()
         for ot in current_wx['datetimes']]
idx24 = td24.index(min(td24))

# gather variables from last 24 hours
pressure24 = current_wx['pressure'][idx24]
humidity_max, humidity_min = max(current_wx['humidity'][idx24:]), min(current_wx['humidity'][idx24:])
temperature_max, temperature_min = max(current_wx['temperature'][idx24:]), min(current_wx['temperature'][idx24:])
wind_min, wind_max = np.nanmin([current_wx['windspeed'][idx24:], current_wx['windgust'][idx24:]]), np.nanmax([current_wx['windspeed'][idx24:], current_wx['windgust'][idx24:]])

# transform to new coordinate system
theta_trans = 67.5

# convert the pressure into polar coordinates for plotting
min_p, max_p = 950, 1050
theta_bar = np.radians((360-2*theta_trans)*(pressure - min_p)/(max_p - min_p) + theta_trans)
theta_bar24 = np.radians((360-2*theta_trans)*(pressure24 - min_p)/(max_p - min_p) + theta_trans)

bar_ticklabels = np.arange(min_p, max_p + 1, 10)
bar_minor = np.arange(min_p, max_p + 1, 1)
bar_ticks = np.radians((360-2*theta_trans)*(bar_ticklabels - min_p)/(max_p - min_p) + theta_trans)
bar_minor_ticks = np.radians((360-2*theta_trans)*(bar_minor - min_p)/(max_p - min_p) + theta_trans)

# convert the humiidty into polar coordinates for plotting
min_hum, max_hum = 0, 100
theta_hum = np.radians((360-2*theta_trans)*humidity/(max_hum - min_hum) + theta_trans)
theta_hum_max = np.radians((360-2*theta_trans)*humidity_max/(max_hum - min_hum) + theta_trans)
theta_hum_min = np.radians((360-2*theta_trans)*humidity_min/(max_hum - min_hum) + theta_trans)

hum_ticklabels = np.arange(min_hum, max_hum + 1, 10)
hum_minor = np.arange(min_hum, max_hum + 1, 1)
hum_ticks = np.radians((360-2*theta_trans)*(hum_ticklabels - min_hum)/(max_hum - min_hum) + theta_trans)
hum_minor_ticks = np.radians((360-2*theta_trans)*(hum_minor - min_hum)/(max_hum - min_hum) + theta_trans)

# convert the temperature into polar coordinates for plotting
min_t, max_t = 5, 35
theta_t = np.radians((360-2*theta_trans)*(temperature - min_t)/(max_t - min_t) + theta_trans)
theta_t_max = np.radians((360-2*theta_trans)*(temperature_max - min_t)/(max_t - min_t) + theta_trans)
theta_t_min = np.radians((360-2*theta_trans)*(temperature_min - min_t)/(max_t - min_t) + theta_trans)

tmp_ticklabels = np.arange(min_t, max_t + 1, 5)
tmp_minor = np.arange(min_t, max_t + 1, 1)
tmp_ticks = np.radians((360-2*theta_trans)*(tmp_ticklabels - min_t)/(max_t - min_t) + theta_trans)
tmp_minor_ticks = np.radians((360-2*theta_trans)*(tmp_minor - min_t)/(max_t - min_t) + theta_trans)

# convert the wind_speed into polar coordinates for plotting
min_spd, max_spd = 0, 100
theta_spd = np.radians((360-2*theta_trans)*(wind_speed - min_spd)/(max_spd - min_spd) + theta_trans)
theta_gust = np.radians((360-2*theta_trans)*(wind_gust - min_spd)/(max_spd - min_spd) + theta_trans)
theta_min = np.radians((360-2*theta_trans)*(wind_min - min_spd)/(max_spd - min_spd) + theta_trans)
theta_max = np.radians((360-2*theta_trans)*(wind_max - min_spd)/(max_spd - min_spd) + theta_trans)

spd_major = np.arange(min_spd, max_spd + 1, 10)
spd_minor = np.arange(min_spd, max_spd + 1, 1)
spd_ticks = np.radians((360-2*theta_trans)*(spd_major - min_spd)/(max_spd - min_spd) + theta_trans)
spd_minor_ticks = np.radians((360-2*theta_trans)*(spd_minor - min_spd)/(max_spd - min_spd) + theta_trans)


# define some tick labels for the wind direction
dir_ticklabels = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW']
dir_ticks = np.radians(np.arange(0, 360, 45))
dir_minor_ticks = np.radians(np.arange(0, 361, 22.5))

# Change to the Dashboard directory
os.chdir('/mnt/c/Users/mcjoh/Dropbox/Climate/Dashboard')

# plot the current conditions dashboard
fig = plt.figure(figsize=(12, 8))

#################### Barometer ####################
bar_ax = fig.add_subplot(2, 3, 1, projection='polar')
bar_ax.set_facecolor('oldlace')
bar_ax.set_theta_zero_location('S')
bar_ax.set_theta_direction(-1)
bar_ax.plot((theta_bar24, theta_bar24), (0, 1), color='grey', lw=0.75)
bar_ax.annotate('', xy=(theta_bar, 1), xytext=(0, 0),
            arrowprops=dict(arrowstyle='fancy', facecolor='black'))
bar_ax.plot([0], [0], marker='o', ls='none', color='k', markersize=7.5)

# change the pressure ticks
bar_ax.set_xticks(bar_ticks)
bar_ax.set_xticklabels([str(int(label)) for label in bar_ticklabels])
bar_ax.grid(False)
bar_ax.set_ylim([0, 1])
# attempt to draw short ticks
for tick in bar_ticks:
    bar_ax.plot([tick, tick], [0.95, 1], color='k')

for tick in bar_minor_ticks:
    bar_ax.plot([tick, tick], [0.95, 1], color='k', lw=0.5)

bar_ax.plot(bar_minor_ticks, [0.95]*bar_minor_ticks.size, color='k', lw=0.5)
bar_ax.set_yticklabels([])
# Readout box
bar_ax.text(0, 0.575, 'Barometer', ha='center')
bar_ax.text(0, 0.75, '{:1.1f} hPa'.format(pressure), ha='center',
            bbox=dict(boxstyle="square", fc="w"))
for side in bar_ax.spines.keys():
    bar_ax.spines[side].set_linewidth(3)

# Flavour text
bar_ax.text(np.radians((90 + theta_trans)/2), 0.9, 'Stormy', fontsize=10, weight='bold', va='bottom', ha='left')
bar_ax.text(np.radians(360 - (90 + theta_trans)/2), 0.9, 'Fair', fontsize=10, weight='bold', va='bottom', ha='right')
bar_ax.text(0, 1.25, 'Sea-level Pressure', ha='center')
bar_ax.text(0, 7/5, 'Pressure 24-hours ago', ha='center', color='grey')

#################### Hygrometer ####################
hum_ax = fig.add_subplot(2, 3, 2, projection='polar')
hum_ax.set_facecolor('oldlace')
hum_ax.set_theta_zero_location('S')
hum_ax.set_theta_direction(-1)
hum_ax.plot((theta_hum_min, theta_hum_min), (0, 1), color='blue', lw=0.75)
hum_ax.plot((theta_hum_max, theta_hum_max), (0, 1), color='red', lw=0.75)
hum_ax.annotate('', xy=(theta_hum, 1), xytext=(0, 0),
            arrowprops=dict(arrowstyle='fancy', facecolor='black'))
hum_ax.plot([0], [0], marker='o', ls='none', color='k', markersize=7.5)

# change the humidity ticks
hum_ax.set_xticks(hum_ticks)
hum_ax.set_xticklabels([str(int(label)) for label in hum_ticklabels])
hum_ax.grid(False)
# attempt to draw short ticks
for tick in hum_ticks:
    hum_ax.plot([tick, tick], [0.95, 1], color='k')

for tick in hum_minor_ticks:
    hum_ax.plot([tick, tick], [0.95, 1], color='k', lw=0.5)

hum_ax.plot(hum_minor_ticks, [0.95]*hum_minor_ticks.size, color='k', lw=0.5)
hum_ax.set_yticklabels([])
hum_ax.set_ylim([0, 1])
# Readout box
hum_ax.text(0, 0.575, 'Hygrometer', ha='center')
hum_ax.text(0, 0.75, '{:} %'.format(humidity), ha='center',
            bbox=dict(boxstyle="square", fc="w"))
for side in hum_ax.spines.keys():
    hum_ax.spines[side].set_linewidth(3)

# Flavour text
hum_ax.text(np.radians((90 + theta_trans)/2), 0.9, 'Dry', fontsize=10, weight='bold', va='bottom', ha='left')
hum_ax.text(np.radians(360 - (90 + theta_trans)/2), 0.9, 'Humid', fontsize=10, weight='bold', va='bottom', ha='right')
hum_ax.text(0, 1.25, 'Relative Humidity', ha='center')
hum_ax.text(0, 7/5, '24-hour Minimum RH', ha='center', color='blue')
hum_ax.text(0, 1.55, '24-hour Maximum RH', ha='center', color='red')

hum_ax.text(np.pi, 1.275, 'Source: Bermuda Weather Service\nICAO:TXKF | WMO:78016', ha='center', fontsize=7.5)

#################### Thermometer ####################
tmp_ax = fig.add_subplot(2, 3, 3, projection='polar')
tmp_ax.set_facecolor('oldlace')
tmp_ax.set_theta_zero_location('S')
tmp_ax.set_theta_direction(-1)
tmp_ax.plot((theta_t_min, theta_t_min), (0, 1), color='blue', lw=0.75)
tmp_ax.plot((theta_t_max, theta_t_max), (0, 1), color='red', lw=0.75)
tmp_ax.annotate('', xy=(theta_t, 1), xytext=(0, 0),
            arrowprops=dict(arrowstyle='fancy', facecolor='black'))
tmp_ax.plot([0], [0], marker='o', ls='none', color='k', markersize=7.5)

# change the temperature ticks
tmp_ax.set_xticks(tmp_ticks)
tmp_ax.set_xticklabels([str(int(label)) for label in tmp_ticklabels])
tmp_ax.grid(False)
# attempt to draw short ticks
for tick in tmp_ticks:
    tmp_ax.plot([tick, tick], [0.95, 1], color='k')

for tick in tmp_minor_ticks:
    tmp_ax.plot([tick, tick], [0.95, 1], color='k', lw=0.5)

tmp_ax.plot(tmp_minor_ticks, [0.95]*tmp_minor_ticks.size, color='k', lw=0.5)
tmp_ax.set_yticklabels([])
tmp_ax.set_ylim([0, 1])
# Readout box
tmp_ax.text(0, 0.575, 'Thermometer', ha='center')
tmp_ax.text(0, 0.75, '{:} '.format(temperature) + '$^{\circ}$C', ha='center',
            bbox=dict(boxstyle="square", fc="w"))
for side in tmp_ax.spines.keys():
    tmp_ax.spines[side].set_linewidth(3)

# Flavour text
tmp_ax.text(np.radians((90 + theta_trans)/2), 0.9, 'Cold', fontsize=10, weight='bold', va='bottom', ha='left')
tmp_ax.text(np.radians(360 - (90 + theta_trans)/2), 0.9, 'Hot', fontsize=10, weight='bold', va='bottom', ha='right')
tmp_ax.text(0, 1.25, 'Air Temperature', ha='center')
tmp_ax.text(0, 7/5, '24-hour Minimum Temperature', ha='center', color='blue')
tmp_ax.text(0, 1.55, '24-hour Maximum Temperature', ha='center', color='red')

#################### Anemometer ####################
spd_ax = fig.add_subplot(2, 2, 3, projection='polar')
spd_ax.set_facecolor('oldlace')
spd_ax.set_theta_zero_location('S')
spd_ax.set_theta_direction(-1)
spd_ax.text(0, 1.25, 'Wind Speed', ha='center')
spd_ax.text(0, 7/5, 'Wind Gust', ha='center', color='grey')
spd_ax.text(0, 1.55, '24-Hour Range (Includes Gusts)', ha='center', color='k')
spd_ax.plot((theta_gust, theta_gust), (0, 1), color='grey', lw=0.75)
spd_ax.annotate('', xy=(theta_spd, 1), xytext=(0, 0),
            arrowprops=dict(arrowstyle='fancy', facecolor='black'))
spd_ax.plot([0], [0], marker='o', ls='none', color='k', markersize=7.5)

# change the wind_speed ticks
spd_ax.set_xticks(spd_ticks)
spd_ax.set_xticklabels([str(int(label)) for label in spd_major])
spd_ax.grid(False)
# attempt to draw short ticks
for tick in spd_ticks:
    spd_ax.plot([tick, tick], [0.95, 1], color='k')

for tick in spd_minor_ticks:
    spd_ax.plot([tick, tick], [0.95, 1], color='k', lw=0.5)

spd_ax.plot(spd_minor_ticks, [0.95]*spd_minor_ticks.size, color='k', lw=0.5)
spd_ax.set_yticklabels([])
spd_ax.set_ylim([0, 1])

# Readout box
spd_ax.text(0, 0.575, 'Anemometer', ha='center')
spd_ax.text(0, 0.75, '{:03d} '.format(int(wind_speed)) + 'kts', ha='center',
            bbox=dict(boxstyle="square", fc="w"))

for side in spd_ax.spines.keys():
    spd_ax.spines[side].set_linewidth(3)

# Flavour text
spd_x1, spd_x2 = float(spd_minor_ticks[spd_minor == 34]), float(spd_minor_ticks[spd_minor == 48])
spd_ax.fill_betweenx(x1=[spd_x1, spd_x1], x2=[spd_x2, spd_x2], y=[0, 2], fc='r', ec='none', alpha=0.25)
spd_ax.text(0.5*(spd_x1 + spd_x2), 0.5, 'Gale', fontsize=10, weight='bold', va='center', ha='center', rotation=-(np.degrees(0.5*(spd_x1 + spd_x2)) - 270), color='darkred', alpha=0.5)

spd_x1, spd_x2 = float(spd_minor_ticks[spd_minor == 48]), float(spd_minor_ticks[spd_minor == 64])
spd_ax.fill_betweenx(x1=[spd_x1, spd_x1], x2=[spd_x2, spd_x2], y=[0, 2], fc='r', ec='none', alpha=0.5)
spd_ax.text(0.5*(spd_x1 + spd_x2), 0.5, 'Storm', fontsize=10, weight='bold', va='center', ha='center', rotation=-(np.degrees(0.5*(spd_x1 + spd_x2)) - 270), color='darkred', alpha=0.75)

spd_x1, spd_x2 = float(spd_minor_ticks[spd_minor == 64]), float(spd_minor_ticks[spd_minor == 100])
spd_ax.fill_betweenx(x1=[spd_x1, spd_x1], x2=[spd_x2, spd_x2], y=[0, 2], fc='r', ec='none', alpha=0.75)
spd_ax.text(0.5*(spd_x1 + spd_x2), 0.5, 'Hurricane', fontsize=10, weight='bold', va='center', ha='center', rotation=-(np.degrees(0.5*(spd_x1 + spd_x2)) - 270), color='darkred')

spd_x1, spd_x2 = float(spd_minor_ticks[spd_minor == wind_min]), float(spd_minor_ticks[spd_minor == wind_max])
spd_ax.fill_betweenx(x1=[spd_x1, spd_x1], x2=[spd_x2, spd_x2], y=[0, 20], fc='none', ec='k', hatch='xx', alpha=1/3)

#################### Weather Vane ####################
dir_ax = fig.add_subplot(2, 2, 4, projection='polar')
dir_ax.set_facecolor('oldlace')
dir_ax.set_theta_zero_location('N')
dir_ax.set_theta_direction(-1)
dir_ax.text(np.pi, 7/5, 'Wind Direction', ha='center')
dir_ax.annotate('', xy=(np.radians(wind_direction), 1), xytext=(np.radians((wind_direction + 180)%360), 0.5),
            arrowprops=dict(arrowstyle='fancy', facecolor='black'))
dir_ax.plot([0], [0], marker='o', ls='none', color='k', markersize=7.5)

# change the wind_direction ticks
dir_ax.set_xticks(dir_ticks)
dir_ax.set_xticklabels(dir_ticklabels)
dir_ax.grid(False)
# attempt to draw short ticks
for tick in dir_ticks:
    dir_ax.plot([tick, tick], [0.95, 1], color='k')

for tick in dir_minor_ticks:
    dir_ax.plot([tick, tick], [0.95, 1], color='k', lw=0.5)

dir_ax.plot(dir_minor_ticks, [0.95]*dir_minor_ticks.size, color='k', lw=0.5)
dir_ax.set_yticklabels([])
dir_ax.set_ylim([0, 1])

# Readout box
dir_ax.text(np.pi, 0.575, 'Weather Vane', ha='center')
dir_ax.text(np.pi, 0.75, '{:03d} '.format(int(wind_direction)) + '$^{\circ}$', ha='center',
            bbox=dict(boxstyle="square", fc="w"))

for side in dir_ax.spines.keys():
    dir_ax.spines[side].set_linewidth(3)

fig.suptitle(fancy_time)
plt.subplots_adjust(wspace=0.4, hspace=0.4)
#plt.show()
plt.savefig('latest_dashboard.png', bbox_inches='tight', dpi=150)
plt.close('all')










