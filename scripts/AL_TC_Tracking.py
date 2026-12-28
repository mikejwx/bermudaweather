"""
Script to do the following
1. access the ATCF data for active storms
2. plot the model tracks for them
3. apply a simple parametric wind field along each track
4. assess the probability of >34, >50, and >64 knot sustained winds in map
5. illustrate the next five day's worth of tc wind forecast (>34knots) in Bermuda
"""
import datetime as dt
import gzip
import matplotlib.pyplot as plt
import numpy as np
import os
import pandas as pd
import re
import requests
import shutil


### Part 1: access the ATCF data for active storms
atcf_url = 'https://ftp.nhc.noaa.gov/atcf/aid_public/'

# read the webpage
response = requests.get(atcf_url)
if response.status_code == 200:
    # read the whole page as a str
    atcf_content = response.text

    # split into rows via '\n'
    atcf_content = atcf_content.split('\n')[8:-4]

    # build a pandas dataframe
    atcf_content_df = pd.DataFrame()

    # parse the data
    atcf_content_df['Name'] = [re.findall(r'"(.*?)"', text.split()[1])[0] 
                               for text in atcf_content]
    atcf_content_df['Last Modified'] = [dt.datetime.strptime(text.split()[2] + ' ' + text.split()[3],
                                                             '%Y-%m-%d %H:%M')
                                                             for text in atcf_content]
    
    # filter to the atlantic storms that have been updated in the last 6 hours
    recent_atcf = atcf_content_df[atcf_content_df['Name'].str.startswith('aal') & 
                                  ~atcf_content_df['Name'].str.startswith('aal9')]
    recent_atcf = recent_atcf[(dt.datetime.utcnow() - recent_atcf['Last Modified']) <= dt.timedelta(hours=12)].reset_index(drop=True)

else:
    print('Could not reach the ATCF data source')

# download the file(s)
for fname in recent_atcf['Name']:
    with requests.get(atcf_url + fname, stream=True) as response:
        response.raise_for_status()  # Check for HTTP errors
        with open('ATCF_lz/' + fname, "wb") as file:
            for chunk in response.iter_content(chunk_size=8192):  # Download in chunks
                if chunk:  # Filter out keep-alive chunks
                    file.write(chunk)
    # decompress the file
    fname_bronze = fname.replace('.gz', '')
    with gzip.open('ATCF_lz/' + fname, 'rb') as gz_file:
        with open('ATCF_lz/' + fname_bronze, 'wb') as out_file:
            shutil.copyfileobj(gz_file, out_file)

### Part 2: plot the tracks for each storm
# change to the landing zone
os.chdir('ATCF_lz')

# read the files
dnames = [dname for dname in os.listdir() if dname.endswith('.dat')]
columns = 'BASIN, CY, YYYYMMDDHH, TECHNUM/MIN, TECH, TAU, LatN/S, LonE/W, VMAX, MSLP, TY, RAD, WINDCODE, RAD1, RAD2, RAD3, RAD4, POUTER, ROUTER, RMW'.split(', ')
data = [pd.DataFrame([line.split(', ')[:len(columns)] 
                      for line in open(dname, 'r').readlines()], 
                      columns=columns) 
        for dname in dnames]

# for each storm, i.e., each df entry in the list above, create a plot of all the most recent tracks
for storm_data in data:
    # format the date
    storm_data['YYYYMMDDHH'] = [dt.datetime.strptime(date, '%Y%m%d%H') for date in storm_data['YYYYMMDDHH']]

    # select the most recent data
    storm_data = storm_data[storm_data['YYYYMMDDHH'] == storm_data['YYYYMMDDHH'].max()].reset_index(drop=True)

    # select only the forecasts
    storm_data = storm_data[(storm_data['TAU'].astype(int) >= 0) & 
                            (storm_data['TAU'].astype(int) <= 120)].reset_index(drop=True)

    # parse the coordinates
    storm_data['LatN/S'] = [float(lat[:-1])/10 for lat in storm_data['LatN/S']]
    storm_data['LonE/W'] = [-float(lon[:-1])/10 for lon in storm_data['LonE/W']]

    # remove points where lat/lon are 0
    storm_data = storm_data[(storm_data['LatN/S'] > 0) & (storm_data['LonE/W'] < 0)].reset_index(drop=True)
    
    # create the figure
    fig = plt.figure()
    ax = fig.add_subplot(111)
    for tech in storm_data['TECH'].unique():
        ax.plot(storm_data.loc[storm_data['TECH'] == tech, 'LonE/W'], 
                storm_data.loc[storm_data['TECH'] == tech, 'LatN/S'], label=tech)
    
    ax.grid()
    ax.legend(loc='best')
    plt.show()

### Create a parametric windfield for each storm forecast track
import pickle

# Save the model to a file
with open('rmw_model.pkl', 'wb') as file:
    pickle.dump(regr, file)

# Load the model from the file
with open('rmw_model.pkl', 'rb') as file:
    loaded_model = pickle.load(file)

# Use the loaded model
predictions = loaded_model.predict(X_test)  # Replace X_test with your test data

# parse the hurdat file
hurdat_data = {key: []
               for key in ['StormID', 'StormName', 'YYYYMMDD', 'HHMM', 
                           'RecordIdentifier', 'Status', 'Latitude', 'Longitude', 
                           'MaximumSustainedWind', 'MinimumPressure', 
                           'R34NE', 'R34SE', 'R34SW', 'R34NW', 
                           'R50NE', 'R50SE', 'R50SW', 'R50NW', 
                           'R64NE', 'R64SE', 'R64SW', 'R64NW', 'RMW']}
# can use the RAD = ' 34' data and the radii from that to get the outer field
# need some other method to estimate the RMW which is not available from the models
