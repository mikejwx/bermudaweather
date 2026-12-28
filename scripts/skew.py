import numpy as np
import matplotlib.pyplot as plt
import indices

from constants import *
from matplotlib import gridspec
from scipy import interpolate


def getThetaE(theta, temperature, pressure, t_units = 'K', p_units = 'hPa'):
    """
    Calculates the simplified version of equivalent potential temperature from 
    Holton and Hakim (5th edition) An Introduction to Dynamic Meteorology.
    ----------------------------------------------------------------------------
    theta_e ~ theta*exp(Lv*qs/(cp*T))
    ----------------------------------------------------------------------------
    """
    # do unit conversions if neccessary
    if t_units == 'C':
        temperature = temperature + 273.15
    elif t_units == 'F':
        temperature = (temperature - 32.)*1.8 + 273.15
    
    if p_units == 'Pa':
        pressure = pressure/100.
    
    # calculate the saturated specific humidity from temperature and pressure
    qs = getQ(temperature*1., [100.], pressure*1., t_units = 'K', p_units = 'hPa')
    
    # calculate the equivalent potential temperature and return it
    theta_e = theta*np.exp(Lv*qs/(cpd*temperature))
    return theta_e


def getQ(TIN, RHIN, PIN, t_units = 'C', p_units = 'hPa'):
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


def getGM(TIN, PIN, t_units = 'K', p_units = 'hPa'):
    """
    Calculate the moist adiabatic lapse rate, GM, for a given temperature and pressure.
    Assumes that the air is saturated at the given temperature and that all moisture is
    condensed and removed immediately from the parcel.
    
    Equation from Holton and Hakim, An Introduction to Dynamic Meteorology 5th 
    edition. Pages 504-505.
    
    TIN: Input temperature (K)
    PIN: Input pressure (hPa)
    """
    # Convert to Kelvin
    if t_units == 'C':
        # Convert from C to K
        TIN += 273.15
    elif t_units == 'K':
        # Do nothing
        TIN *= 1.
    
    # Convert to hPa
    if p_units == 'Pa':
        # Convert from Pa to hPa
        PIN /= 100.
    elif p_units == 'hPa':
        # Do nothing
        PIN *= 1.
    
    # Calculate the specific humidity at saturation
    #QIN  = getQ(TIN*1., 100., PIN*1., t_units = 'K', p_units = 'hPa')[0]
    es = e_0*np.exp((Lv/Rv)*((1./T_0) - (1./TIN)))
    QIN = EPS*es/(PIN*100.)
    # Calculate the moist adiabatic lapse rate
    A = Lv*QIN/(Rd*TIN)
    B = EPS*QIN*Lv**2./(cpd*Rd*TIN**2.)
    G_m = - (g/cpd)*(1. + A)/(1. + B)
    
    return G_m


def getDew(QIN, PIN1, q_units = 'kg/kg', p_units = 'hPa'):
    """
    Convert the specific humidity into a dew point temperature given a pressure.
    Convert the specific humidity to mixing ratio, then mixing ratio to vapour pressure,
    Finally, inverts the Clausius-Clapeyron Equation to get the dew point temperature.
    
    QIN: Specific humidity (kg kg^-1)
    PIN1: Pressure (hPa)
    """
    
    # Convert pressure from hPa to Pa
    if p_units == 'hPa':
        PIN = PIN1*100.
    elif p_units == 'Pa':
        PIN = PIN1*1.
    
    if q_units == 'g/kg':
        QIN = QIN/1000.
    
    # Convert the specific humidity to a mixing ratio
    W = QIN/(1. - QIN)
    
    # Convert the mixing ratio to a vapour pressure
    e = W*PIN/(EPS + W)
    
    # Calculate the dew point temperature from the vapour pressure
    Td = ((1./273.15) - (Rv/Lv)*np.log(e/e_0))**(-1.)
    
    return Td


