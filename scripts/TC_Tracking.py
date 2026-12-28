# TC tracker for bermudaweather.wordpress.com
import cartopy.crs as ccrs
import cartopy.feature as cfeature
import datetime as dt
import fiona # reading/writing
import geopandas as gpd
import matplotlib.pyplot as plt
import numpy as np
import os
import urllib.request
import zipfile

from scipy.interpolate import interp1d
from shapely.geometry import shape, Point # manipulating/analysis


def fromComponents(dx, dy):
    if dy != 0:
        return np.where((dy >= 0), (np.arctan(dx/dy)*180./np.pi-180.)%360., (np.arctan(dx/dy)*180./np.pi)%360.)
    elif dx > 0:
        return 270.
    elif dx < 0:
        return 90.
    else:
        return 0.


def toComponents(magnitude, heading):
    # expects heading in degrees
    dy, dx = -magnitude*np.cos(heading*np.pi/180), -magnitude*np.sin(heading*np.pi/180)
    return dx, dy


print('Starting TC_Tracking.py')
os.chdir('/mnt/c/Users/mcjoh/Dropbox/TCTracking')

geom = ['lin', 'pgn', 'pts', 'ww']

url_nhc_gis = 'https://www.nhc.noaa.gov/gis/'

with urllib.request.urlopen(url_nhc_gis) as url_obj:
    print('Discovering active NHC TCs')
    page = str(url_obj.read()).split('\\n')
    # Find the table cell for the atlantic cyclone tracks/data
    lines_5day = [line for line in page if ('5day_latest.zip' in line) and ('/al' in line)]
    if len(lines_5day) > 0:
        # Split into each line for the section of atlantic cyclones
        lines_5day_split = lines_5day[0].split("<br>")
        # Find just the lines with the TC names on them
        lines_names = [line for line in lines_5day_split if ':&nbsp;' in line]
    else:
        lines_names = []
    if len(lines_names) != 0:
        # Collect a list of the TC names
        TCNAMES = [name.split(':&nbsp;')[0].replace('      ', '') for name in lines_names]
        # Make a list of urls to the shapefiles
        url_shp = [name.split('"')[1] for name in lines_names]
    else:
        TCNAMES = []
        url_shp = []


# Start handling the shapefile geometries
TC_shps_dict = {}
for y in range(len(TCNAMES)):
    print('->', TCNAMES[y])
    TC_name = TCNAMES[y]
    TC_shps_dict[TC_name] = {}
    print('--> Downloading the shapefiles')
    # Download the shapefiles
    urllib.request.urlretrieve(url_nhc_gis + url_shp[y], 'latest.zip')
    print('--> Extracting the shapefiles')
    with zipfile.ZipFile('latest.zip', 'r') as zip_ref:
        zip_ref.extractall('/mnt/c/Users/mcjoh/Dropbox/TCTracking/{}'.format(TC_name))
    
    #os.remove('latest.zip')
    os.chdir('/mnt/c/Users/mcjoh/Dropbox/TCTracking/{}'.format(TC_name))
    TC_shp_files = os.listdir('.')
    # get a list of unique file names without extensions in this path
    shapes = list(set([shp_file.split('.')[0] for shp_file in TC_shp_files]))
    for x in range(len(shapes)):
        # Read in the shapefile and store it to the dictionary
        shp_in = fiona.open(shapes[x] + '.shp', 'r')
        advisory_date = shp_in[0]['properties']['ADVDATE']
        if 'pts' in shapes[x]:
            TC_shps_dict[TC_name]['forecast_dt'] = [shp_in[idx]['properties']['DATELBL'].replace(':00', '') for idx in range(len(shp_in))]
            TC_shps_dict[TC_name]['forecast_vmax'] = [shp_in[idx]['properties']['MAXWIND'] for idx in range(len(shp_in))]
            TC_shps_dict[TC_name]['tau'] = [shp_in[idx]['properties']['TAU'] for idx in range(len(shp_in))]
        shp_date_str = advisory_date.split(' ')
        shp_date = shp_date_str[0] + ' ' + shp_date_str[1] + ' ' + shp_date_str[4] + ' ' + shp_date_str[5] + ' ' + shp_date_str[6]
        print(shp_date)
        if (dt.datetime.now() - dt.datetime.strptime(shp_date, '%H%M %p %b %d %Y')).total_seconds()/3600. < 24:
            if 'pgn' in shapes[x]:
                print('---> Reading cone polygon')
                TC_shps_dict[TC_name]['cone'] = shp_in[0]['geometry']['coordinates'][0]
            elif 'lin' in shapes[x] and 'ww' not in shapes[x]:
                print('---> Reading track line')
                TC_shps_dict[TC_name]['track'] = shape(shp_in[0]['geometry'])
            elif 'pts' in shapes[x]:
                print('---> Reading track points')
                TC_shps_dict[TC_name]['points'] = [shape(shp_in[pt]['geometry']) for pt in range(len(shp_in))]
            elif 'ww' in shapes[x]:
                print('---> Reading warnings shp')
                TC_shps_dict[TC_name]['ww_lin'] = [shape(shp_in[ww]['geometry']) for ww in range(len(shp_in)) if len(shp_in[ww]['geometry']['coordinates']) > 1]
                TC_shps_dict[TC_name]['ww_type'] = [shp_in[ww]['properties']['TCWW'] for ww in range(len(shp_in))]
    os.chdir('/mnt/c/Users/mcjoh/Dropbox/TCTracking')


