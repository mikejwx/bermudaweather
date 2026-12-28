
base_path = '/Users/michaeljohnston/Dropbox/Climate/climo_scripts/'
print('--> Getting the latest daily surface climate data')
with open('{}surface_updater.py'.format(base_path)) as surface_updater:
    exec(surface_updater.read())
