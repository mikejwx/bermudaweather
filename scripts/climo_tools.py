# Script containing functions to be used to create the climatology figures
def update_daily():
    """
    Updates the csv containing all of the daily data with the latest observations.
    """
    import urllib.request
    import pandas as pd
    import numpy as np
    # Read BWS climate page
    # Grab the max, min, precip, sst, and sunshine
    # Append to the end of Daily.csv