# Read the TC wind probabilities
url_shp_prob = 'https://www.nhc.noaa.gov/gis/forecast/archive/wsp_120hr5km_latest.zip'
probs = {}
for prob_key in ['34', '50', '64']:
    probs[prob_key] = []

print('--> Downloading Wind Speed Probabilities')
urllib.request.urlretrieve(url_shp_prob, 'prob.zip')

print('--> Extracting Wind Speed Probabilities')
with zipfile.ZipFile('prob.zip', 'r') as zip_ref:
    zip_ref.extractall('/mnt/c/Users/mcjoh/Dropbox/TCTracking/prob')

os.chdir('/mnt/c/Users/mcjoh/Dropbox/TCTracking/prob')
shp_files = [my_file for my_file in os.listdir('.') if my_file[-4:] == '.shp']
for shp_file in shp_files:
    prob_key = shp_file.split('wsp')[-1].split('knt')[0]
    shp_in = gpd.read_file(shp_file)
    
    # we only care about PERCENTAGE >=50%
    shp_in = shp_in.iloc[6:].loc[(shp_in['geometry'] != None),:].reset_index()
    
    # want the exterior of each shape
    if shp_in.shape[0] > 0:
        shp_group = shp_in.unary_union
        probs[prob_key] = shp_group
    else:
        probs[prob_key] = []

os.chdir('/mnt/c/Users/mcjoh/Dropbox/TCTracking')

# Make the figure
print('-> Building the map')
ww_colors = {'TWA': 'yellow',
             'TWR': 'blue',
             'HWA': 'pink',
             'HWR': 'red'}
ww_labels = {'TWA': 'TS Watch',
             'TWR': 'TS Warning',
             'HWA': 'Hurricane Watch',
             'HWR': 'Hurricane Warning'}
ww_lws = {'TWA': 6,
          'TWR': 2,
          'HWA': 6,
          'HWR': 2}
# make the watches thicker than the warnings because they are often layered
ww_zorder = {'TWA': 10,
             'TWR': 11,
             'HWA': 10,
             'HWR': 11}
warning_type_lgd_flag = {'TWA': True,
                         'TWR': True,
                         'HWA': True,
                         'HWR': True}
thresh_color = {'34': 'blue',
                '64': 'red'}
thresh_alpha = {'34': 0.34,
               '64': 0.64}

# scale the map to include all of the Atlantic or focus near storms
if len(TC_shps_dict.keys()) == 0:
    lon_min = -120
    lon_max = -20
    lat_min = 5
    lat_max = 50
else:
    x_pgn = []
    y_pgn = []
    if 'cone' in TC_shps_dict[TC_name].keys():
        for TC_name in TC_shps_dict.keys():
            x_pgn = x_pgn + [point[0] for point in TC_shps_dict[TC_name]['cone']]
            y_pgn = y_pgn + [point[1] for point in TC_shps_dict[TC_name]['cone']]
    lon_min = max([-120, min(x_pgn + [-64.8])-10])
    lon_max = min([-20, max(x_pgn + [-64.8])+10])
    lat_min = max([5, min(y_pgn + [32.3])-10])
    lat_max = min([50, max(y_pgn + [32.3])+10])

sizex, sizey = 10, 10*(lat_max-lat_min)/(lon_max-lon_min)
label_mag = np.sqrt(((lon_max - lon_min)*0.025)**2 + ((lat_max - lat_min)*0.025)**2)


