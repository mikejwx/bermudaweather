"""
Script to use the HURDAT Best Track data on wind RMW and R34 and other storm parameters to 
estimate the values of RMW in forecasts where this is not available.
"""
import matplotlib.pyplot as plt
import os
import pandas as pd

from sklearn.neural_network import MLPRegressor
from sklearn.datasets import make_regression
from sklearn.model_selection import train_test_split


# change to the hurdat folder
fpath = '/mnt/c/Users/mcjoh/Documents/Hurricane History/'

# parse the hurdat file
hurdat_data = {key: []
               for key in ['StormID', 'StormName', 'YYYYMMDD', 'HHMM', 
                           'RecordIdentifier', 'Status', 'Latitude', 'Longitude', 
                           'MaximumSustainedWind', 'MinimumPressure', 
                           'R34NE', 'R34SE', 'R34SW', 'R34NW', 
                           'R50NE', 'R50SE', 'R50SW', 'R50NW', 
                           'R64NE', 'R64SE', 'R64SW', 'R64NW', 'RMW']}

with open('hurdat2-1851-2023-051124.txt') as hurdat_txt:
    for line in hurdat_txt.readlines():
        # strip the trailing ',\n' character
        line = line.replace('\n', '')
        # split the line on commas
        line = [elem.strip() for elem in line.split(',')]
        # if it begins with a 'AL' then this is a new storm
        if line[0].startswith('AL'):
            # grab important details from this line to use as header
            stormid = line[0]
            stormname = line[1]
        else:
            # populate the table with the storm details
            hurdat_data['StormID'].append(stormid)
            hurdat_data['StormName'].append(stormname)
            hurdat_data['YYYYMMDD'].append(line[0])
            hurdat_data['HHMM'].append(line[1])
            hurdat_data['RecordIdentifier'].append(line[2])
            hurdat_data['Status'].append(line[3])
            hurdat_data['Latitude'].append(float(line[4][:-1]))
            hurdat_data['Latitude'][-1] *= [1 if line[4][-1] == 'N' else -1][0]
            hurdat_data['Longitude'].append(float(line[5][:-1]))
            hurdat_data['Longitude'][-1] *= [1 if line[5][-1] == 'E' else -1][0]
            hurdat_data['MaximumSustainedWind'].append(float(line[6]))
            hurdat_data['MinimumPressure'].append(float(line[7]))
            hurdat_data['R34NE'].append(float(line[8]))
            hurdat_data['R34SE'].append(float(line[9]))
            hurdat_data['R34SW'].append(float(line[10]))
            hurdat_data['R34NW'].append(float(line[11]))
            hurdat_data['R50NE'].append(float(line[12]))
            hurdat_data['R50SE'].append(float(line[13]))
            hurdat_data['R50SW'].append(float(line[14]))
            hurdat_data['R50NW'].append(float(line[15]))
            hurdat_data['R64NE'].append(float(line[16]))
            hurdat_data['R64SE'].append(float(line[17]))
            hurdat_data['R64SW'].append(float(line[18]))
            hurdat_data['R64NW'].append(float(line[19]))
            hurdat_data['RMW'].append(float(line[20]))

# convert to a pandas dataframe
hurdat_data = pd.DataFrame(hurdat_data)

# filter to appropriate data
hurdat_data = hurdat_data[(hurdat_data['RMW'] > 0) & (hurdat_data['R34NE'] > 0)]

# each row is a sample, each column is a feature X[samples, features]
# y is the thing we're trying to predict, i.e., RMW
X = hurdat_data[['Latitude', 'Longitude', 
                 'MaximumSustainedWind', 'MinimumPressure', 
                 'R34NE', 'R34SE', 'R34SW', 'R34NW']].to_numpy()
y = hurdat_data['RMW'].to_numpy()

X_train, X_test, y_train, y_test = train_test_split(X, y, random_state=1)

tuning = {'hidden_layer_sizes': [],
          'activation': [],
          'solver': [],
          'alpha': [],
          'learning_rate': [],
          'shuffle': [],
          'tol': [],
          'score': []}

for hidden_layer_sizes in [100, 250, 500, 1000]:
    for activation in ['identity', 'logistic', 'tanh', 'relu']:
        for solver in ['lbfgs', 'sgd', 'adam']:
            for alpha in [0.00001, 0.0001, 0.001]:
                for learning_rate in ['constant', 'invscaling', 'adaptive']:
                    for shuffle in [True, False]:
                        for tol in [1e-4, 1e-3, 1e-2, 0.1]:
                            try:
                                regr = MLPRegressor(random_state=1, 
                                                    hidden_layer_sizes=hidden_layer_sizes,
                                                    activation=activation,
                                                    solver=solver,
                                                    alpha=alpha,
                                                    learning_rate=learning_rate,
                                                    shuffle=shuffle,
                                                    tol=tol)
                                regr.fit(X_train, y_train)
                                tuning['hidden_layer_sizes'].append(hidden_layer_sizes)
                                tuning['activation'].append(activation)
                                tuning['solver'].append(solver)
                                tuning['alpha'].append(alpha)
                                tuning['learning_rate'].append(learning_rate)
                                tuning['shuffle'].append(shuffle)
                                tuning['tol'].append(tol)
                                tuning['score'].append(regr.score(X_test, y_test))
                            except:
                                print('unable to train the regressor')

# convert tuning to a dataframe to organize
tuning = pd.DataFrame(tuning)

# sort by score
tuning = tuning.sort_values(by='score', ascending=False)

# highest score
hiscore = tuning.iloc[0]

# take the parameters from the highest score
regr = MLPRegressor(random_state=1, 
                    hidden_layer_sizes=hiscore['hidden_layer_sizes'],
                    activation=hiscore['activation'],
                    solver=hiscore['solver'],
                    alpha=hiscore['alpha'],
                    learning_rate=hiscore['learning_rate'],
                    shuffle=hiscore['shuffle'],
                    tol=hiscore['tol'])
regr.fit(X_train, y_train)

fig = plt.figure()
ax = fig.add_subplot(111)
ax.scatter(regr.predict(X_test), y_test)
ax.set_xlim([0, 150])
ax.set_xlabel('Modeled RMW')
ax.set_ylim([0, 150])
ax.set_ylabel('Observed RMW')
ax.grid()
plt.show()


import pickle

# Save the model to a file
with open('rmw_model.pkl', 'wb') as file:
    pickle.dump(regr, file)
