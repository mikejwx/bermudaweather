import numpy as np
import matplotlib.pyplot as plt
import datetime as dt
import matplotlib.dates as mdates
# Mechanics includes functionality to deal with GFS rainfall forecasts from NOMADS
# Need to build in interface to NOMADS into mechanics
import mechanics
import pandas as pd


##### Get the GFS forecast rain total each day #####
# daily precip forecast
#forecast = mechanics.getData(myVar='apcpsfc', myTimes=[0,58], runtime='00')

# Find the times at the start of the meteorological day i.e. 06 UTC
#idx_start = [idx for idx in range(len(forecast['time'])) if forecast['time'][idx].hour == 6]
#forecast['apcpsfc'] = np.where(forecast['apcpsfc'] < 0.1, 0, forecast['apcpsfc'])

# Remove the missing data
#forecast['apcpsfc'] = np.where(forecast['apcpsfc'] == forecast['missing_value'], 0, forecast['apcpsfc'])

#finalForecast = []
#for it in range(1, len(idx_start)):
#    finalForecast.append(forecast['apcpsfc'][idx_start[it]] - forecast['apcpsfc'][idx_start[it-1]])

# Convert units to inches and dates to datetime
#finalForecast = np.array(finalForecast)/25.4
#forecastdates = [time.strftime('%d-%b-%Y') for time in forecast['time'][idx_start[:-1]]]
#forecastdates = np.array([dt.datetime.strptime(time, '%d-%b-%Y') for time in forecastdates])
nDays = 0 #len(forecastdates)
#finalForecast = finalForecast.reshape(nDays)

##### Read the previous observed rain totals #####
RainData = pd.read_csv('/mnt/c/Users/mcjoh/Dropbox/Climate/daily_new.csv',
                       usecols=['date', 'Precip']).to_dict(orient='list')

# convert the rain data into datetime and float arrays
RainData['date'] = np.array([dt.datetime.strptime(date_in, '%Y-%m-%d') for date_in in RainData['date']])
# Only include data starting from 1 Jan 1949
start_point = [idx for idx, date in enumerate(RainData['date']) if date == dt.datetime(1949, 1, 1)][0]
RainData['date'] = RainData['date'][start_point:]
RainData['rain'] = np.array([float(rain_in) for rain_in in RainData['Precip'][start_point:]])

##### Define some constants #####
CatchArea = 126.0 # m^2, guttered catchment area of a typical bermuda house
TankCap = 61.5 # m^3, realistic figure for tank capacity at a typical bermuda house
Consume = 0.411 # m^3, typical daily consumption per bermuda household (137 Litres/day/occupant = 0.137 * 3 occupants), converted to m^3
Load = 8.2 # m^3, 2 loads from water truck (1800 Gallons)

##### Initialise the data #####
TankVol = [TankCap*1] # initialise the Tank Volume
Loads = [0] # initial number of loads of water

# Include the forecast rainfall
myRain = RainData['rain'] #np.concatenate((RainData['rain'], finalForecast), 0)
myDates = RainData['date'] #np.concatenate((RainData['date'], forecastdates), 0)

##### Run the tank model ####
for i in range(len(myRain)):
    R = myRain[i]
    L = 0
    if R > 0:
        Caught = R*25.4/1000 # Convert the amount of rain from inches to metres
        Caught = Caught*CatchArea # multiply by the catchment area = maximum potential amount of rain volume caught
        Caught = Caught*(0.85-0.0085/R) # multiply by some catchment efficiency = estimated actual caught rain volume
    else:
        Caught = 0
    Net = Caught - Consume # the net volume is the difference between what is caught that day and what is consumed
    TankVolNew = TankVol[-1] + Net # add the net volume to the previous day's tank volume
    if TankVolNew > TankCap:
        # if adding the net volume would cause the tank to be more full than capacity, reset to capacity
        TankVolNew = TankCap
    elif TankVolNew/TankCap < 0.15:
        # if adding the net volume reduces tank volume below a limit, 'buy' loads of water
        TankVolNew = TankVolNew + Load
        # add a water load counter
        L = 1
    # append new data to the list
    TankVol.append(TankVolNew)
    Loads.append(L)

# make plottables
TankFill = 100*np.array(TankVol)/TankCap
Loads = (15 + 100*Load/TankCap)*np.array(Loads)  # To plot the loads at the resulting level, rather than the triggering level
Loads = np.where(Loads == 0., np.nan, Loads)

### Make the plot ###
start_idx = -120 - nDays
fig = plt.figure(figsize = (9, 6))
ax = fig.add_subplot(1, 1, 1)
ax.set_facecolor('lightgrey')

# plot the tank volume
#ax.fill_between(myDates[start_idx:-nDays], np.zeros(120), TankFill[start_idx:-nDays], color='blue', edgecolor='none', alpha=0.75)
ax.fill_between(myDates[start_idx:], np.zeros(120), TankFill[start_idx:], color='blue', edgecolor='none', alpha=0.75)
# plot the forecast tank volume
#ax.fill_between(myDates[(-nDays-1):], np.zeros(nDays+1), TankFill[(-nDays-1):], facecolor='none', hatch='XXX', edgecolor='blue')

# plot a marker where a load was added
ax.plot(myDates[start_idx:], Loads[start_idx:], marker = 'D', color = 'red', ls = 'none')

# plot three horizontal dashed lines to indicate tank fill thresholds
ax.plot(myDates[start_idx:], np.ones(-start_idx)*75, color = 'yellow', ls = '--')
ax.plot(myDates[start_idx:], np.ones(-start_idx)*50, color = 'orange', ls = '--')
ax.plot(myDates[start_idx:], np.ones(-start_idx)*25, color = 'red', ls = '--')

# plot gridlines in white
ax.grid(color = 'white', lw = 0.5)

# set figure limits
myFmt = mdates.DateFormatter('%b-%Y')
ax.set_ylim([0, 100])
ax.set_xlim([myDates[start_idx], myDates[-1]])
ax.set_ylabel('Tank Volume %')
ax.set_yticks([0, 25, 50, 75, 100])
ax.xaxis.set_major_locator(mdates.MonthLocator())
ax.xaxis.set_major_formatter(myFmt)
Loads = [0 if np.isnan(Load) else 1 for Load in Loads]
ax.set_title('Tank Fill as of ' + dt.datetime.now().strftime('%d-%b-%Y') + ' & ' + str(nDays) + '-day 00 UTC GFS forecast\n' +
             str(np.nansum(Loads[start_idx:-nDays])) + ' Water Deliveries in the Last 120 Days\n', loc='left')# +
             #str(np.nansum(Loads[-nDays:])) + ' Water Deliveries in the next ' + str(nDays) + ' Days', loc='left')
# save the figure
plt.savefig('/mnt/c/Users/mcjoh/Dropbox/TankRain/LatestWater.png', dpi=300, bbox_inches='tight')
plt.close('all')