fig = plt.figure(figsize=(sizex, sizey))
ax = fig.add_subplot(1, 1, 1, adjustable='box', projection=ccrs.PlateCarree())
TC_names = [TC_name for TC_name in TC_shps_dict.keys() if 'Remnants' not in TC_name]
if len(TC_names) == 0:
    print('--> There are no active TCs')
    #x_pos, y_pos = m(-70, 30)
    x_pos, y_pos = -64.8, 32.3
    ax.text(x=x_pos, y=y_pos, s='No Active\nTropical Cyclones', color='k', horizontalalignment='center', verticalalignment='center',
            weight='bold', fontsize=20)
    ax.set_title('Latest Atlantic, Valid: ' + (dt.datetime.now() - dt.timedelta(hours=4)).strftime('%H%M %p AST %a %b %d %Y'), loc='left')
    xlim = [-72.8, -56.8]
else:
    for TC_name in TC_names:
        print('--> Plotting the forecast track and warnings for', TC_name)
        # plot the track points
        if 'points' in TC_shps_dict[TC_name].keys():
            track_pnts = gpd.GeoDataFrame(geometry=TC_shps_dict[TC_name]['points'])
            track_pnts.plot(ax=ax, marker='o', color='k')
            
            # break out the coordinates to annotate
            x, y = [pnt.xy[0][0] for pnt in TC_shps_dict[TC_name]['points']], [pnt.xy[1][0] for pnt in TC_shps_dict[TC_name]['points']]
            # give the track a name
            TC_name_split = TC_name.split()
            if len(TC_name_split) < 3:
                name_str = TC_name_split[0] + ' ' + TC_name_split[1]
            else:
                name_str = TC_name_split[0] + ' ' + TC_name_split[1] + '\n' + TC_name_split[2]
            
            label_heading = fromComponents(dx=x[1] - x[0], dy=y[1] - y[0]) - 180
            dlon, dlat = toComponents(label_mag, label_heading)
            x_name, y_name = x[0] + dlon, y[0] + dlat
            ax.text(x=x_name, y=y_name, s=name_str,
                    ha=['left' if dlon > 0 else 'right'][0], va=['top' if dlat < 0 else 'bottom'][0],
                    bbox=dict(boxstyle='round', facecolor='w', alpha=0.5))
            
            # Plot the date and intensity
            # -> Get the heading at each track point
            heading = [fromComponents(x[idx+1] - x[idx], y[idx+1] - y[idx]) for idx in range(len(x)-1)]
            times = [0.5*(TC_shps_dict[TC_name]['tau'][idx+1] + TC_shps_dict[TC_name]['tau'][idx]) for idx in range(len(TC_shps_dict[TC_name]['tau'])-1)]
            if len(times) > 1:
                heading_fun = interp1d(times, heading, fill_value='extrapolate')(TC_shps_dict[TC_name]['tau'])
                magnitude = np.sqrt(((lon_max - lon_min)*0.06)**2 + ((lat_max - lat_min)*0.06)**2)
                for idx in range(len(TC_shps_dict[TC_name]['points'])):
                    if idx%2 == 0:
                        print(' track info on the right')
                        # If the index is even, put the label 90 degrees to the right of the track
                        DX, DY = toComponents(magnitude, heading_fun[idx]+90)
                        dx, dy = x[idx] + DX, y[idx] + DY
                        ax.annotate(TC_shps_dict[TC_name]['forecast_dt'][idx] + '\n' + str(int(TC_shps_dict[TC_name]['forecast_vmax'][idx])) + ' kts', 
                                    xy=(x[idx], y[idx]), xytext=(dx, dy), arrowprops=dict(arrowstyle='->', connectionstyle="arc3"), 
                                    ha='center', va='center', fontweight='bold', fontsize='x-small')
                    else:
                        print(' track info on the left')
                        DX, DY = toComponents(magnitude, heading_fun[idx]-90)
                        dx, dy = x[idx] + DX, y[idx] + DY
                        ax.annotate(TC_shps_dict[TC_name]['forecast_dt'][idx] + '\n' + str(int(TC_shps_dict[TC_name]['forecast_vmax'][idx])) + ' kts', 
                                    xy=(x[idx], y[idx]), xytext=(dx, dy), arrowprops=dict(arrowstyle='->', connectionstyle="arc3"), ha='center', va='center', fontweight='bold', fontsize='x-small', zorder=100)
                        
        if 'track' in TC_shps_dict[TC_name].keys():
            track = gpd.GeoDataFrame(geometry=[TC_shps_dict[TC_name]['track']], crs='EPSG:4326')
            # plot the track line
            track.plot(ax=ax, ls='--', color='k', lw=0.5, zorder=30)
            # plot the watches and warnings
            if 'ww_lin' in TC_shps_dict[TC_name].keys():
                for ww_idx in range(len(TC_shps_dict[TC_name]['ww_lin'])):
                    ww_ls = gpd.GeoDataFrame(geometry=[TC_shps_dict[TC_name]['ww_lin'][ww_idx]])
                    if warning_type_lgd_flag[TC_shps_dict[TC_name]['ww_type'][ww_idx]]:
                        warning_type_lgd_flag[TC_shps_dict[TC_name]['ww_type'][ww_idx]] = False
                        ww_ls.plot(ax=ax, 
                                   lw=ww_lws[TC_shps_dict[TC_name]['ww_type'][ww_idx]], 
                                   color=ww_colors[TC_shps_dict[TC_name]['ww_type'][ww_idx]],
                                   label=ww_labels[TC_shps_dict[TC_name]['ww_type'][ww_idx]], 
                                   zorder=ww_zorder[TC_shps_dict[TC_name]['ww_type'][ww_idx]])
                    else:
                        ww_ls.plot(ax=ax, 
                                   lw=ww_lws[TC_shps_dict[TC_name]['ww_type'][ww_idx]], 
                                   color=ww_colors[TC_shps_dict[TC_name]['ww_type'][ww_idx]], 
                                   zorder=ww_zorder[TC_shps_dict[TC_name]['ww_type'][ww_idx]])
    # Add patches for the wind speed probabilities
    for thresh in ['34', '64']:
        if probs[thresh] != []:
            thresh_pgn = gpd.GeoDataFrame(geometry=[probs[thresh]])
            thresh_pgn.plot(ax=ax,
                            facecolor=thresh_color[thresh], 
                            edgecolor='none', 
                            zorder=1, 
                            alpha=thresh_alpha[thresh], 
                            lw=0,
                            label='>50% chance {}kts'.format(thresh))
    
    # grab the figure extent
    extent = gpd.GeoDataFrame(geometry=[probs['34']])
    xlim = extent.total_bounds[[0,2]] + np.array([-10, 10])
    # Set a figure title
    ax.set_title('Latest Atlantic, valid: ' + advisory_date, loc='left')

