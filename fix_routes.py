import re

with open('/home/akash/TakeCare/routes.py', 'r') as f:
    lines = f.readlines()

for i in range(len(lines)):
    line = lines[i]
    if i == 1:
        lines[i] = "from datetime import datetime,timezone,date\n"
    elif i == 5: # line 6
        lines[i] = "from models import User, patient as Patient, vital as Vital, Alerts as Alert\n"
    elif i == 6: # line 7
        lines[i] = "from forms import LoginForm, patientForm as PatientForm, vitalForm as VitalForm, UserForm\n"
    elif 16 <= i <= 33: # lines 17-34
        if lines[i].startswith('    '):
            lines[i] = lines[i][4:]
        if i == 26: # line 27
            lines[i] = lines[i].replace('alerts.append("⚠ High', 'alerts.append(f"⚠ High')
    elif i == 34: # line 35
        if lines[i].startswith('    '):
            lines[i] = lines[i][4:]
    elif 35 <= i <= 52: # lines 36-53
        if lines[i].startswith('    '):
            lines[i] = lines[i][4:]
        if i == 38: # line 39
            lines[i] = lines[i].replace('@app.routes', '@app.route')
        # indent lines 45-52
        if 44 <= i <= 51: # lines 45-52
            lines[i] = '    ' + lines[i]

with open('/home/akash/TakeCare/routes.py', 'w') as f:
    f.writelines(lines)