def PTtoTemp(theta, PIN, t_units = 'K', p_units = 'hPa'):
    """
    Converts potential temperature to temperature.
    theta: potential temperature (K)
    PIN: pressure (hPa)
    
    Other recognised units include, C - Celsius and Pa - Pascals.
    """
    
    # Perform any required unit conversions
    if t_units == 'C':
        theta = theta + 273.15
    
    if p_units == 'Pa':
        PIN = PIN/100.
    
    Temperature = theta/((1000./PIN)**(Rd/cpd))
    
    return Temperature


def temp2theta(TIN, PIN, P0 = 1000.):
    """
    Converts temperature to potential temperature
    TIN: input temperature (K)
    PIN: input pressures (hPa)
    """
    
    # check that a temperature is passed in Kelvin.
    if type(TIN) == np.ndarray:
        if TIN[0] - 273.15 < 0:
            TIN += 273.15
    elif TIN - 273.15 < -100:
        TIN += 273.15
    
    theta = TIN*(P0/PIN)**(Rd/cpd)
    
    return theta


################################################################################
# Methods to plot a skew T when passed temperature and specific humidity       #
# values varying with height and pressure                                      #
################################################################################

# Plotting parameters
adiabat_p = np.arange(1050., 99., -5.) # pressure levels to calculate adiabats
q_p = np.arange(1050., 500., -5.)      # pressure levels on which to plot lines of constant specific humidity (q)
target_q = np.array([0.1, 0.5, 1, 2, 4, 7, 10, 15, 20, 30])*1e-3 # constant specific humidities to plot lines
T0 = np.arange(-40, 300., 20.)         # p0 level temperatures to calculate dry adiabats
T1 = np.arange(-40., 90.1, 5)          # temperatures to calculate moist adiabats

def dry_adiabats():
    """
	Uses T0 to draw dry adiabats. Uses pressure levels every 5hPa and 
    poisson equation for potential temperature
	"""
    adiabats = np.zeros((len(adiabat_p), len(T0)))
    for T in range(len(T0)):
        adiabats[:,T] = (T0[T]+273.15)/(p0/adiabat_p)**(Rd/cpd) - 273.15
    	
    return adiabats

def get_saturation_mixing_ratio(temp):
    """
	Calculate the saturation mixing ratio for a given temperature (temp).
    temp: input temperature (deg C)
    """
    es = e_0*np.exp(17.67*temp/(temp+243.5))/100.
    ws = EPS*es/(adiabat_p - es)

    return ws

def moist_adiabats():
    """
    Draws the moist adiabats for the skew T.
    Uses T1, temperatures in deg C, at 1000 hPa to draw these adiabats.
    Also uses pressure every 5 hPa. 
    """
    moist_adiabats = np.zeros((len(adiabat_p), len(T1)))
    i_1000 = np.where(adiabat_p == p0)[0][0]
    moist_adiabats[i_1000,:] = T1
    for T in range(i_1000+1,len(adiabat_p)):
        # loop over the pressure levels
        for t in range(len(T1)):
            rho = (0.5*(adiabat_p[T-1]+adiabat_p[T])*100.)/(Rd*(moist_adiabats[T-1,t] + T_0)*(1 + 0.608*getQ(moist_adiabats[T-1,t], 100., 0.5*(adiabat_p[T-1]+adiabat_p[T]))[0]))
            dz = (500./(rho*g)) # dp/rho*g, rho = p/RT
            moist_adiabats[T,t] = moist_adiabats[T-1, t] + \
                getGM(moist_adiabats[T-1,t] + T_0, 0.5*(adiabat_p[T-1] + adiabat_p[T]))*dz
    for T in range(i_1000, 0, -1):
        # loop over the pressure levels
        for t in range(len(T1)):
            rho = (0.5*(adiabat_p[T-1]+adiabat_p[T])*100.)/(Rd*(moist_adiabats[T,t] + T_0)*(1 + 0.608*getQ(moist_adiabats[T,t], 100., 0.5*(adiabat_p[T-1]+adiabat_p[T]))[0]))
            dz = (500./(rho*g)) # dp/rho*g, rho = p/RT
            moist_adiabats[T-1,t] = moist_adiabats[T, t] - \
                getGM(moist_adiabats[T,t] + T_0, 0.5*(adiabat_p[T-1] + adiabat_p[T]))*dz

    return moist_adiabats