# Draw the map underneath
ax.add_feature(cfeature.LAND, color='lightgrey')
ax.add_feature(cfeature.OCEAN, color='lightblue')
ax.add_feature(cfeature.COASTLINE, color='grey')
ax.add_feature(cfeature.BORDERS, color='grey')
ax.add_feature(cfeature.LAKES, color='lightblue', alpha=0.5)
gl = ax.gridlines(draw_labels=True)
gl.top_labels = False
gl.right_labels = False

# set extent
ax.set_xlim([max([xlim[0], -100]), min([xlim[1], 0])])

# draw threat/potential threat radii
bda_point = gpd.GeoDataFrame(geometry=[Point(-64.8, 32.3)], crs='EPSG:4326')
bda_point = bda_point.to_crs('EPSG:3770')
watch_radius = bda_point.buffer(distance=400*1.15*1609).to_crs('EPSG:4326')
warn_radius = bda_point.buffer(distance=100*1.15*1609).to_crs('EPSG:4326')
watch_x, watch_y = watch_radius.geometry.iloc[0].exterior.xy
warn_x, warn_y = warn_radius.geometry.iloc[0].exterior.xy
ax.plot(watch_x, watch_y, color='b', linestyle='--', label='Potential Threat Radius', linewidth=0.75)
ax.plot(warn_x, warn_y, color='r', linestyle='--', label='Threat Radius', linewidth=1)

lgd = plt.legend(loc='upper center', bbox_to_anchor=(0.5, -0.06), framealpha=0.95, ncol=3, prop={'size':7.5})
plt.subplots_adjust(bottom=0.15)
plt.savefig('latest.png', bbox_extra_artists=[lgd], bbox_inches='tight', pad_inches=0.5)
plt.close('all')
print('Done')

# do some clean up of this directory
check_files = os.listdir()
for cfile in check_files:
    if os.path.isdir(cfile):
        os.chdir(cfile)
        [os.remove(ifile) for ifile in os.listdir()]
        os.chdir('..')
        os.rmdir(cfile)
    elif cfile.endswith('.zip'):
        os.remove(cfile)


        