import cdsapi
import datetime as dt
import os


c = cdsapi.Client()

download_date = dt.datetime(1940, 1, 1)
current_date = dt.datetime.now()

# change to glacier to save the data
os.chdir('/mnt/d/ERA5/Wind Gusts')

while download_date < current_date:
    c.retrieve(
        'reanalysis-era5-single-levels',
        {
            'product_type': 'reanalysis',
            'format': 'netcdf',
            'variable': '10m_wind_gust_since_previous_post_processing',
            'year': download_date.strftime('%Y'),
            'time': [
                '00:00', '01:00', '02:00',
                '03:00', '04:00', '05:00',
                '06:00', '07:00', '08:00',
                '09:00', '10:00', '11:00',
                '12:00', '13:00', '14:00',
                '15:00', '16:00', '17:00',
                '18:00', '19:00', '20:00',
                '21:00', '22:00', '23:00',
            ],
            'area': [
                55, -100, 0,
                -50,
            ],
            'day': download_date.strftime('%d'),
            'month': download_date.strftime('%m'),
        },
        download_date.strftime('%Y-%m-%d') + '_10m_wind_gust.nc')
    download_date += dt.timedelta(days=1)