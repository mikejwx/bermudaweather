import numpy as np
import matplotlib.pyplot as plt
from matplotlib import gridspec
from scipy import interpolate
from constants import *
import skew


"""
EQLV    Equilibrium level (hPa)
EQLV    = level at which a parcel from the lowest 500 m of the atmosphere is raised dry adiabatically to the LCL and moist adiabatically to a level above which the temperature of the parcel is the same as the environment. If more than one Equilibrium Level exists, the highest one is chosen.
"""
def parcelAscent(temperature, q, pressure, parcel_type = 0, t_units = 'K', q_units = 'kg/kg', p_units = 'hPa'):
    """
    Calculate a parcel ascent, first following the dry adiabat until the 
    Lifiting Condensation Level (LCL), then following a pseudo-adiabat through 
    to 100 hPa or the highest input pressure level.
    
    Once a parcel ascent has been computed, the Convective Available Potential
    Energy (CAPE) is calculated between the lowest level of free convection 
    (LFC) and the highest level of neutral buoyancy (LNB). Similarly, Convective 
    Inhibition (CIN) is calculated between the LCL and the lowest LFC.
    ----------------------------------------------------------------------------
    INPUT:
    temperature = An environmental temperature profile in Kelvin, ie. f(z)
    q           = An environmental specific humidity profile in kg/kg, ie. f(z)
    pressure    = An environmental pressure profile in hPa, i.e. f(z)
    
    parcel_type = type of parcel used to compute ascent, either 0 = surface, or 
                  1 = mean of lowest 500 m ~ 50 hPa
    x_units     = the units of the provided temperature, q, or pressure
    """
    # First convert everything to the correct units
    if t_units == 'C':
        temperature = temperature + 273.15
    
    if q_units == 'g/kg':
        q = q/1000.
    
    if p_units == 'Pa':
        pressure = q/100.
    
    # Next, calculate the parcel
    from scipy import interpolate, integrate
    
    if parcel_type == 0:
        # Surface Parcel
        T0 = temperature[0]
        Q0 = q[0]
        P0 = pressure[0]
    elif parcel_type == 1:
        # Lowest ~500 m
        DP = g*500./100. # hPa change in pressure between the surface and 500 m for rho = 1 kg/m3
        
        theta_fun = interpolate.interp1d(x = pressure, y = temp2theta(temperature, pressure), fill_value = 'extrapolate')
        q_fun     = interpolate.interp1d(x = pressure, y = q, fill_value = 'extrapolate')
        p_layer = pressure[0] - np.arange(DP)
        T0 = PTtoTemp(integrate.trapz(x = p_layer, y = theta_fun(p_layer)*p_layer)/integrate.trapz(p_layer, p_layer), pressure[0])
        Q0 = integrate.trapz(x = p_layer, y = q_fun(p_layer)*p_layer)/integrate.trapz(p_layer, p_layer)
        P0 = pressure[0]

    # Then start parcel ascent:
    # Need to know the LCL_temperature and pressure
    Td0 = getDew(Q0, P0, q_units = 'kg/kg', p_units = 'hPa')
    # Use Bolton (1980)
    A = 1./(Td0 - 56.)
    B = np.log(T0/Td0)/800.
    LCL_temperature  = (1./(A + B)) + 56.
    LCL_pressure     = pressure[0]*(LCL_temperature/temperature[0])**(cpd/Rd)

    n_steps = 1000
    T_parcel = np.zeros(n_steps)
    P_parcel = np.zeros(n_steps)
    T_parcel[0] = T0
    P_parcel[0] = P0
    dp = (np.min([pressure[-1], 100.]) - pressure[0])/n_steps
    for i in range(1, n_steps):
        # do 1000 step integration between the surface and highest (or 100. hPa) pressure
        rho = 100.*P_parcel[i-1]/(Rd*T_parcel[i-1]) # Equation of state
        dz = - 100.*dp/(rho*g) # Hydrostatic balance
        if P_parcel[i-1] > LCL_pressure:
            # Parcel ascends dry adiabatically to the LCL
            T_parcel[i] = T_parcel[i-1] + gamma_d*dz # Dry Adiabatic Lapse Rate
            P_parcel[i] = P_parcel[i-1] + dp # Pressure at new level
        elif P_parcel[i-1] <= LCL_pressure:
            # Parcel ascends pseudoadiabatically through the rest of the atmosphere
            T_parcel[i] = T_parcel[i-1] + skew.getGM(T_parcel[i-1]*1., P_parcel[i-1]*1., t_units = 'K', p_units = 'hPa')*dz # Pseudoadiabatic lapse rate
            P_parcel[i] = P_parcel[i-1] + dp # pressure at new level

    # Find LFC, LNB, Calculate CAPE and CIN
    T_environment = interpolate.interp1d(x = pressure, y = temperature, fill_value = 'extrapolate')(P_parcel)
    rho = 100.*P_parcel/(Rd*T_parcel)
    dz = -100.*dp/(rho*g)
    # CAPE above LCL, above lowest LFC, below highest LNB
    CAPE = np.sum(np.where(((T_parcel - T_environment) > 0.)*(P_parcel < LCL_pressure), g*(T_parcel - T_environment)*dz/T_environment, 0))

    # lowest LFC, the lowest level above or equal to the LCL that is positively buoyant
    LFC_pressure = np.max(np.where(((T_parcel - T_environment) > 0.)*(P_parcel <= LCL_pressure), P_parcel, 0.))
    # CIN above LCL, below lowest LFC
    CIN = np.sum(np.where(((T_parcel - T_environment) < 0.)*(P_parcel < LCL_pressure)*(P_parcel > LFC_pressure), g*(T_parcel - T_environment)*dz/T_environment, 0))

    return CAPE, CIN, T_parcel, P_parcel, LCL_pressure, LFC_pressure


