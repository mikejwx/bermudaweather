import urllib.request as urllib
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import datetime as dt
import pandas as pd


end_date = dt.datetime.now()
start_date = end_date - dt.timedelta(days=7)

my_url = 'https://tidesandcurrents.noaa.gov/api/datagetter?product=water_temperature&application=NOS.COOPS.TAC.PHYSOCEAN&begin_date=' + start_date.strftime('%Y%m%d') + '&end_date=' + end_date.strftime('%Y%m%d') + '&station=2695535&time_zone=lst_ldt&units=metric&interval=6&format=csv'

f = urllib.urlopen(my_url)
myfile = str(f.read())
f.close()

rows = myfile.split('\\n')[1:-1]
with open('current_BIOS_sst.csv', 'w') as out_csv:
    out_csv.write('DateTime,SST,X,N,R\n')
    for row in rows:
        out_csv.write(row + '\n')

bios_data = pd.read_csv('current_BIOS_sst.csv', usecols=['DateTime', 'SST'], dtype={'DateTime': str, 'SST': float})
print(bios_data.head())

bios_data['DateTime'] = [dt.datetime.strptime(date_in, '%Y-%m-%d %H:%M') for date_in in bios_data['DateTime']]

plt.plot(bios_data['DateTime'], bios_data['SST'])
plt.xlim([dt.datetime(2020, 5, 30), dt.datetime(2020, 6, 6)])
plt.show()

