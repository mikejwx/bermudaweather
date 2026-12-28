import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import datetime as dt
import time
import urllib.request as request
import os

from urllib.error import HTTPError


"""
Want to read data from 1979 to present from UWyoming Soundings
Want the following variables from 12Z soundings that terminate above 400 mb:
T850
T700
Z1000
Z850
Z700
Z500
Showalter Index
Lifted Index
SWEAT Index
K index
Total Totals
CAPE
CIN
Bulk Richardon Number
P LCL
Mean mixed layer theta
Mean mixed layer q
1000 - 500 mb thickness
PWAT
"""

wmo_lvls = [1000, 850, 700, 500]
if 'daily_sounding.csv' in os.listdir('../'):
    rad_data = pd.read_csv('../daily_sounding.csv').to_dict(orient='list')
    current_date = dt.datetime.strptime(rad_data['date'][-1], '%Y-%m-%d') + dt.timedelta(days=1)
else:
    # Init a dictionary with indices...
    rad_data = {'Showalter': [], 'Lifted': [], 'SWEAT': [], 'K-index': [],
                'TotalTotals': [], 'CAPE': [], 'CIN': [], 'BRN': [],
                'Plcl': [], 'MLtheta': [], 'MLq': [], 'thickness': [],
                'PWAT': [], 'date': []}
    # ... and temperatures and heights
    for p in wmo_lvls:
        rad_data['T{:04d}'.format(p)] = []
        rad_data['Z{:04d}'.format(p)] = []
        rad_data['D{:04d}'.format(p)] = []
        rad_data['U{:04d}'.format(p)] = []
        
    # Start data grab routine
    current_date = dt.datetime(1979, 1, 1)

end_date = dt.datetime.utcnow()
while current_date < end_date:
    print(current_date)
    if current_date.strftime('%Y-%m-%d') not in rad_data['date']:
        ##### grab the data
        # 1. build the url
        source_url = 'http://weather.uwyo.edu/cgi-bin/sounding?region=naconf&TYPE=TEXT%3ALIST&YEAR={:04}&MONTH={:02}&FROM={:02}12&TO={:02}12&STNM=78016&REPLOT=1'.format(current_date.year, current_date.month, current_date.day, current_date.day)
        # 2. read the url's html
        try:
            html = str(request.urlopen(source_url).read()).split('\\n')
        except HTTPError as err:
            if err.code == 503:
                print('HTTP Error 503: Service Unavailable, waiting 10 minutes and trying again')
                time.sleep(600)
                html = str(request.urlopen(source_url).read()).split('\\n')
            
        if ("Can\\'t get 78016 TXKF Bermuda Nvl Stn Kindley Observations" not in html[1]) & ('<P>Description of the ' not in html[3]):
            # 3. Find lines delimiting the data and the indices
            ib = 9
            ie = [i for i, line in enumerate(html) if 'Station information and sounding indices' in line][0]
            sounding_lines = html[ib:ie]
            # 4. reject the sounding if incomplete measurements below 400 mb or if wmo levels are missing
            complete = True
            ps = []
            for line in sounding_lines:
                line_split = line.split()
                p = float(line_split[0])
                ps.append(p)
                if (len(line_split) != 11) & (p > 400):
                    complete = False
            proper = np.all([wmo_lvl in ps for wmo_lvl in wmo_lvls])
            
            # 5. if the sounding is sufficiently complete, then parse it into the dictionary
            print('-> complete:', complete)
            print('-> proper:', proper)
            if complete and proper:
                # 6. then parse the indices
                index_lines = html[ie:]
                index_dict = {}
                for line in index_lines:
                    if (': ' in line) & ('Station' not in line) & ('time' not in line):
                        line_split = line.split(': ')
                        try:
                            index_dict[line_split[0].lstrip()] = float(line_split[1])
                        except ValueError:
                            safe = False
                        
                wanted_keys = ['Showalter index', 'Lifted index', 'SWEAT index', 'K index', 'Totals totals index', 'Convective Available Potential Energy', 'Convective Inhibition', 'Bulk Richardson Number', 'Pres [hPa] of the Lifted Condensation Level', 'Mean mixed layer potential temperature', 'Mean mixed layer mixing ratio', '1000 hPa to 500 hPa thickness', 'Precipitable water [mm] for entire sounding']
                safe = np.all([wanted_key in list(index_dict.keys()) for wanted_key in wanted_keys])
                print('-> safe:', safe)
                if safe:
                    print('...adding', current_date)
                    for line in sounding_lines:
                        line_split = line.split()
                        P = float(line_split[0])
                        p = int(P)
                        if P in wmo_lvls:
                            print('--> appending {}mb data'.format(p))
                            rad_data['Z{:04d}'.format(p)].append(float(line_split[1]))
                            rad_data['T{:04d}'.format(p)].append(float(line_split[2]))
                            rad_data['D{:04d}'.format(p)].append(float(line_split[6]))
                            rad_data['U{:04d}'.format(p)].append(float(line_split[7]))
                    print('--> appending sounding indices')
                    rad_data['Showalter'].append(index_dict['Showalter index'])
                    rad_data['Lifted'].append(index_dict['Lifted index'])
                    rad_data['SWEAT'].append(index_dict['SWEAT index'])
                    rad_data['K-index'].append(index_dict['K index'])
                    rad_data['TotalTotals'].append(index_dict['Totals totals index'])
                    rad_data['CAPE'].append(index_dict['Convective Available Potential Energy'])
                    rad_data['CIN'].append(index_dict['Convective Inhibition'])
                    rad_data['BRN'].append(index_dict['Bulk Richardson Number'])
                    rad_data['Plcl'].append(index_dict['Pres [hPa] of the Lifted Condensation Level'])
                    rad_data['MLtheta'].append(index_dict['Mean mixed layer potential temperature'])
                    rad_data['MLq'].append(index_dict['Mean mixed layer mixing ratio'])
                    rad_data['thickness'].append(index_dict['1000 hPa to 500 hPa thickness'])
                    rad_data['PWAT'].append(index_dict['Precipitable water [mm] for entire sounding'])
                    rad_data['date'].append(current_date.strftime('%Y-%m-%d'))
            
        # 7. move to the next day
        current_date += dt.timedelta(days=1)
        # write the data out
        pd.DataFrame(rad_data).to_csv('../daily_sounding.csv', index=False)

