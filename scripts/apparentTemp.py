import numpy as np
import matplotlib.pyplot as plt
import pandas as pd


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
    EPS = 0.622
    if (type(TIN) == int) or (type(TIN) in [float, np.float16, np.float32, np.float64]):
        TIN = np.array([TIN])
    if (type(RHIN) == int) or (type(RHIN) in [float, np.float16, np.float32, np.float64]):
        RHIN = np.array([RHIN])
    if (type(PIN) == int) or (type(PIN) in [float, np.float16, np.float32, np.float64]):
        PIN = np.array([PIN])
    
    #convert to degC
    if t_units == 'K':
        TIN = TIN - 273.15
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

# michael's apparent temperature is modelled by the temperature something might have if in this environment for 10 minutes
# meteorological conditions
air_temp = 273.15 + 26.7
slp = 1026
skycover = 0 # oktas
wind_speed = 5*0.5144 # wind speed m/s
relative_hum = 73
S0 = 1000

# model computations and parametrisation
rho_air = 100*slp/(287.05*air_temp) # air density
Lv = 2.501e6
cpd = 1005.
body_temp = 273.15 + 36
SW_in = (skycover/10)*S0 # skycover divided by 10 despite oktas to account for it not being 100% dark in overcast conditions
albedo = 0.1
SW_out = albedo*SW_in
emiss_air = 0.75
emiss_person = 0.97
sigma = 5.67e-8
LW_in = emiss_air*sigma*air_temp**4
CE = 1e-3
CH = 5e-4
qs_air = getQ(air_temp - 273.15, 100, slp, t_units='C', p_units='hPa')[0]
q_air = (relative_hum/100)*qs_air # actual mixing ratio in air
body_mass = 75 # kg
c_body = 4200 # specific heat capacity of person
P_int = (2000*4200/86400) # internal energy from resting homeostasis
h = 1.75 # height of person in metres
r = 0.2 # radius of person in metres
human_surface_area = np.pi*h*r**2
Q_int = P_int/human_surface_area # W/m2
body_RH = relative_hum*1.

apparent_temp = [body_temp] # human skin temp
dt = 1 # time step (seconds)
for it in range(int(3600/dt)):
    if apparent_temp[-1] > body_temp:
        body_RH = np.min([100, body_RH*1.001])
        scale = np.max([2/3, 1 - (1/3)*(apparent_temp[-1] - body_temp)])
    elif apparent_temp[-1] <= body_temp:
        body_RH = np.min([50, body_RH*0.999])
        scale = np.min([4/3, 1 - (1/3)*(apparent_temp[-1] - body_temp)]) # burn less basal energy when its hot, more energy when its cold
    LW_out = emiss_person*sigma*apparent_temp[-1]**4
    q_body = (body_RH/100)*getQ(apparent_temp[-1] - 273.15, 100, slp, t_units='C', p_units='hPa')[0] # saturation mixing ratio at body temperature
    LHF = rho_air*CE*(q_air - q_body)*Lv*np.min([np.max([wind_speed, 1]), 35])
    SHF = rho_air*CH*(air_temp - apparent_temp[-1])*cpd*np.min([np.max([wind_speed, 1]), 35])
    dT_dt = (SW_in - SW_out + LW_in - LW_out + scale*Q_int + LHF + SHF)/(body_mass*c_body)
    apparent_temp.append(apparent_temp[-1] + dT_dt*dt)

print('Apparent Temperature:', round(air_temp + apparent_temp[-1] - body_temp - 273.15, 1))
