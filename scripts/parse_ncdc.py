import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

with open('/Users/michaeljohnston/Dropbox/Climate/2143947994542doc.txt', 'r') as in_file1:
    instructions = in_file1.readlines()

# add two empty entries in instructions so that we can parse the whole document
instructions.append('\n')
instructions.append('\n')

with open('/Users/michaeljohnston/Dropbox/Climate/78016TXKF_1941-2006.txt', 'r') as in_file2:
    data = in_file2.readlines()[:2]


headers = []
column_names = []
idx = 0
while idx < (len(instructions) - 2):
    line = instructions[idx]
    if 'header' in line:
        header_name = line.split(':')[0]
        headers.append(header_name)
        idx += 3
    elif ('\t' not in line) and (instructions[idx + 1] == '\n') and (instructions[idx + 2] != '\n'):
        column_names.append(header_name + ', ' + line.split(':')[0])
        idx += 1
    else:
        idx += 1

colnums = [3, 4, 8, 11, 21, 23, 32, 816, 818, 822, 824, 913, 917, 918, 967]
colnames= ['DATE', 'TIME', 'WIND, DIR', 'WIND, SPD', 'TEMP', 'DEWPT', 'PRECIP24', 'SLP', 'ALT', 'TEMP2?', 'DEWPT2', '913', '917', '918', '967']
climo = pd.read_csv('/Users/michaeljohnston/Dropbox/Climate/78016TXKF_1941-2006.txt',
                    skiprows=[0,1], header=None, usecols=colnums)

climo.to_csv('/Users/michaeljohnston/Dropbox/Climate/78016TXKF_1941-2006_reduced.txt', header=colnames)