def getLFC(Tp, Te, QIN, PIN):
    """
    Function to calculate the level of free convection LFC.
    Tp = the temperature of a parcel, K
    Te = the temperature of the environment, K
    QIN = the specific humidity profile, kg/kg
    PIN = the pressure profile, hPa
    """
    # Locally define dry adiabatic lapse rate
    G_d  = g/cpd
    
    # Lets get some unit conversions going
    Q_0  = QIN[0] # surface specific humidity
    T_d0 = getDew(Q_0, PIN[0]) # surface dew point
    
    # Use the University of Wyoming's formula (Bolton, 1980) to find LCL temperature, K
    A    = 1./(T_d0 - 56.)
    B    = np.log(Tp/T_d0)/800.
    LCL  = (1./(A + B)) + 56.
    
    # Begin lifting the parcel to find where it is positively buoyant
    for level in range(len(Te)-1):
        # for each observed vertical level
        p_level_half = 0.5*(PIN[level+1] + PIN[level]) # pressure in between current level and the level above
        rho = (p_level_half*100.)/(Rd*Tp) # air density in the layer between the current level and the level above
        dz = -(PIN[level+1] - PIN[level])*100./(rho*g) # hydrostatic balance to get the height between the two levels e.g. dp/rho*g, rho = p/RT
        if Tp > LCL:
            #print('Parcel is below the LCL')
            # if the parcel is warmer than the LCL it is below the LCL and should cool at the dry adiabatic lapse rate
            Tp -= G_d*dz # dry adiabatic lapse rate
            if Tp < LCL:
                # the new parcel is now above the LCL
                # undo the ascent
                Tp += G_d*dz
                # find the difference between the parcel temperature and the LCL temperature
                dT = Tp - LCL
                # find the height change needed for the parcel to get to the LCL temperature
                delta_z = dT/G_d
                # set parcel temperature to the LCL and then lift the parcel the remaining distance but moist adiabatically
                Tp = LCL
                p_level_middle = 0.5*(PIN[level] + (PIN[level] - PIN[level-1])*delta_z/dz + PIN[level-1])
                Tp -= getGM(LCL, p_level_middle)*(dz - delta_z)
        else:
            # above LCL cool at moist lapse rate
            Tp -= getGM(Tp, p_level_half)*dz
            # print([PIN[level], Tp, Te[level], level])
            if Tp >= Te[level+1]:
                # if the parcel is warmer than environment it is free
                LFCT = Tp # set LFC temperature
                break
    if level == (len(Te)-2):
        LFCT = None
    
    return LFCT

def showalter(temp, q, pres, t_units='C', q_units='kg/kg', p_units='hPa'):
    """
    The Showalter Index is the difference between the 500 hPa temperature and
    the temperature of a parcel lifted from 850 hPa to 500 hPa.
    
    SHOW    = T500 - Tparcel
    T500    = Environmental Temperature at 500 hPa
    Tparcel = Temperature of a parcel lifted from 850 hPa to 500 hPa
    """
    # Unit conversion
    if t_units == 'K':
        temp_c = temp - T_0
    elif t_units == 'F':
        temp_c = (temp - 32)/1.8
    else:
        temp_c = temp*1.
    
    if q_units == 'g/kg':
        q_kgkg = q/1000
    else:
        q_kgkg = q*1.
    
    if p_units == 'Pa':
        p_hPa = pres/100.
    else:
        p_hPa = pres*1.
    
    # Compute Showalter Index
    T500 = temp_c[p_hPa == 500.][0]
    Pparcel = 850.
    Tparcel = temp_c[p_hPa == Pparcel][0]
    Qparcel = q_kgkg[p_hPa == Pparcel][0]
    
    # Lift the parcel from 850 to 500 in 1 hPa increments
    dp = 1.
    n_inc = 850 - 500
    for increment in range(n_inc):
        rho = Pparcel*100/((Tparcel + T_0)*Rd)
        dz = dp*100./(rho*g)
        Qs = skew.getQ(Tparcel, [100.], Pparcel, t_units='C', p_units='hPa')[0]
        if Qparcel < Qs:
            # Tparcel decreases at dry adiabatic lapse rate
            # Update the parcel variables, Qparcel is unchanged
            Tparcel += gamma_d*dz
            Pparcel -= dp
        else:
            # Tparcel decreases at moist adiabatic lapse rate
            # Update the parcel variables, reset Qparcel to be Qs at the current pressure level
            Tparcel += skew.getGM(Tparcel, Pparcel, t_units='C', p_units='hPa')*dz
            Pparcel -= dp
            Qparcel = Qs*1.
        
    showalter_index = T500 - Tparcel
    
    return showalter_index

