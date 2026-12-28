# Set of function to get GFS data from NOMADS for a point
import numpy as np
import urllib.request
from netCDF4 import num2date

def getData(myVar, myTimes, myLevs=[0,0], myLat=32.3, myLon=-64.8, runtime='00'):
    """
    myVar = the variable to get e.g.
    'tmp2m' 2m temperature
    'apcpsfc' surface total precip
    'dswrfsfc' downward shortwave radiation flux at the surface
    'tcdcclm' entire atmosphere total cloud cover
    myTimes = a list containing the minimum and maximum forecast lead times to get e.g. [0,120] for all of them
    myLevs = a list containing the minimum and maximum model level indexes to get e.g. [0,33] for all of them
    myLats = the latitude of interest, will be converted to a model index of nearest neighbor
    myLons = the longitude of interest, will be converted to a model index of nearest neighbor
    Once data are retrieved from NOMADS they will returned in a dictionary "myData = {}"
    """
    myData = {}

    nomads_url = 'https://nomads.ncep.noaa.gov/dods/gfs_0p25/'
    # open the webpage to see which urls are available
    with urllib.request.urlopen(nomads_url) as nomads_avail_dates:
        # Read as a str and split by new lines
        lines = str(nomads_avail_dates.read()).split('\\n')
        # Retain only the gfs paths
        urls_out = [line.split('"')[1] for line in lines if 'gfs' in line and '<b>' in line]

    # assume we want the latest url, see which model runs are available
    with urllib.request.urlopen(urls_out[-1]) as nomads_avail_models:
        # Read as a str and split by new lines
        lines = str(nomads_avail_models.read()).split('\\n')
        # Retain only the lines with model run urls
        model_runs = [line.split('"')[1] for line in lines if '.info' in line]

    # Choose the model run
    model_run = [run for run in model_runs if (('_' + runtime + 'z.info') in run)][0]
    # Check whether our variable is 3-d or 4-d
    with urllib.request.urlopen(model_run) as model_run_info:
        # Read as a str and split by new lines
        lines = str(model_run_info.read()).split('\\n')
        # gather the metadata for this variable
        var_idx = lines.index([line for line in lines if '<b>' + myVar + '</b>:' in line][0])
        myData['missing_value'] = float(lines[var_idx + 4].replace('missing_value: ', ''))
        myData['nDimensions'] = len(lines[var_idx + 11].split('Array of 32 bit Reals ')[1].split('['))-1
        myData['long_name'] = lines[var_idx + 6].split('"** ')[1].split(' [')[0]
        myData['units'] = lines[var_idx + 6].split('"')[1].split('[')[1].split(']')[0]

    # Convert the latitudes and longitudes to model grid indices
    # Create model grid
    model_lats = np.arange(-90, 90.1, 0.25)
    model_lons = np.arange(0, 360.0, 0.25)
    # Get the index nearest given latitude
    test_lat = np.abs(model_lats - myLat)
    myLat_idx = np.where(test_lat == np.min(test_lat))[0][0]
    # Get the index nearest given longitude
    if myLon < 0:
        myLon += 360
    test_lon = np.abs(model_lons - myLon)
    myLon_idx = np.where(test_lon == np.min(test_lon))[0][0]
    
    # Concatenate the final url
    final_url = model_run.replace('info', 'ascii?') + myVar
    final_url = final_url + '[' + str(myTimes[0]) + ':' + str(myTimes[1]) + ']'
    if myData['nDimensions'] == 4:
        final_url = final_url + '[' + str(myLevs[0]) + ':' + str(myLevs[1]) + ']'
    
    final_url = final_url + '[' + str(myLat_idx) + ']'
    final_url = final_url + '[' + str(myLon_idx) + ']'

    # print('Accessing URL:', final_url)
    # Read the data from final_url
    with urllib.request.urlopen(final_url) as my_data_url:
        # Read as a str and then parse down to arrays
        lines = str(my_data_url.read()).split('\\n')
        varDims = [int(dim.replace(']', '')) for dim in lines[0].split(',')[1].replace(' ','').split('[') if dim != '']
        myData[myVar] = np.zeros(varDims)
        data_lines = [data_line for data_line in lines[1:2*varDims[0]*varDims[1]] if data_line != '']
        for line in data_lines:
            line_split = line.split(', ')
            if myData['nDimensions'] == 3:
                idx = int(line_split[0].split(', ')[0].split('][')[0].replace('[', ''))
                myData[myVar][idx,:,:] = float(line_split[1])
            else:
                t_idx = int(line_split[0].split(', ')[0].split('][')[0].replace('[', ''))
                z_idx = int(line_split[0].split(', ')[0].split('][')[1])
                myData[myVar][t_idx,z_idx,:,:] = float(line_split[1])

        # Get the valid times
        time_idx = lines.index([line for line in lines if 'time' in line][0]) + 1
        times_list = [float(time) for time in lines[time_idx].split(',')]
        myData['time'] = num2date(times_list, 'days since 1-1-1 00:00:0.0')
        # Get the model lat and lon
        lat_idx = lines.index([line for line in lines if 'lat' in line][0]) + 1
        myData['lat'] = float(lines[lat_idx])
        lon_idx = lines.index([line for line in lines if 'lon' in line][0]) + 1
        myData['lon'] = float(lines[lon_idx])
        if myData['lon'] > 180:
            myData['lon'] -= 360
    
    return myData



