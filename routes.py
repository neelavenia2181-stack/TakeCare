from functools import wraps
from datetime import datetime, timezone, date
from flask import render_template, url_for, flash, redirect, request, abort
from flask_login import login_user, current_user, logout_user, login_required
from extensions import db, bcrypt
from models import User, Patient, Vital, Alert
from forms import LoginForm, RegistrationForm, PatientForm, VitalForm, UserForm, UpdateUserForm

# ─── RBAC decorator ──────────────────────────────────────────────────────────

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != 'admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated

# ─── Vitals auto-alert helper ────────────────────────────────────────────────

def _check_vitals_and_alert(patient_id, vital):
    """Auto-create Alert records when vitals are out of safe ranges."""
    alerts = []
    if vital.heart_rate is not None:
        if vital.heart_rate < 50:
            alerts.append(f"⚠ Low heart rate: {vital.heart_rate} bpm (normal 50–100)")
        elif vital.heart_rate > 120:
            alerts.append(f"⚠ High heart rate: {vital.heart_rate} bpm (normal 50–100)")
    if vital.blood_pressure_sys is not None and vital.blood_pressure_sys > 140:
        alerts.append(f"⚠ High systolic BP: {vital.blood_pressure_sys} mmHg (normal ≤140)")
    if vital.blood_pressure_dia is not None and vital.blood_pressure_dia > 90:
        alerts.append(f"⚠ High diastolic BP: {vital.blood_pressure_dia} mmHg (normal ≤90)")
    if vital.temperature is not None:
        if vital.temperature > 38.5:
            alerts.append(f"⚠ High temperature: {vital.temperature}°C (normal ≤38.5°C)")
        elif vital.temperature < 35.0:
            alerts.append(f"⚠ Low temperature: {vital.temperature}°C (normal ≥35.0°C)")
    for msg in alerts:
        db.session.add(Alert(patient_id=patient_id, message=msg))


