import datetime as dt
import numpy as np
import pandas as pd
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / 'data'


##### read in the latest climate data #####
# read the climate data
climo_data = pd.read_csv(DATA_DIR / 'daily_new.csv')

##### parse into the key data and write out #####

# set up an excel writer
with pd.ExcelWriter(DATA_DIR / 'Bermuda Climate Data.xlsx', engine='openpyxl') as writer:
    # create a readme
    readme = pd.DataFrame({'Change Log': ['2024-10-16'],
                           'Version': ['v1.0'],
                           'Description': ['This is the initial release of the climate data used for the BermudaWeather Wordpress site.'],
                           'Notes': ['Temperatures reported in celsius, Precipitation in inches, and Gust in knots'],
                           'Sources': ['Temperature and precipitation via National Oceanic and Atmospheric Administration (NOAA) National Climate Data Centre (NCDC) Daily and Hourly/Subhourly datasets for WMO:780016, and Bermuda Weather Service since 2006. Sea surface temperatures via Bermuda Weather Service.']})
    
    # write README
    readme.to_excel(writer, sheet_name='README')
    
    # select the data for each year
    for year in range(1942, dt.datetime.now().year + 1):
        annual_data = climo_data[climo_data['date'].str.contains(str(year))].reset_index(drop=True)
        
        # select the columns we want to write
        annual_data_subset = annual_data[['date', 'Tmax', 'Tmin', 'Tmean', 'Precip', 'BWS_SST', 'Gust']]

        # re-name the columns
        annual_data_subset = annual_data_subset.rename(columns={'date': 'Date (YYYY-MM-DD)',
                                                                'Tmax': 'Daily Maximum 2m Air Temperature',
                                                                'Tmin': 'Daily Minimum 2m Air Temperature',
                                                                'Tmean': 'Daily Mean 2m Air Temperature',
                                                                'Precip': 'Daily Total Liquid Equivalent Precipitation',
                                                                'BWS_SST': 'Sea Surface Temperature (Bermuda Weather Service)',
                                                                'Gust': 'Daily Maximum 10m Wind Gust'})
        
        # replace NaN with missing number, skip the first column because the date is a str and np.isnan breaks
        for col in annual_data_subset.columns[1:]:
            annual_data_subset.loc[np.isnan(annual_data_subset[col]), col] = -999.99
        
        # write this year to a sheet in the file
        annual_data_subset.to_excel(writer, sheet_name='{} Climate Data'.format(year))

