################################################################################
################################### Constants ##################################
################################################################################

g = 9.81            # Acceleration due to gravity (m s^{-2})
cpd = 1005.         # Specific heat capacity of dry air at constant pressure
                    #   (J kg^{-1} K^{-1})
cl = 4200.          # Specific heat capacity of liquid water (J kg^{-1} K^{-1})
R = 8.314           # Universal gas constant (J K^{-1} mol^{-1})
Mrd = 0.0289        # Molar mass of dry air of standard composition (kg mol^{-1})
Mrv = 0.018         # Molar mass of water vapour (kg mol^{-1})
EPS = Mrv/Mrd       # Ratio of molar masses of water vapour and dry air
Rd = 287.05         # Specific gas constant for dry air (J kg^{-1} K^{-1})
Rv = R/Mrv          # Gas constant for water vapour (J kg^{-1} K^{-1})
Lv = 2.501e06       # Latent heat of vapourisation (J kg^{-1})
Lm = 3.3e05         # Latent heat of melting (J kg^{-1})
Ls = Lv + Lm        # Latent heat of sublimation (J kg^{-1})
gamma_d = -g/cpd    # Dry adiabatic lapse rate (K m^{-1})
p0 = 1000.          # Standard pressure level (hPa)
e_0 = 611.2         # Saturation vapour pressure for T_0 = 273.15 (Pa)
T_0 = 273.15        # Melting point of water (K)