def const_qs():
    """
    Creates curves for lines of constant specific humidity
    """
    const_qs = np.zeros((len(q_p), len(target_q)))
    for iq in range(len(target_q)):
        const_qs[:,iq] = getDew(target_q[iq]/(1. + target_q[iq]), q_p) - T_0
    
    return const_qs

wmo_p = [1000, 925, 850, 700, 500, 400, 300, 250, 200, 150, 100]

def skew(temperature, pressure, p_max=1025.):
    """
    Creates a skew for an input temperature.
    The temperature could represent, actual air temperature, dry adiabats, moist adiabats,
    lines of constant specific humidity, actual specific humidity...
    The amount of skew is designed to roughly match the amount of skew on UWyoming's skewT plots
    """
    
    c = 0.01219513#np.tan(30*np.pi/180.)
    skewedT = np.zeros_like(temperature) + temperature
    for p_i in range(len(pressure)):
        dp = np.log10(pressure[p_i]/p_max)
        skewedT[p_i] -= dp/c
    
    return skewedT

def paper():
    """
    Plots the paper used to plot skew T diagrams on without requiring input data.
    Additional plots of skewed temperatures can be overlaid.
    It might be possible to include this is a subplot and wind barbs in a 
    separate subplot using windBarbs().
    """
    p_max = 1050.
    theta = dry_adiabats()
    thetae = moist_adiabats()
    my_q = const_qs()
    for sfc in range(len(T0)):
        theta[:,sfc] = skew(theta[:,sfc], adiabat_p, p_max)
    for sfc in range(len(T1)):
        thetae[:,sfc] = skew(thetae[:,sfc], adiabat_p, p_max)
    for sfc in range(len(target_q)):
        my_q[:,sfc] = skew(my_q[:,sfc], q_p, p_max)
    
    therms = np.arange(-120., 40.1, 5.)
    isotherms = np.zeros((len(adiabat_p), len(therms)))
    for level in range(len(adiabat_p)):
        isotherms[level,:] = therms
    for sfc in range(len(therms)):
        isotherms[:,sfc] = skew(isotherms[:,sfc], adiabat_p, p_max)
    
    fig = plt.gcf()
    fig.set_size_inches(6, 8)
    plt.semilogy(theta, adiabat_p, color = 'g', lw = 0.25)
    plt.semilogy(thetae, adiabat_p, color = 'b', lw = 0.25)
    plt.semilogy(isotherms, adiabat_p, color = 'gray', lw = 0.25, ls = '--')
    plt.semilogy(my_q, q_p, color = 'purple', lw = 0.5, ls = '--')
    q_labels = [q*1000. if q*1000 < 1 else int(q*1000) for q in target_q]
    for iq in range(len(target_q)):
        plt.text(my_q[np.where(q_p == 850.)[0][0], iq], 850., str(q_labels[iq]), color = 'purple')
    plt.gca().invert_yaxis()
    plt.ylim([p_max, 100])
    plt.gca().yaxis.grid()
    plt.yticks(wmo_p, wmo_p)
    plt.xlim([-40, 40])

def windBarbs(u_in, v_in, p_in, gs):
    """
    Plots wind barbs for given u and v wind components at wmo pressure levels.
    """
    # Only use winds on the wmo levels
    u_wmo = []
    v_wmo = []
    for i in range(len(p_in)):
        if p_in[i] in wmo_p:
            u_wmo.append(u_in[i])
            v_wmo.append(v_in[i])
    u_wmo = np.array(u_wmo)
    v_wmo = np.array(v_wmo)
    # Adds wind barbs to the SkewT
    ax2 = plt.subplot(gs[1])
    ax2.barbs(np.zeros_like(wmo_p), wmo_p, u_wmo, v_wmo, barbcolor = 'k', clip_on=False, zorder=100)
    plt.xlim([-1, 1])
    plt.ylim([1005., 100.])
    plt.yticks([])
    plt.xticks([])
    plt.axis('off')

