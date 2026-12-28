import pandas as pd
import numpy as np

from constants import *

def getQ(TIN, RHIN, PIN, t_units='C', p_units='hPa'):
    """
    Uses equations from Bolton (1980) to calculate the specific humidity from the temperature (TIN),
    the relative humidity (RHIN), and the pressure (PIN).
    
    TIN: input temperatures (deg C)
    RHIN: input relative humidities (%)
    PIN: input pressures (hPa)
    
    This method is not appropriate for temperatures lower than -80 C.
    Specific humidity is set to zero where temperature is lower than -80 C.
    """
    if (type(TIN) == int) or (type(TIN) in [float, np.float16, np.float32, np.float64]):
        TIN = np.array([TIN])
    if (type(RHIN) == int) or (type(RHIN) in [float, np.float16, np.float32, np.float64]):
        RHIN = np.array([RHIN])
    if (type(PIN) == int) or (type(PIN) in [float, np.float16, np.float32, np.float64]):
        PIN = np.array([PIN])
    
    #convert to degC
    if t_units == 'K':
        TIN = TIN - T_0
    #convert to Pa
    if p_units == 'Pa':
        p = PIN
    elif p_units == 'hPa':
        p = PIN*100.
    
    # Step one - calculate saturation vapour pressure (es)
    # Define some coefficients
    c0=0.6105851e+03
    c1=0.4440316e+02
    c2=0.1430341e+01
    c3=0.2641412e-01
    c4=0.2995057e-03
    c5=0.2031998e-05
    c6=0.6936113e-08
    c7=0.2564861e-11
    c8=-.3704404e-13
    # Calculate the saturation vapor pressure
    es = c0 + TIN*(c1 + TIN*(c2 + TIN*(c3 + TIN*(c4 + TIN*(c5 + TIN*(c6 + TIN*(c7 + TIN*c8)))))))
    
    # Step two - calculate the actual vapor pressure
    ev = RHIN*es/100. #in hPa
    
    # Step three - calculate the specific humidity
    q = ev*EPS/(p-ev*(1-EPS)) # kg kg-1
    
    q = np.where((TIN < -80.), 0., q)
    
    return q



# read the sounding data
daily = pd.read_csv('../daily_sounding.csv').to_dict(orient='list')

rejected_idx = []
wanted_p = [1000, 850, 700, 500]
rho_1000 = 1 # assume air density at 1000 hPa is 1 kg/m^3
rho_400 = 0.4 # assume air density at 1000 hPa is 0.4 kg/m^3
rho = 0.5*(rho_1000 + rho_400)
z_400 = 7.5 # km
for idx in range(len(daily['date'])):
    rejected = False
    t_1000 = daily['T1000'][idx]
    q_1000 = getQ(t_1000, 100., 1000., t_units='C', p_units='hPa')[0]*1000
    PWAT_max = q_1000*z_400*rho*0.5
    # wind check
    if np.any([daily['U{:04d}'.format(p)][idx] > (250-50)*(1017-p)/(1017-250) + 50 for p in wanted_p]):
        rejected = True
    
    # moisture check
    if (daily['PWAT'][idx] <= 0) | (daily['MLq'][idx] < 0.3*q_1000) | (daily['MLq'][idx] > q_1000) | (daily['PWAT'][idx] > PWAT_max) :
        rejected = True
    
    # max temperature check
    if np.any([daily['T{:04d}'.format(p)][idx] > (35 - 0.0065*100*(1017 - p)/9.81) for p in wanted_p]):
        rejected = True
    
    # min temperature check
    if np.any([daily['T{:04d}'.format(p)][idx] < (4 - 0.0065*100*(1017 - p)/9.81) for p in wanted_p]):
        rejected = True
    
    # ML theta check
    if (daily['MLtheta'][idx] > (t_1000 + 273.15 + 1)) | (daily['MLtheta'][idx] < (t_1000 + 273.15 - 1)):
        rejected = True
    
    # thickness check
    if (daily['thickness'][idx] > 5900) | (daily['thickness'][idx] < 5300):
        rejected = True
    
    if rejected:
        rejected_idx.append(idx)

# rebuild the climo without the rejected datapoints
daily_qc = {}
for key in daily.keys():
    daily_qc[key] = [daily[key][idx] for idx in range(len(daily[key])) if idx not in rejected_idx]

pd.DataFrame(daily_qc).to_csv('../daily_sounding_qc.csv', index=False)

import matplotlib.pyplot as plt
import datetime as dt

daily_qc['dt'] = [dt.datetime.strptime(date, '%Y-%m-%d') for date in daily_qc['date']]
daily_qc['month'] = [date[:-3] for date in daily_qc['date']]
daily_qc = pd.DataFrame(daily_qc)

daily['dt'] = [dt.datetime.strptime(date, '%Y-%m-%d') for date in daily['date']]
daily['month'] = [date[:-3] for date in daily['date']]
daily = pd.DataFrame(daily)

months = list(set(daily['month']))
months.sort()
months = months[:-1]
daily_score = []
daily_qc_score = []
for date in months:
    m = int(date.split('-')[1])
    mlen = [31 if m in [1, 3, 5, 7, 8, 10, 12] else 30][0]
    if m == 2:
        mlen = 28
    if (m == 2) & (int(date.split('-')[0])%4 == 0):
        mlen += 1
    daily_score.append(100*daily[daily['month'] == date]['dt'].size/mlen)
    daily_qc_score.append(100*daily_qc[daily_qc['month'] == date]['dt'].size/mlen)

months1 = [dt.datetime.strptime(month, '%Y-%m') for month in months]
plt.fill_between(months1, np.zeros_like(daily_score), daily_score, fc='black', ec='None', alpha=0.5, label='Raw Radiosondes')
plt.fill_between(months1, np.zeros_like(daily_qc_score), daily_qc_score, fc='black', ec='None', label='Quality Controlled')
plt.xlabel('Year')
plt.legend(loc='lower right')
plt.ylabel('Completeness (%)')
plt.title('Completeness Score ({} - {})'.format(months1[0].strftime('%b %Y'), months1[-1].strftime('%b %Y')))
plt.ylim([min(daily_qc_score), 100])
plt.xlim([months1[0], months1[-1]])
plt.savefig('../sounding_qc_score.png')
plt.close('all')