def lift(temp, q, pres, t_units='C', q_units='kg/kg', p_units='hPa'):
    """
    The lifted Index is the difference between the 500 hPa temperature and
    the temperature of a parcel lifted from near the surface to 500 hPa.
    
    LIFT    = T500 - Tparcel
    T500    = Environmental Temperature at 500 hPa
    Tparcel = Temperature of a parcel lifted from a surface parcel to 500 hPa
    * a surface parcel here is taken to have the average properties of the lowest 500 m
    """
    # Unit conversion
    if t_units == 'K':
        temp_c = temp - T_0
    elif t_units == 'F':
        temp_c = (temp - 32)/1.8
    else:
        temp_c = temp*1.
    
    if q_units == 'g/kg':
        q_kgkg = q/1000
    else:
        q_kgkg = q*1.
    
    if p_units == 'Pa':
        p_hPa = pres/100.
    else:
        p_hPa = pres*1.
    
    # Compute Showalter Index
    T500 = temp_c[p_hPa == 500.][0]
    Pparcel = np.nanmax(p_hPa)
    Tparcel = temp_c[p_hPa == Pparcel][0]
    Qparcel = q_kgkg[p_hPa == Pparcel][0]
    
    # Lift the parcel from 850 to 500 in 1 hPa increments
    dp = 1.
    n_inc = int(Pparcel) - 500
    for increment in range(n_inc):
        rho = Pparcel*100/((Tparcel + T_0)*Rd)
        dz = dp*100./(rho*g)
        Qs = skew.getQ(Tparcel, [100.], Pparcel, t_units='C', p_units='hPa')[0]
        if Qparcel < Qs:
            # Tparcel decreases at dry adiabatic lapse rate
            # Update the parcel variables, Qparcel is unchanged
            Tparcel += gamma_d*dz
            Pparcel -= dp
        else:
            # Tparcel decreases at moist adiabatic lapse rate
            # Update the parcel variables, reset Qparcel to be Qs at the current pressure level
            Tparcel += skew.getGM(Tparcel, Pparcel, t_units='C', p_units='hPa')*dz
            Pparcel -= dp
            Qparcel = Qs*1.
        
    showalter_index = T500 - Tparcel
    
    return showalter_index


def ttotals(t850, td850, t500):
    cross_totals = td850 - t500
    vertical_totals = t850 - t500
    total_totals = vertical_totals + cross_totals
    
    return total_totals


def swet(t850, td850, t500, wspd850, wspd500, wdir850, wdir500):
    ttot = ttotals(t850, td850, t500)
    term2 = np.max(ttot - 49, 0)
    shear = 125*(np.sin(np.radians(wdir500) - np.radians(wdir850)) + 0.2)
    swet = 12*td850 + 20*term2 + 2*wspd850 + wspd500 + shear
    
    return swet


def kinx(t850, td850, t700, td700, t500):
    k_index = (t850 - t500) + td850 - (t700 - td700)
    
    return k_index


def brch(t_prof, q_prof, u_prof, v_prof, p_prof):
    cape = getCape()
    u2 = integrate(u_prof, lowest_6000m)
    v2 = integrate(v_prof, lowest_6000m)
    u1 = integrate(u_prof, lowest_500m)
    v1 = integrate(v_prof, lowest_500m)
    dU = u2 - u1
    dV = v2 - v1
    brn = cape/(0.5*(dU**2 + dV**2))
    return brn

def getThickness(gph_1, gph_2):
    """
    Thickness is the difference in geopotential height between two pressure levels.
    gph_1 must be a height at a pressure level closer to the surface than gph_2
    """
    
    thickness = gph2 - gph1
    return thickness


def getPWAT(t_prof, q_prof, p_prof, gph_prof):
    """
    Vertical integral of the water vapour in the column.
    """
    rho_prof = p_prof/(Rd*t_prof*(1 + 0.608*q_prof))
    pwat = integrate(q_prof*rho_prof, whole_column)
    return pwat