def init_routes(app):

    # ─── Error Handlers ──────────────────────────────────────────────────────

    @app.errorhandler(403)
    def forbidden(e):
        return render_template('403.html'), 403

    # ─── Auth ────────────────────────────────────────────────────────────────

    @app.route("/register", methods=['GET', 'POST'])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        form = RegistrationForm()
        if form.validate_on_submit():
            hashed_password = bcrypt.generate_password_hash(form.password.data).decode('utf-8')
            user = User(username=form.username.data, email=form.email.data, password_hash=hashed_password)
            db.session.add(user)
            db.session.commit()
            flash('Your account has been created! You are now able to log in', 'success')
            return redirect(url_for('login'))
        return render_template('register.html', title='Register', form=form)

    @app.route("/login", methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        form = LoginForm()
        if form.validate_on_submit():
            # Search by username OR email
            user = User.query.filter((User.username == form.username.data) | (User.email == form.username.data)).first()
            if user and bcrypt.check_password_hash(user.password_hash, form.password.data):
                login_user(user, remember=form.remember.data)
                flash('Login successful!', 'success')
                next_page = request.args.get('next')
                return redirect(next_page) if next_page else redirect(url_for('dashboard'))
            else:
                flash('Invalid username or password.', 'danger')
        return render_template('login.html', title='Login', form=form)

    @app.route("/logout")
    def logout():
        logout_user()
        return redirect(url_for('login'))

    # ─── Dashboard ───────────────────────────────────────────────────────────

    @app.route("/")
    @app.route("/dashboard")
    @login_required
    def dashboard():
        total_patients = Patient.query.count()
        active_alerts = Alert.query.filter_by(is_resolved=False).count()
        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        vitals_today = Vital.query.filter(Vital.recorded_at >= today_start).count()

        # Critical patients = those with at least one unresolved alert
        critical_patient_ids = db.session.query(Alert.patient_id)\
            .filter_by(is_resolved=False).distinct().count()

        recent_alerts = Alert.query.filter_by(is_resolved=False)\
            .order_by(Alert.created_at.desc()).limit(5).all()

        recent_patients = Patient.query.order_by(Patient.admission_date.desc()).limit(5).all()

        return render_template('dashboard.html', title='Dashboard',
                               total_patients=total_patients,
                               active_alerts=active_alerts,
                               vitals_today=vitals_today,
                               critical_patients=critical_patient_ids,
                               recent_alerts=recent_alerts,
                               recent_patients=recent_patients)

    # ─── Patients ────────────────────────────────────────────────────────────

    @app.route("/patients")
    @login_required
    def patients_list():
        page = request.args.get('page', 1, type=int)
        search = request.args.get('q', '').strip()
        query = Patient.query
        if search:
            query = query.filter(Patient.name.ilike(f'%{search}%'))
        patients = query.order_by(Patient.admission_date.desc()).paginate(page=page, per_page=10)
        return render_template('patients/list.html', title='Patients', patients=patients, search=search)

    @app.route("/patients/add", methods=['GET', 'POST'])
    @login_required
    def patients_add():
        form = PatientForm()
        if form.validate_on_submit():
            p = Patient(
                name=form.name.data,
                dob=form.dob.data,
                gender=form.gender.data,
                contact=form.contact.data
            )
            db.session.add(p)
            db.session.commit()
            flash(f'Patient "{p.name}" added successfully.', 'success')
            return redirect(url_for('patients_detail', patient_id=p.id))
        return render_template('patients/form.html', title='Add Patient', form=form, action='Add')

    @app.route("/patients/<int:patient_id>")
    @login_required
    def patients_detail(patient_id):
        p = Patient.query.get_or_404(patient_id)
        vitals = Vital.query.filter_by(patient_id=patient_id)\
            .order_by(Vital.recorded_at.desc()).limit(20).all()
        alerts = Alert.query.filter_by(patient_id=patient_id)\
            .order_by(Alert.created_at.desc()).all()
        age = None
        if p.dob:
            today = date.today()
            age = today.year - p.dob.year - ((today.month, today.day) < (p.dob.month, p.dob.day))
        return render_template('patients/detail.html', title=p.name,
                               patient=p, vitals=vitals, alerts=alerts, age=age)

    @app.route("/patients/<int:patient_id>/edit", methods=['GET', 'POST'])
    @login_required
    def patients_edit(patient_id):
        p = Patient.query.get_or_404(patient_id)
        form = PatientForm(obj=p)
        if form.validate_on_submit():
            p.name = form.name.data
            p.dob = form.dob.data
            p.gender = form.gender.data
            p.contact = form.contact.data
            db.session.commit()
            flash(f'Patient "{p.name}" updated.', 'success')
            return redirect(url_for('patients_detail', patient_id=p.id))
        return render_template('patients/form.html', title='Edit Patient', form=form, action='Edit')

    @app.route("/patients/<int:patient_id>/delete", methods=['POST'])
    @login_required
    @admin_required
    def patients_delete(patient_id):
        p = Patient.query.get_or_404(patient_id)
        name = p.name
        db.session.delete(p)
        db.session.commit()
        flash(f'Patient "{name}" deleted.', 'warning')
        return redirect(url_for('patients_list'))

    # ─── Vitals ──────────────────────────────────────────────────────────────

    @app.route("/patients/<int:patient_id>/vitals/add", methods=['GET', 'POST'])
    @login_required
    def vitals_add(patient_id):
        p = Patient.query.get_or_404(patient_id)
        form = VitalForm()
        if form.validate_on_submit():
            v = Vital(
                patient_id=patient_id,
                heart_rate=form.heart_rate.data,
                blood_pressure_sys=form.blood_pressure_sys.data,
                blood_pressure_dia=form.blood_pressure_dia.data,
                temperature=form.temperature.data
            )
            db.session.add(v)
            db.session.flush()  # get v.id before commit
            _check_vitals_and_alert(patient_id, v)
            db.session.commit()
            flash('Vitals recorded successfully.', 'success')
            return redirect(url_for('patients_detail', patient_id=patient_id))
        return render_template('vitals/add.html', title='Record Vitals', form=form, patient=p)

    # ─── Alerts ──────────────────────────────────────────────────────────────

    @app.route("/alerts")
    @login_required
    def alerts_list():
        status = request.args.get('status', 'active')
        if status == 'resolved':
            alerts = Alert.query.filter_by(is_resolved=True).order_by(Alert.created_at.desc()).all()
        else:
            alerts = Alert.query.filter_by(is_resolved=False).order_by(Alert.created_at.desc()).all()
        return render_template('alerts/list.html', title='Alerts', alerts=alerts, status=status)

    @app.route("/alerts/<int:alert_id>/resolve", methods=['POST'])
    @login_required
    def alerts_resolve(alert_id):
        a = Alert.query.get_or_404(alert_id)
        a.is_resolved = True
        db.session.commit()
        flash('Alert resolved.', 'success')
        return redirect(request.referrer or url_for('alerts_list'))

    # ─── Admin: User Management ───────────────────────────────────────────────

    @app.route("/admin/users")
    @login_required
    @admin_required
    def admin_users():
        users = User.query.order_by(User.username).all()
        form = UserForm()
        update_form = UpdateUserForm()
        return render_template('admin/users.html', title='User Management', users=users, form=form, update_form=update_form)

    @app.route("/admin/users/add", methods=['POST'])
    @login_required
    @admin_required
    def admin_users_add():
        form = UserForm()
        if form.validate_on_submit():
            existing = User.query.filter_by(username=form.username.data).first()
            if existing:
                flash(f'Username "{form.username.data}" already exists.', 'danger')
            else:
                hashed = bcrypt.generate_password_hash(form.password.data).decode('utf-8')
                u = User(username=form.username.data, password_hash=hashed, role=form.role.data)
                db.session.add(u)
                db.session.commit()
                flash(f'User "{u.username}" created as {u.role}.', 'success')
        else:
            for field, errors in form.errors.items():
                for err in errors:
                    flash(f'{err}', 'danger')
        return redirect(url_for('admin_users'))

    @app.route("/admin/users/<int:user_id>/edit", methods=['POST'])
    @login_required
    @admin_required
    def admin_users_edit(user_id):
        u = User.query.get_or_404(user_id)
        form = UpdateUserForm()
        if form.validate_on_submit():
            # Check if username is already taken by another user
            existing = User.query.filter_by(username=form.username.data).first()
            if existing and existing.id != u.id:
                flash(f'Username "{form.username.data}" already exists.', 'danger')
            else:
                u.username = form.username.data
                u.role = form.role.data
                if form.password.data:
                    u.password_hash = bcrypt.generate_password_hash(form.password.data).decode('utf-8')
                db.session.commit()
                flash(f'User "{u.username}" updated.', 'success')
        else:
            for field, errors in form.errors.items():
                for err in errors:
                    flash(f'{err}', 'danger')
        return redirect(url_for('admin_users'))

    @app.route("/admin/users/<int:user_id>/delete", methods=['POST'])
    @login_required
    @admin_required
    def admin_users_delete(user_id):
        u = User.query.get_or_404(user_id)
        if u.id == current_user.id:
            flash('You cannot delete your own account.', 'danger')
            return redirect(url_for('admin_users'))
        db.session.delete(u)
        db.session.commit()
        flash(f'User "{u.username}" deleted.', 'warning')
        return redirect(url_for('admin_users'))
