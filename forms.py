from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, DateField, SelectField, IntegerField, FloatField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional, EqualTo

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=20)])
    password = PasswordField('Password', validators=[DataRequired()])
    submit = SubmitField('Login')

class PatientForm(FlaskForm):
    name = StringField('Full Name', validators=[DataRequired()])
    dob = DateField('Date of Birth', format='%Y-%m-%d', validators=[DataRequired()])
    gender = SelectField('Gender', choices=[('Male', 'Male'), ('Female', 'Female'), ('Other', 'Other')], validators=[DataRequired()])
    contact = StringField('Contact Information', validators=[Optional()])
    submit = SubmitField('Save Patient')

class VitalForm(FlaskForm):
    heart_rate = IntegerField('Heart Rate (bpm)', validators=[Optional()])
    blood_pressure_sys = IntegerField('Systolic BP (mmHg)', validators=[Optional()])
    blood_pressure_dia = IntegerField('Diastolic BP (mmHg)', validators=[Optional()])
    temperature = FloatField('Temperature (°C)', validators=[Optional()])
    submit = SubmitField('Record Vitals')

class UserForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=2, max=20)])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=4)])
    confirm_password = PasswordField('Confirm Password', validators=[DataRequired(), EqualTo('password', message='Passwords must match')])
    role = SelectField('Role', choices=[('staff', 'Staff'), ('admin', 'Admin')], validators=[DataRequired()])
    submit = SubmitField('Create User')