def plotSkewT(temp, t_dew, p, u = np.array([-999]), v = np.array([-999]), 
              CAPE = False, date = -999, my_title = '', temp_col = ['r'], 
              dew_col = ['b'], p_max=1025.):
    """
    Plots a skewT-logP diagram on the paper I've defined above.
    Requires an input temperature, dewpoint, pressure, and optional u- and v- 
    wind components. If CAPE is set to .True. then a call is made to calculate
    the surface-based parcel ascent. This provides CAPE, CIN computed using
    temperature.
    
    Here, CAPE is defined as the positively buoyant region between the level
    of free convection and the highest level of neutral buoyancy.
    
    CIN, however, is defined as the negatively buoyant region between the 
    lifting condensation level and the level of free convection.
    ---------------------------------------------------------------------------
    Optimal input units:
    temp    = deg C
    t_dew   = deg C
    p       = hPa
    u       = kts
    v       = kts
    """
    ### get the correct units for temp and t_dew ###
    # should be in deg C
    from scipy import interpolate 
    p_max = np.max([p_max, p.max()])
    
    gs = gridspec.GridSpec(1, 2, width_ratios = [4, 1])
    gs.update(wspace=0.0, hspace=0.0)
    #paper()
    
    ## plot the skew T paper ##
    theta = dry_adiabats()
    thetae = moist_adiabats()
    my_q = const_qs()
    # skew the adiabats and the mixing ratio lines
    for sfc in range(len(T0)):
        theta[:,sfc] = skew(theta[:,sfc], adiabat_p)
    for sfc in range(len(T1)):
        thetae[:,sfc] = skew(thetae[:,sfc], adiabat_p)
    for sfc in range(len(target_q)):
        my_q[:,sfc] = skew(my_q[:,sfc], q_p)
    # get some isotherms
    therms = np.arange(-120., 40.1, 5.)
    isotherms = np.zeros((len(adiabat_p), len(therms)))
    for level in range(len(adiabat_p)):
        isotherms[level,:] = therms
    for sfc in range(len(therms)):
        isotherms[:,sfc] = skew(isotherms[:,sfc], adiabat_p)
    
    #start the plot for the paper
    fig = plt.gcf()
    fig.set_size_inches(10, 8)
    ax = fig.add_subplot(gs[0])
    # dry adiabats
    ax.semilogy(theta, adiabat_p, color = 'g', lw = 0.25)
    # pseudo adiabats
    ax.semilogy(thetae, adiabat_p, color = 'b', lw = 0.25)
    # isotherms
    ax.semilogy(isotherms, adiabat_p, color = 'gray', lw = 0.25, ls = '--')
    # specific humidities
    ax.semilogy(my_q, q_p, color = 'purple', lw = 0.5, ls = '--')
    # label the specific humidities
    q_labels = [q*1000. if q*1000 < 1 else int(q*1000) for q in target_q]
    for iq in range(len(target_q)):
        ax.text(my_q[np.where(q_p == 850.)[0][0], iq], 850., str(q_labels[iq]), color = 'purple')
    
    ## plot the sounding ##
    # make sure our input are lists
    if type(temp) != list:
        #print( 'WARNING! converting to a list of temperature profiles.')
        temp = [temp]
    if type(t_dew) != list:
        #print( 'WARNING! Converting to a list of dewpoint profiles.')
        t_dew = [t_dew]
    if type(p) != list:
        #print( 'WARNING! Converting to a list of pressure profiles.')
        p = [p]
    if type(u) != list:
        #print( 'WARNING! Converting to a list of uwind profiles.')
        u = [u]
    if type(v) != list:
        #print( 'WARNING! Converting to a list of vwind profiles.')
        v = [v]
    
    # some error checking to ensure that there is a matching temperature and dewpoint list
    if len(temp) != len(t_dew):
        print( 'ERROR! You have an unequal number of temperature and dewpoint profiles')
    if len(temp_col) != len(temp):
        #print( 'WARNING! The number of temperature colors provided does not match the number of temperature profiles. Taking the same dewpoint color for each profile.')
        while len(temp_col) != len(temp):
            temp_col.append(temp_col[-1])
    if len(dew_col) != len(t_dew):
        #print( 'WARNING! The number of dewpoint colors provided does not match the number of dewpoint profiles. Taking the same dewpoint color for each profile.')
        while len(dew_col) != len(t_dew):
            dew_col.append(dew_col[-1])
    
    for i in range(len(temp)):
        #each i in the list is a profile of t, td, and p
        # make sure they are the right units
        if (np.min(temp[i]) > 0) and (np.max(temp[i] > 100.)):
            temp[i] -= 273.15
        if (np.min(t_dew[i]) > 0) and (np.max(t_dew[i] > 100.)):
            t_dew[i] -= 273.15
        ax.semilogy(skew(temp[i], p[i], p_max), p[i], color = temp_col[i], lw = 2)
        ax.semilogy(skew(t_dew[i], p[i], p_max), p[i], color = dew_col[i], lw = 2)
        if CAPE:
            my_q = getQ(t_dew[i], [100.], p[i])
            my_CAPE, my_CIN, my_Parcel, my_Parcel_p, LCLp, LFCp = indices.parcelAscent(temp[i]*1., my_q, p[i], parcel_type=1)
            my_title = my_title + '\nCAPE = ' + str(round(my_CAPE, 0)) + 'Jkg$^{-1}$, CIN = ' + str(round(my_CIN, 0)) + 'Jkg$^{-1}$'
            if np.nanmin(my_Parcel) > 0:
                my_Parcel = np.array([obs - 273.15 for obs in my_Parcel])
            ax.semilogy(skew(my_Parcel, my_Parcel_p, p_max), my_Parcel_p, color = 'gray', lw = 2)
            ax.semilogy([-100, 100], [LCLp, LCLp], color = 'k')
            ax.semilogy([-100, 100], [LFCp, LFCp], color = 'k')
    ax.set_ylim([np.nanmax([np.nanmax([np.nanmax(p_i) for p_i in p]), p_max]), 100])
    ax.grid(axis = 'y')
    ax.set_yticks(wmo_p)
    ax.set_yticklabels(wmo_p)
    ax.set_xlim([-40, 40])
    ax.set_xlabel('Temperature ($^{\circ}$C)')
    ax.set_ylabel('Pressure (hPa)')
    
    if date != -999:
        my_title = date + '\n' + my_title
    ax.set_title(my_title)    
    
    ## plot the wind barbs ##
    for i in range(len(u)):
        if u[i][0] != -999:
            # windBarbs(u, v, p, gs)
            # only use wind obs on wmo pressure levels so we can see all the wind barbs
            #print('Length p[i] = ' + str(len(p[i])))
            #print('Length u[i] = ' + str(len(u[i])))
            u_wmo = interpolate.interp1d(p[i], u[i], fill_value = 'extrapolate')(wmo_p)
            v_wmo = interpolate.interp1d(p[i], v[i], fill_value = 'extrapolate')(wmo_p)
            
            # add wind barbs to the SkewT
            ax2 = fig.add_subplot(gs[1], sharey=ax)
            ax2.barbs(np.zeros_like(wmo_p), wmo_p, u_wmo, v_wmo, barbcolor = 'k', \
                clip_on = False, zorder=100)
            ax2.set_xlim([-1, 1])
            ax2.set_ylim([np.nanmax([np.nanmax([np.nanmax(p_i) for p_i in p]), p_max]), 100])
            #print('Plotted wind barbs')
            ax2.set_xticks([])
            ax2.axis('off')

