from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta, date
from functools import wraps
import os
import csv
from io import StringIO
from flask import Response
from calendar import monthrange
import uuid
import qrcode
from flask import request



app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SESSION_SECRET', 'dev-secret-key-change-in-production')
basedir = os.path.abspath(os.path.dirname(__file__))
# Configure database: prefer `DATABASE_URL` env var (use Supabase Postgres).
# If not set, default to the provided Supabase connection string with URL-encoded password
# Note: password spaces are encoded as %20. Add `?sslmode=require` for Supabase SSL.
default_db = os.environ.get('DATABASE_URL') or 'postgresql+psycopg2://postgres:HR%20Management%20System2025@db.ynbbxmxxqfwffzszytag.supabase.co:5432/postgres?sslmode=require'
app.config['SQLALCHEMY_DATABASE_URI'] = default_db
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='Employee')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    notifications = db.relationship('Notification', backref='user', lazy=True, cascade='all, delete-orphan')


class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text)
    employees = db.relationship('Employee', backref='department', lazy=True)

class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(50), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    date_of_birth = db.Column(db.Date)
    address = db.Column(db.Text)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    position = db.Column(db.String(100))
    hire_date = db.Column(db.Date, nullable=False)
    salary = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    qr_token = db.Column(db.String(64), unique=True, nullable=True)
    
    attendance_records = db.relationship('Attendance', backref='employee', lazy=True, cascade='all, delete-orphan')
    leave_records = db.relationship('Leave', backref='employee', lazy=True, cascade='all, delete-orphan')
    payroll_records = db.relationship('Payroll', backref='employee', lazy=True, cascade='all, delete-orphan')

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), nullable=False)
    check_in = db.Column(db.String(10))
    check_out = db.Column(db.String(10))
    hours_worked = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class LeaveType(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    days_allowed = db.Column(db.Integer, nullable=False)
    leaves = db.relationship('Leave', backref='leave_type', lazy=True)

class Leave(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    leave_type_id = db.Column(db.Integer, db.ForeignKey('leave_type.id'), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    days = db.Column(db.Integer)
    reason = db.Column(db.Text)
    status = db.Column(db.String(20), default='pending')
    approved_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    approved_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class LeaveBalance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    leave_type_id = db.Column(db.Integer, db.ForeignKey('leave_type.id'), nullable=False)
    balance_days = db.Column(db.Float, default=0)
    last_updated = db.Column(db.Date, default=date.today)

class Payroll(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    month = db.Column(db.Date, nullable=False)
    basic_salary = db.Column(db.Float, nullable=False)
    allowances = db.Column(db.Float, default=0)
    deductions = db.Column(db.Float, default=0)
    bonus = db.Column(db.Float, default=0)
    gross_salary = db.Column(db.Float, nullable=False)
    net_salary = db.Column(db.Float, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Holiday(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    date = db.Column(db.Date, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Notification(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.String(255), nullable=False)
    url = db.Column(db.String(255))  # where to go when clicked (optional)
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


def auto_accrue_leave_balances():
    today = date.today()
    employees = Employee.query.all()
    leave_types = LeaveType.query.all()

    for emp in employees:
        for lt in leave_types:

            balance = LeaveBalance.query.filter_by(
                employee_id=emp.id,
                leave_type_id=lt.id
            ).first()

            if not balance:
                balance = LeaveBalance(
                    employee_id=emp.id,
                    leave_type_id=lt.id,
                    balance_days=0,
                    last_updated=today
                )
                db.session.add(balance)
                db.session.flush()

                # Create leave balance rows for this employee
            for lt in LeaveType.query.all():
                lb = LeaveBalance(
                    employee_id=employee.id,
                    leave_type_id=lt.id,
                    balance_days=0
                )
                db.session.add(lb)


            # Monthly accrual only once per month
            if balance.last_updated.month != today.month:
                balance.balance_days += lt.days_allowed / 12
                if balance.balance_days < 0:
                    balance.balance_days = 0
                balance.last_updated = today

    db.session.commit()


def create_notification(user_or_id, message, url=None):
    """Small helper to create a notification."""
    if isinstance(user_or_id, int):
        user_id = user_or_id
    else:
        user_id = user_or_id.id

    n = Notification(user_id=user_id, message=message, url=url)
    db.session.add(n)
    # no commit here – we commit in the calling route

def generate_employee_qr(employee):
    """
    Ensure employee has a QR token and generate a PNG QR code file.
    Returns the relative path to the QR image for use in templates.
    """
    # 1) If no token, create a new one
    if not employee.qr_token:
        employee.qr_token = uuid.uuid4().hex
        db.session.commit()

    # 2) Build the URL that will be encoded in the QR
    qr_url = url_for('qr_attendance', token=employee.qr_token, _external=True)

    # 3) Generate QR image
    img = qrcode.make(qr_url)

    qr_folder = os.path.join(basedir, 'static', 'qr_codes')
    os.makedirs(qr_folder, exist_ok=True)

    filename = f"employee_{employee.id}.png"
    filepath = os.path.join(qr_folder, filename)
    img.save(filepath)

    # This path is used in <img src="">
    return f"/static/qr_codes/{filename}"




@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated or current_user.role not in roles:
                # flash('You do not have permission to access this page.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password', 'danger')
    
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if password != confirm_password:
            flash('Passwords do not match!', 'danger')
            departments = Department.query.all()
            return render_template('register.html', departments=departments)
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered. Please login.', 'danger')
            departments = Department.query.all()
            return render_template('register.html', departments=departments)
        
        if User.query.filter_by(username=username).first():
            flash('Username already taken. Please choose another.', 'danger')
            departments = Department.query.all()
            return render_template('register.html', departments=departments)
        
        if Employee.query.filter_by(email=email).first():
            flash('Employee with this email already exists. Please contact HR.', 'danger')
            departments = Department.query.all()
            return render_template('register.html', departments=departments)
        
        try:
            employee = Employee(
                first_name=request.form.get('first_name'),
                last_name=request.form.get('last_name'),
                email=email,
                phone=request.form.get('phone'),
                date_of_birth=datetime.strptime(request.form.get('date_of_birth'), '%d-%m-%Y').date(),
                address=request.form.get('address'),
                department_id=request.form.get('department_id'),
                position=request.form.get('position'),
                hire_date=datetime.strptime(request.form.get('hire_date'), '%d-%m-%Y').date(),
                salary=0.0,
                status='active'
            )
            db.session.add(employee)
            db.session.flush()
            
            user = User(
                username=username,
                email=email,
                password=generate_password_hash(password),
                role='Employee'
            )
            db.session.add(user)
            db.session.commit()
            
            flash('Registration successful! You can now login and access all employee features.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.session.rollback()
            flash(f'Registration failed: {str(e)}', 'danger')
            departments = Department.query.all()
            return render_template('register.html', departments=departments)
    
    departments = Department.query.all()
    return render_template('register.html', departments=departments)


@app.route('/run-auto-leave-update')
@login_required
@role_required('HR')
def run_auto_leave_update():
    auto_accrue_leave_balances()
    flash("Leave balances updated!", "success")
    return redirect(url_for('dashboard'))

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'Employee':
        return redirect(url_for('employee_dashboard'))

    today = date.today()

    total_employees = Employee.query.count()

    employees_on_leave = Leave.query.filter(
        Leave.status == 'approved',
        Leave.start_date <= today,
        Leave.end_date >= today
    ).count()

    pending_leave_requests = Leave.query.filter_by(status='pending').count()

    current_month = today.month
    current_year = today.year
    payrolls_this_month = Payroll.query.filter(
        db.extract('month', Payroll.month) == current_month,
        db.extract('year', Payroll.month) == current_year
    ).count()

    departments = Department.query.all()
    dept_data = {dept.name: Employee.query.filter_by(department_id=dept.id).count() for dept in departments}

    attendance_today = Attendance.query.filter_by(date=today).count()

    # ✅ Only future / ongoing approved leaves
    recent_leaves = Leave.query.filter(
        Leave.start_date >= today,
        Leave.status == 'approved'
    ).order_by(Leave.start_date.asc()).limit(5).all()

    # ✅ Only birthdays that are still coming in this month
    upcoming_birthdays = Employee.query.filter(
        db.extract('month', Employee.date_of_birth) == today.month,
        db.extract('day', Employee.date_of_birth) >= today.day
    ).order_by(db.extract('day', Employee.date_of_birth).asc()).all()

    # ✅ Upcoming holidays ONLY for the current year (employee view)
    upcoming_holidays = Holiday.query.filter(
        Holiday.date >= today,
        db.extract('year', Holiday.date) == today.year
    ).order_by(Holiday.date.asc()).limit(6).all()


    # Salary data for last 6 months
    monthly_salary_data = {}
    for i in range(6):
        month_date = today - timedelta(days=30 * i)
        month_key = month_date.strftime('%b %Y')
        month_payrolls = Payroll.query.filter(
            db.extract('month', Payroll.month) == month_date.month,
            db.extract('year', Payroll.month) == month_date.year
        ).all()
        monthly_salary_data[month_key] = sum(p.net_salary for p in month_payrolls)

    return render_template(
        'dashboard.html',
        total_employees=total_employees,
        employees_on_leave=employees_on_leave,
        pending_leave_requests=pending_leave_requests,
        payrolls_this_month=payrolls_this_month,
        dept_data=dept_data,
        attendance_today=attendance_today,
        recent_leaves=recent_leaves,
        upcoming_birthdays=upcoming_birthdays,
        monthly_salary_data=monthly_salary_data,
        upcoming_holidays=upcoming_holidays,
        today=today  # for “in X days” text
    )


@app.route('/holiday/add', methods=['POST'])
@login_required
@role_required('HR')
def add_holiday():
    name = request.form.get("name")
    date = datetime.strptime(request.form.get("date"), "%Y-%m-%d").date()

    h = Holiday(name=name, date=date)
    db.session.add(h)
    db.session.commit()

    flash("Holiday added!", "success")
    return redirect(url_for("dashboard"))


@app.route('/holiday/<int:id>/edit', methods=['POST'])
@login_required
@role_required('HR')
def edit_holiday(id):
    h = Holiday.query.get_or_404(id)
    h.name = request.form.get("name")
    h.date = datetime.strptime(request.form.get("date"), "%Y-%m-%d").date()

    db.session.commit()
    flash("Holiday updated!", "success")
    return redirect(url_for("dashboard"))


@app.route('/holiday/<int:id>/delete', methods=['POST'])
@login_required
@role_required('HR')
def delete_holiday(id):
    h = Holiday.query.get_or_404(id)
    db.session.delete(h)
    db.session.commit()

    flash("Holiday removed!", "danger")
    return redirect(url_for("dashboard"))


@app.route('/employees')
@login_required
def employees():
    search_query = request.args.get('search', '')
    department_filter = request.args.get('department', '')
    status_filter = request.args.get('status', '')
    
    query = Employee.query
    
    if search_query:
        query = query.filter(
            (Employee.first_name.contains(search_query)) |
            (Employee.last_name.contains(search_query)) |
            (Employee.email.contains(search_query))
        )
    
    if department_filter:
        query = query.filter_by(department_id=department_filter)
    
    if status_filter:
        query = query.filter_by(status=status_filter)
    
    employees_list = query.all()
    departments = Department.query.all()
    
    return render_template('employees.html', employees=employees_list, departments=departments)

@app.route('/employees/add', methods=['GET', 'POST'])
@login_required
@role_required('HR', 'Manager')
def add_employee():
    if request.method == 'POST':
        email = request.form.get('email')
        
        if User.query.filter_by(email=email).first():
            flash('A user account with this email already exists!', 'danger')
            departments = Department.query.all()
            return render_template('add_employee.html', departments=departments)
        
        if Employee.query.filter_by(email=email).first():
            flash('An employee with this email already exists!', 'danger')
            departments = Department.query.all()
            return render_template('add_employee.html', departments=departments)
        
        try:
            employee = Employee(
                first_name=request.form.get('first_name'),
                last_name=request.form.get('last_name'),
                email=email,
                phone=request.form.get('phone'),
                date_of_birth=datetime.strptime(request.form.get('date_of_birth'), '%Y-%m-%d').date(),
                address=request.form.get('address'),
                department_id=request.form.get('department_id'),
                position=request.form.get('position'),
                hire_date=datetime.strptime(request.form.get('hire_date'), '%Y-%m-%d').date(),
                salary=float(request.form.get('salary')),
                status=request.form.get('status', 'active')
            )
            db.session.add(employee)
            db.session.flush()
            
            password = request.form.get('password', 'employee123')
            username = email.split('@')[0]
            
            base_username = username
            counter = 1
            while User.query.filter_by(username=username).first():
                username = f"{base_username}{counter}"
                counter += 1
            
            user = User(
                username=username,
                email=email,
                password=generate_password_hash(password),
                role='Employee'
            )
            db.session.add(user)
            db.session.commit()
            
            flash(f'Employee added successfully! Login credentials created. Username: {username}, Password: {password}', 'success')
            return redirect(url_for('employees'))
        except Exception as e:
            db.session.rollback()
            flash(f'Error adding employee: {str(e)}', 'danger')
            departments = Department.query.all()
            return render_template('add_employee.html', departments=departments)
    
    departments = Department.query.all()
    return render_template('add_employee.html', departments=departments)

@app.route('/employees/<int:id>')
@login_required
def employee_profile(id):
    employee = Employee.query.get_or_404(id)
    attendance_records = Attendance.query.filter_by(employee_id=id).order_by(Attendance.date.desc()).limit(10).all()
    leave_records = Leave.query.filter_by(employee_id=id).order_by(Leave.created_at.desc()).limit(10).all()
    payroll_records = Payroll.query.filter_by(employee_id=id).order_by(Payroll.month.desc()).limit(6).all()
    
    return render_template('employee_profile.html', employee=employee, 
                         attendance_records=attendance_records,
                         leave_records=leave_records,
                         payroll_records=payroll_records)

@app.route('/employees/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('HR', 'Manager')
def edit_employee(id):
    employee = Employee.query.get_or_404(id)
    
    if request.method == 'POST':
        employee.first_name = request.form.get('first_name')
        employee.last_name = request.form.get('last_name')
        employee.email = request.form.get('email')
        employee.phone = request.form.get('phone')
        employee.date_of_birth = datetime.strptime(request.form.get('date_of_birth'), '%Y-%m-%d').date()
        employee.address = request.form.get('address')
        employee.department_id = request.form.get('department_id')
        employee.position = request.form.get('position')
        employee.hire_date = datetime.strptime(request.form.get('hire_date'), '%Y-%m-%d').date()
        employee.salary = float(request.form.get('salary'))
        employee.status = request.form.get('status')
        
        db.session.commit()
        flash('Employee updated successfully!', 'success')
        return redirect(url_for('employee_profile', id=id))
    
    departments = Department.query.all()
    return render_template('edit_employee.html', employee=employee, departments=departments)

@app.route('/employees/<int:id>/delete', methods=['POST'])
@login_required
@role_required('HR')
def delete_employee(id):
    employee = Employee.query.get_or_404(id)
    db.session.delete(employee)
    db.session.commit()
    flash('Employee deleted successfully!', 'success')
    return redirect(url_for('employees'))


@app.route('/attendance')
@login_required
def attendance():
    date_filter = request.args.get('date', '')
    employee_filter = request.args.get('employee', '')
    department_filter = request.args.get('department', '')
    export = request.args.get('export', '')

    query = Attendance.query

    # ✅ Always work date-wise – default = today's date
    if date_filter:
        filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
    else:
        filter_date = date.today()
        date_filter = filter_date.strftime('%Y-%m-%d')

    # Filter by date
    query = query.filter_by(date=filter_date)

    if employee_filter:
        query = query.filter_by(employee_id=employee_filter)

    if department_filter:
        query = query.join(Employee).filter(Employee.department_id == department_filter)

    attendance_records = query.order_by(Attendance.employee_id.asc()).all()
    employees_list = Employee.query.filter_by(status='active').all()
    departments = Department.query.all()

    # ✅ CSV download for that day (with current filters)
    if export == 'csv':
        si = StringIO()
        writer = csv.writer(si)
        writer.writerow(['Employee', 'Department', 'Date', 'Status', 'Check In', 'Check Out', 'Hours Worked'])

        for record in attendance_records:
            writer.writerow([
                f"{record.employee.first_name} {record.employee.last_name}",
                record.employee.department.name if record.employee.department else '',
                record.date.strftime('%Y-%m-%d'),
                record.status,
                record.check_in or '',
                record.check_out or '',
                record.hours_worked
            ])

        output = si.getvalue()
        return Response(
            output,
            mimetype="text/csv",
            headers={"Content-disposition": f"attachment; filename=attendance_{date_filter}.csv"}
        )

    return render_template(
        'attendance.html',
        attendance_records=attendance_records,
        employees=employees_list,
        departments=departments,
        date_filter=date_filter  # ✅ important for template
    )

@app.route('/attendance/mark', methods=['GET', 'POST'])
@login_required
@role_required('HR', 'Manager')
def mark_attendance():
    if request.method == 'POST':
        employee_id = request.form.get('employee_id')
        date_str = request.form.get('date')
        status = request.form.get('status')
        check_in = request.form.get('check_in')
        check_out = request.form.get('check_out')

        attendance_date = datetime.strptime(date_str, '%Y-%m-%d').date()

        existing = Attendance.query.filter_by(
            employee_id=employee_id,
            date=attendance_date
        ).first()
        if existing:
            flash('Attendance already marked for this employee on this date.', 'warning')
            return redirect(url_for('mark_attendance', date=date_str))

        hours_worked = 0

        # ✅ For PRESENT and HALF-DAY: time is mandatory and hours are calculated
        if status in ['present', 'half-day']:
            if not check_in or not check_out:
                flash('Please enter both check-in and check-out time for Present / Half Day.', 'danger')
                return redirect(url_for('mark_attendance', date=date_str))

            try:
                # Expecting 12-hour format like "09:30 AM" / "06:30 PM"
                check_in_time = datetime.strptime(check_in.strip().upper(), '%I:%M %p').time()
                check_out_time = datetime.strptime(check_out.strip().upper(), '%I:%M %p').time()
            except ValueError:
                flash('Invalid time format! Use format like 09:30 AM or 06:30 PM.', 'danger')
                return redirect(url_for('mark_attendance', date=date_str))

            check_in_dt = datetime.combine(attendance_date, check_in_time)
            check_out_dt = datetime.combine(attendance_date, check_out_time)

            if check_out_dt <= check_in_dt:
                flash('Check-out time must be after check-in time.', 'danger')
                return redirect(url_for('mark_attendance', date=date_str))

            # Same calculation for present & half-day (based on your input times)
            hours_worked = (check_out_dt - check_in_dt).total_seconds() / 3600

        # Absent / Leave → no times, hours_worked stays 0
        attendance = Attendance(
            employee_id=employee_id,
            date=attendance_date,
            status=status,
            check_in=check_in,
            check_out=check_out,
            hours_worked=round(hours_worked, 2)
        )

        db.session.add(attendance)

        # 🔔 Create notification for that employee
        employee = Employee.query.get(int(employee_id))
        if employee:
            emp_user = User.query.filter_by(email=employee.email).first()
            if emp_user:
                # Example: "Attendance marked as PRESENT for 27 Nov 2025."
                msg = f"Attendance marked as {status.upper()} for {attendance_date.strftime('%d %b %Y')}."
                create_notification(
                    emp_user,                 # user or user_id
                    msg,
                    url=url_for('my_attendance')  # where employee goes when clicking
                )

        db.session.commit()
        flash('Attendance marked successfully!', 'success')
        return redirect(url_for('attendance', date=date_str))

    employees_list = Employee.query.filter_by(status='active').all()
    return render_template('mark_attendance.html', employees=employees_list)




@app.route('/leaves')
@login_required
def leaves():
    # HR / Manager view: can filter + download
    if current_user.role in ['HR', 'Manager']:
        status_filter = request.args.get('status', '')
        date_filter = request.args.get('date', '')
        employee_filter = request.args.get('employee', '').strip()
        export = request.args.get('export', '')

        query = Leave.query

        # Filter by status
        if status_filter:
            query = query.filter_by(status=status_filter)

        # 🔹 NEW: filter by employee name (first or last)
        if employee_filter:
            query = query.join(Employee).filter(
                (Employee.first_name.ilike(f"%{employee_filter}%")) |
                (Employee.last_name.ilike(f"%{employee_filter}%"))
            )

        # Filter by date (leaves covering this date)
        filter_date = None
        if date_filter:
            filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            query = query.filter(
                Leave.start_date <= filter_date,
                Leave.end_date >= filter_date
            )

        leaves_list = query.order_by(Leave.start_date.desc()).all()

        # CSV download with current filters
        if export == 'csv':
            si = StringIO()
            writer = csv.writer(si)
            writer.writerow(
                ['Employee', 'Leave Type', 'Start Date', 'End Date', 'Days', 'Status', 'Reason']
            )

            for leave in leaves_list:
                writer.writerow([
                    f"{leave.employee.first_name} {leave.employee.last_name}",
                    leave.leave_type.name,
                    leave.start_date.strftime('%Y-%m-%d'),
                    leave.end_date.strftime('%Y-%m-%d'),
                    leave.days,
                    leave.status,
                    leave.reason or ''
                ])

            output = si.getvalue()
            filename = f"leaves_{date_filter or 'all'}.csv"

            return Response(
                output,
                mimetype="text/csv",
                headers={"Content-disposition": f"attachment; filename={filename}"}
            )

        return render_template(
            'leaves.html',
            leaves=leaves_list,
            status_filter=status_filter,
            date_filter=date_filter,
            employee_filter=employee_filter  # 🔹 send to template
        )

    # Employee view: unchanged
    else:
        employee = Employee.query.filter_by(email=current_user.email).first()
        if employee:
            leaves_list = Leave.query.filter_by(
                employee_id=employee.id
            ).order_by(Leave.created_at.desc()).all()
        else:
            leaves_list = []

        return render_template('leaves.html', leaves=leaves_list)



@app.route('/leaves/apply', methods=['GET', 'POST'])
@login_required
def apply_leave():
    # Get the logged-in employee
    employee = Employee.query.filter_by(email=current_user.email).first()

    if not employee:
        flash('Employee profile not found. Please contact HR.', 'danger')
        return redirect(url_for('dashboard'))

    if request.method == 'POST':
        leave_type_id = int(request.form.get('leave_type_id'))
        leave_type = LeaveType.query.get_or_404(leave_type_id)

        start_date = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
        end_date   = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
        reason     = request.form.get('reason')

        # ---- LIMIT: 1 Sick + 1 Casual + 1 Earned per month ----
        limited_types = ['Sick Leave', 'Casual Leave', 'Earned Leave']
        if leave_type.name in limited_types:
            existing_count = Leave.query.filter_by(
                employee_id=employee.id,
                leave_type_id=leave_type_id
            ).filter(
                db.extract('year', Leave.start_date) == start_date.year,
                db.extract('month', Leave.start_date) == start_date.month,
                Leave.status.in_(['pending', 'approved'])
            ).count()

            if existing_count >= 1:
                flash(
                    f'You have already used your {leave_type.name} for this month. '
                    f'Please use Unpaid Leave or another allowed type.',
                    'danger'
                )
                return redirect(url_for('apply_leave'))

        # Create leave
        leave = Leave(
            employee_id=employee.id,
            leave_type_id=leave_type_id,
            start_date=start_date,
            end_date=end_date,
            reason=reason,
            status='pending'
        )
        leave.days = (leave.end_date - leave.start_date).days + 1

        db.session.add(leave)

        # 🔔 Notify all HR & Managers (ONLY inside POST)
        hr_users = User.query.filter(User.role.in_(['HR', 'Manager'])).all()
        msg = f"{employee.first_name} {employee.last_name} applied for {leave_type.name} ({leave.start_date} to {leave.end_date})"

        for hr in hr_users:
            create_notification(
                hr,  # or hr.id depending on your helper
                msg,
                url=url_for('leaves', status='pending')  # link to HR leave page
            )

        db.session.commit()
        flash('Leave request submitted successfully!', 'success')
        return redirect(url_for('leaves'))

    # ---------- GET request ----------
    # Show only these leave types in dropdown (now includes Unpaid)
    leave_types = LeaveType.query.filter(
        LeaveType.name.in_([
            'Casual Leave',
            'Sick Leave',
            'Earned Leave',
            'Compensatory Leave',
            'Unpaid Leave'
        ])
    ).order_by(LeaveType.name).all()

    return render_template('apply_leave.html', leave_types=leave_types)



@app.route('/fix-leave-types-2')
def fix_leave_types_2():
    # Ensure core leave types exist
    needed = {
        'Sick Leave': 10,
        'Casual Leave': 12,
        'Earned Leave': 0,
        'Compensatory Leave': 0,
        'Unpaid Leave': 0
    }

    for name, days in needed.items():
        lt = LeaveType.query.filter_by(name=name).first()
        if not lt:
            lt = LeaveType(name=name, days_allowed=days)
            db.session.add(lt)

    db.session.commit()
    return "Leave types ensured."


@app.route('/leaves/<int:id>/approve', methods=['POST'])
@login_required
@role_required('HR', 'Manager')
def approve_leave(id):
    leave = Leave.query.get_or_404(id)
    leave.status = 'approved'
    leave.approved_by = current_user.id
    leave.approved_at = datetime.utcnow()

    # Deduct leave balance
    balance = LeaveBalance.query.filter_by(
        employee_id=leave.employee_id,
        leave_type_id=leave.leave_type_id
    ).first()

    if balance:
        balance.balance_days -= leave.days
        if balance.balance_days < 0:
            balance.balance_days = 0

    # 🔔 Notify employee
    employee = leave.employee
    emp_user = User.query.filter_by(email=employee.email).first()
    if emp_user:
        msg = f"Your {leave.leave_type.name} from {leave.start_date} to {leave.end_date} was APPROVED."
        create_notification(
            emp_user,
            msg,
            url=url_for('my_leaves')
        )

    db.session.commit()
    flash('Leave request approved & balance updated!', 'success')
    return redirect(url_for('leaves'))



@app.route('/leaves/<int:id>/reject', methods=['POST'])
@login_required
@role_required('HR', 'Manager')
def reject_leave(id):
    leave = Leave.query.get_or_404(id)
    leave.status = 'rejected'
    leave.approved_by = current_user.id
    leave.approved_at = datetime.utcnow()

    # 🔔 Notify employee
    employee = leave.employee
    emp_user = User.query.filter_by(email=employee.email).first()
    if emp_user:
        msg = f"Your {leave.leave_type.name} from {leave.start_date} to {leave.end_date} was REJECTED."
        create_notification(
            emp_user,
            msg,
            url=url_for('my_leaves')
        )

    db.session.commit()
    flash('Leave request rejected!', 'warning')
    return redirect(url_for('leaves'))



@app.route('/employees/<int:id>/qr')
@login_required
@role_required('HR', 'Manager')
def employee_qr(id):
    employee = Employee.query.get_or_404(id)

    # 1) Ensure this employee has a QR token
    if not employee.qr_token:
        employee.qr_token = uuid.uuid4().hex
        db.session.commit()

    # 2) Build URL that will be inside QR
    qr_url = url_for('scan_attendance', token=employee.qr_token, _external=True)
    # Example result: http://192.168.0.105:5000/scan-attendance/<token>

    # 3) Generate QR image file
    qr_dir = os.path.join(basedir, 'static', 'qr')
    os.makedirs(qr_dir, exist_ok=True)

    img_path = os.path.join(qr_dir, f"employee_{employee.id}.png")
    img = qrcode.make(qr_url)
    img.save(img_path)

    qr_image_url = url_for('static', filename=f'qr/employee_{employee.id}.png')

    return render_template('employee_qr.html',
                           employee=employee,
                           qr_image_url=qr_image_url,
                           qr_url=qr_url)



@app.route('/attendance/qr/<token>')
def qr_attendance(token):
    # 1) Find employee by QR token
    employee = Employee.query.filter_by(qr_token=token).first_or_404()

    today = date.today()
    now = datetime.now()
    now_str = now.strftime('%I:%M %p')  # "09:30 AM"

    attendance = Attendance.query.filter_by(
        employee_id=employee.id,
        date=today
    ).first()

    # 2) No attendance yet → CHECK-IN
    if not attendance:
        attendance = Attendance(
            employee_id=employee.id,
            date=today,
            status='present',
            check_in=now_str,
            check_out=None,
            hours_worked=0
        )
        db.session.add(attendance)
        db.session.commit()
        message = f"{employee.first_name} checked IN at {now_str}."

    # 3) Has check-in but no check-out → CHECK-OUT
    elif attendance.check_in and not attendance.check_out:
        try:
            check_in_time = datetime.strptime(attendance.check_in, '%I:%M %p').time()
            check_in_dt = datetime.combine(today, check_in_time)
            hours = (now - check_in_dt).total_seconds() / 3600
            attendance.check_out = now_str
            attendance.hours_worked = round(hours, 2)
            db.session.commit()
            message = (f"{employee.first_name} checked OUT at {now_str}. "
                       f"Hours worked: {attendance.hours_worked}")
        except ValueError:
            # if old data in wrong format
            attendance.check_out = now_str
            db.session.commit()
            message = f"{employee.first_name} checked OUT at {now_str}."

    # 4) Already has in + out
    else:
        message = f"Attendance already completed for {employee.first_name} today."

    # Show simple confirmation page on device that scanned
    return render_template(
        'qr_attendance_result.html',
        employee=employee,
        message=message,
        today=today.strftime('%d-%m-%Y'),
        time=now_str
    )


import socket

def get_local_ip():
    """Auto-detect usable LAN IP (not 127.0.0.1)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # No packets actually sent
        ip = s.getsockname()[0]
        s.close()
        return ip
    except:
        return "127.0.0.1"  # fallback

@app.route('/employee/<int:id>/generate-qr')
@login_required
@role_required('HR', 'Manager')
def generate_qr(id):
    employee = Employee.query.get_or_404(id)

    # Create QR token once
    if not employee.qr_token:
        employee.qr_token = uuid.uuid4().hex
        db.session.commit()

    # 🔥 AUTO-DETECTED LAN IP
    wifi_ip = get_local_ip()

    # URL that goes into QR
    scan_url = f"http://{wifi_ip}:5000/scan-attendance/{employee.qr_token}"

    # Save QR
    os.makedirs("static/qr_codes", exist_ok=True)
    filename = f"employee_{employee.id}.png"
    img_path = os.path.join("static/qr_codes", filename)

    img = qrcode.make(scan_url)
    img.save(img_path)

    return render_template(
        "employee_qr.html",
        employee=employee,
        qr_filename=filename,
        scan_url=scan_url
    )




@app.route('/scan-attendance/<token>', methods=['GET'])
def scan_attendance(token):
    # 1) Find employee with this QR token
    employee = Employee.query.filter_by(qr_token=token, status='active').first()
    if not employee:
        return "Invalid or inactive QR code.", 404

    today = date.today()
    now = datetime.now()
    now_str = now.strftime('%I:%M %p')

    # 2) Get today's attendance record (if any)
    record = Attendance.query.filter_by(
        employee_id=employee.id,
        date=today
    ).first()

    # ---------------------- BRANCH 1: FIRST SCAN (CHECK-IN) ----------------------
    if not record or (record.check_in is None and record.check_out is None):
        record = Attendance(
            employee_id=employee.id,
            date=today,
            status='present',
            check_in=now_str,
            check_out=None,
            hours_worked=0
        )
        db.session.add(record)
        db.session.commit()
        action = "Check-in"
        message = f"{action} marked for {employee.first_name} at {now_str}"

    # ---------------------- BRANCH 2: SECOND SCAN (CHECK-OUT) --------------------
    elif record.check_in is not None and record.check_out is None:
        # Only check-out if there is a check-in but no check-out yet
        record.check_out = now_str
        try:
            t_in = datetime.strptime(record.check_in, '%I:%M %p')
            check_in_dt = datetime.combine(today, t_in.time())
            hours = (now - check_in_dt).total_seconds() / 3600
            record.hours_worked = round(hours, 2)
        except Exception:
            # If old wrong format, just set 0 or keep existing
            pass

        db.session.commit()
        action = "Check-out"
        message = f"{action} marked for {employee.first_name} at {now_str}. Hours: {record.hours_worked}"

    # ---------------------- BRANCH 3: ALREADY DONE (3rd scan onwards) --------
    else:
        # Has both check_in and check_out -> don't change anything
        action = "Already-marked"
        message = f"Attendance already completed for {employee.first_name} today."

    return message


@app.route('/reset-today-attendance')
def reset_today_attendance():
    today = date.today()
    Attendance.query.filter_by(date=today).delete()
    db.session.commit()
    return f"Deleted all attendance for {today}"





@app.route('/fix-leave-types')
def fix_leave_types():
    # 1. Sick, Casual, Earned
    def ensure_type(name, days):
        lt = LeaveType.query.filter_by(name=name).first()
        if not lt:
            lt = LeaveType(name=name, days_allowed=days)
            db.session.add(lt)
        else:
            lt.days_allowed = days
        return lt

    ensure_type('Sick Leave', 10)
    ensure_type('Casual Leave', 12)
    ensure_type('Earned Leave', 0)   # carry-over handled by your logic

    # 2. Compensatory Leave (no fixed yearly quota)
    comp = LeaveType.query.filter_by(name='Compensatory Leave').first()
    if not comp:
        comp = LeaveType(name='Compensatory Leave', days_allowed=0)
        db.session.add(comp)

    # 3. Unpaid Leave (no fixed quota, purely tracking)
    unpaid = LeaveType.query.filter_by(name='Unpaid Leave').first()
    if not unpaid:
        unpaid = LeaveType(name='Unpaid Leave', days_allowed=0)
        db.session.add(unpaid)

    db.session.commit()
    return "Leave types ensured: Sick, Casual, Earned, Compensatory, Unpaid."


@app.route('/payroll')
@login_required
@role_required('HR')
def payroll():
    month_filter = request.args.get('month', '')

    query = Payroll.query

    if month_filter:
        filter_date = datetime.strptime(month_filter, '%Y-%m').date()
        query = query.filter(
            db.extract('month', Payroll.month) == filter_date.month,
            db.extract('year', Payroll.month) == filter_date.year
        )

    payroll_records = query.order_by(Payroll.month.desc()).all()

    # 🔹 Maps to send to template
    unpaid_days_map = {}
    total_deductions_map = {}
    net_salary_map = {}

    for p in payroll_records:
        m = p.month

        # unpaid leave days for that month
        unpaid_days = get_unpaid_leave_days_for_month(
            p.employee_id,
            m.year,
            m.month
        )
        per_day_salary = p.basic_salary / 30.0
        unpaid_deduction = round(unpaid_days * per_day_salary, 2)

        # if payroll.deductions already includes unpaid, this will treat
        # the rest as "other" and never go negative
        other_deductions = round(max(0, p.deductions - unpaid_deduction), 2)

        total_deductions = unpaid_deduction + other_deductions
        net_salary_calc = p.gross_salary - total_deductions

        unpaid_days_map[p.id] = unpaid_days
        total_deductions_map[p.id] = total_deductions
        net_salary_map[p.id] = net_salary_calc

    return render_template(
        'payroll.html',
        payroll_records=payroll_records,
        unpaid_days_map=unpaid_days_map,
        total_deductions_map=total_deductions_map,
        net_salary_map=net_salary_map
    )


@app.route('/payroll/generate', methods=['GET', 'POST'])
@login_required
@role_required('HR')
def generate_payroll():
    if request.method == 'POST':
        employee_id = request.form.get('employee_id')
        month_str = request.form.get('month')

        employee = Employee.query.get_or_404(employee_id)
        month_date = datetime.strptime(month_str, '%Y-%m').date()

        existing = Payroll.query.filter_by(employee_id=employee_id).filter(
            db.extract('month', Payroll.month) == month_date.month,
            db.extract('year', Payroll.month) == month_date.year
        ).first()

        if existing:
            flash('Payroll already generated for this employee for the selected month.', 'warning')
            return redirect(url_for('generate_payroll'))

        basic_salary = employee.salary

        # 🔹 unpaid leave days for that month
        unpaid_days = get_unpaid_leave_days_for_month(
            employee.id,
            month_date.year,
            month_date.month
        )

        per_day_salary = basic_salary / 30.0
        unpaid_deduction = unpaid_days * per_day_salary

        allowances = float(request.form.get('allowances', 0))
        manual_deductions = float(request.form.get('deductions', 0))
        bonus = float(request.form.get('bonus', 0))

        # 🔹 store total deduction (unpaid + manual)
        total_deductions = unpaid_deduction + manual_deductions

        gross_salary = basic_salary + allowances + bonus
        net_salary = gross_salary - total_deductions

        payroll = Payroll(
            employee_id=employee_id,
            month=month_date,
            basic_salary=basic_salary,
            allowances=allowances,
            deductions=total_deductions,
            bonus=bonus,
            gross_salary=gross_salary,
            net_salary=net_salary
        )

        db.session.add(payroll)
        db.session.commit()

        flash(
            f'Payroll generated! Unpaid leaves this month: {unpaid_days} day(s), '
            f'auto deduction ₹{unpaid_deduction:.2f} (included in total deductions).',
            'success'
        )
        return redirect(url_for('payroll'))

    employees_list = Employee.query.filter_by(status='active').all()
    return render_template('generate_payroll.html', employees=employees_list)


@app.route('/payroll/<int:id>/payslip')
@login_required
def view_payslip(id):
    payroll = Payroll.query.get_or_404(id)

    # permission check
    if current_user.role not in ['HR', 'Manager']:
        employee = Employee.query.filter_by(email=current_user.email).first()
        if not employee or payroll.employee_id != employee.id:
            flash('You do not have permission to view this payslip.', 'danger')
            return redirect(url_for('dashboard'))

    # 🔹 Unpaid leave details for payslip month
    month_date = payroll.month
    unpaid_days = get_unpaid_leave_days_for_month(
        payroll.employee_id,
        month_date.year,
        month_date.month
    )

    per_day_salary = payroll.basic_salary / 30.0
    unpaid_deduction = round(unpaid_days * per_day_salary, 2)

    # Remaining deductions (PF, tax, etc.)
    other_deductions = round(
        max(0, payroll.deductions - unpaid_deduction), 2
    )

    return render_template(
        'payslip.html',
        payroll=payroll,
        unpaid_days=unpaid_days,
        unpaid_deduction=unpaid_deduction,
        other_deductions=other_deductions,
        per_day_salary=per_day_salary
    )

@app.route('/reports')
@login_required
@role_required('HR', 'Manager')
def reports():
    return render_template('reports.html')

@app.route('/reports/attendance', methods=['GET'])
@login_required
@role_required('HR', 'Manager')
def attendance_report():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    export = request.args.get('export', '')
    
    if start_date and end_date:
        start = datetime.strptime(start_date, '%Y-%m-%d').date()
        end = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        records = Attendance.query.filter(
            Attendance.date >= start,
            Attendance.date <= end
        ).all()
        
        if export == 'csv':
            si = StringIO()
            writer = csv.writer(si)
            writer.writerow(['Employee', 'Date', 'Status', 'Check In', 'Check Out', 'Hours Worked'])
            
            for record in records:
                writer.writerow([
                    f"{record.employee.first_name} {record.employee.last_name}",
                    record.date.strftime('%Y-%m-%d'),
                    record.status,
                    record.check_in or '',
                    record.check_out or '',
                    record.hours_worked
                ])
            
            output = si.getvalue()
            
            from flask import Response
            return Response(
                output,
                mimetype="text/csv",
                headers={"Content-disposition": "attachment; filename=attendance_report.csv"}
            )
        
        return render_template('attendance_report.html', records=records, start_date=start_date, end_date=end_date)
    
    return render_template('attendance_report.html', records=[], start_date='', end_date='')

@app.route('/reports/leave', methods=['GET'])
@login_required
@role_required('HR', 'Manager')
def leave_report():
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    export = request.args.get('export', '')
    
    if start_date and end_date:
        start = datetime.strptime(start_date, '%Y-%m-%d').date()
        end = datetime.strptime(end_date, '%Y-%m-%d').date()
        
        records = Leave.query.filter(
            Leave.start_date >= start,
            Leave.end_date <= end
        ).all()
        
        if export == 'csv':
            si = StringIO()
            writer = csv.writer(si)
            writer.writerow(['Employee', 'Leave Type', 'Start Date', 'End Date', 'Days', 'Status', 'Reason'])
            
            for record in records:
                writer.writerow([
                    f"{record.employee.first_name} {record.employee.last_name}",
                    record.leave_type.name,
                    record.start_date.strftime('%Y-%m-%d'),
                    record.end_date.strftime('%Y-%m-%d'),
                    record.days,
                    record.status,
                    record.reason
                ])
            
            output = si.getvalue()
            
            from flask import Response
            return Response(
                output,
                mimetype="text/csv",
                headers={"Content-disposition": "attachment; filename=leave_report.csv"}
            )
        
        return render_template('leave_report.html', records=records, start_date=start_date, end_date=end_date)
    
    return render_template('leave_report.html', records=[], start_date='', end_date='')

@app.route('/debug-holidays')
def debug_holidays():
    holidays = Holiday.query.order_by(Holiday.date.asc()).all()
    if not holidays:
        return "No holidays in DB"

    lines = []
    for h in holidays:
        lines.append(f"{h.id} – {h.name} – {h.date}")
    return "<br>".join(lines)


@app.route('/seed-holidays')
@login_required
@role_required('HR')
def seed_holidays():
    """Insert standard India + Karnataka holidays for this year & next year."""
    today = date.today()
    years = [today.year, today.year + 1]

    # 👇 You can edit this list based on your company policy
    static_holidays = [
        ("New Year",            1,  1),
        ("Makara Sankranti",    1, 15),
        ("Republic Day",        1, 26),
        ("May Day",             5,  1),
        ("Independence Day",    8, 15),
        ("Gandhi Jayanti",     10,  2),
        ("Kannada Rajyotsava", 11,  1),
        ("Christmas",          12, 25),
    ]

    created = 0

    for year in years:
        for name, month, day in static_holidays:
            dt = date(year, month, day)
            exists = Holiday.query.filter_by(name=name, date=dt).first()
            if not exists:
                db.session.add(Holiday(name=name, date=dt))
                created += 1

    if created > 0:
        db.session.commit()
        msg = f"Seeded {created} holidays for years {years[0]} and {years[1]}."
    else:
        msg = "All holidays for this year and next year already exist."

    return msg


@app.route('/reports/payroll', methods=['GET'])
@login_required
@role_required('HR')
def payroll_report():
    month = request.args.get('month')
    export = request.args.get('export', '')
    
    if month:
        month_date = datetime.strptime(month, '%Y-%m').date()
        
        records = Payroll.query.filter(
            db.extract('month', Payroll.month) == month_date.month,
            db.extract('year', Payroll.month) == month_date.year
        ).all()

        # ---- Recalculate unpaid-based deductions & net salary ----
        unpaid_days_map = {}
        total_deductions_map = {}
        net_salary_map = {}

        for r in records:
            m = r.month
            unpaid_days = get_unpaid_leave_days_for_month(
                r.employee_id,
                m.year,
                m.month
            )
            per_day_salary = r.basic_salary / 30.0
            unpaid_deduction = round(unpaid_days * per_day_salary, 2)
            other_deductions = round(max(0, r.deductions - unpaid_deduction), 2)
            total_deductions = unpaid_deduction + other_deductions
            net_salary_calc = r.gross_salary - total_deductions

            unpaid_days_map[r.id] = unpaid_days
            total_deductions_map[r.id] = total_deductions
            net_salary_map[r.id] = net_salary_calc

        # ---- Totals for bottom row ----
        total_basic = sum(r.basic_salary for r in records)
        total_allowances = sum(r.allowances for r in records)
        total_bonus = sum(r.bonus for r in records)
        total_gross = sum(r.gross_salary for r in records)
        total_deductions = sum(total_deductions_map[r.id] for r in records)
        total_net = sum(net_salary_map[r.id] for r in records)

        # ---- CSV export using recalculated values ----
        if export == 'csv':
            si = StringIO()
            writer = csv.writer(si)
            writer.writerow([
                'Employee', 'Department', 'Basic Salary',
                'Allowances', 'Deductions', 'Bonus',
                'Gross Salary', 'Net Salary'
            ])
            
            for r in records:
                writer.writerow([
                    f"{r.employee.first_name} {r.employee.last_name}",
                    r.employee.department.name if r.employee.department else '',
                    f"{r.basic_salary:.2f}",
                    f"{r.allowances:.2f}",
                    f"{total_deductions_map[r.id]:.2f}",
                    f"{r.bonus:.2f}",
                    f"{r.gross_salary:.2f}",
                    f"{net_salary_map[r.id]:.2f}",
                ])
            
            output = si.getvalue()
            return Response(
                output,
                mimetype="text/csv",
                headers={"Content-disposition": "attachment; filename=payroll_report.csv"}
            )
        
        return render_template(
            'payroll_report.html',
            records=records,
            month=month,
            unpaid_days_map=unpaid_days_map,
            total_deductions_map=total_deductions_map,
            net_salary_map=net_salary_map,
            total_basic=total_basic,
            total_allowances=total_allowances,
            total_bonus=total_bonus,
            total_gross=total_gross,
            total_deductions=total_deductions,
            total_net=total_net,
        )
    
    # No month selected yet
    return render_template(
        'payroll_report.html',
        records=[],
        month='',
        unpaid_days_map={},
        total_deductions_map={},
        net_salary_map={},
        total_basic=0,
        total_allowances=0,
        total_bonus=0,
        total_gross=0,
        total_deductions=0,
        total_net=0,
    )


@app.route('/employee/dashboard')
@login_required
def employee_dashboard():
    if current_user.role != 'Employee':
        return redirect(url_for('dashboard'))
    
    employee = Employee.query.filter_by(email=current_user.email).first()
    if not employee:
        flash('Employee profile not found. Please contact HR.', 'danger')
        return redirect(url_for('logout'))
    
    today = date.today()
    
    total_attendance = Attendance.query.filter_by(employee_id=employee.id).count()
    
    present_days = Attendance.query.filter_by(
        employee_id=employee.id, 
        status='present'
    ).count()
    
    pending_leaves = Leave.query.filter_by(
        employee_id=employee.id,
        status='pending'
    ).count()
    
    total_payslips = Payroll.query.filter_by(employee_id=employee.id).count()
    
    recent_attendance = Attendance.query.filter_by(
        employee_id=employee.id
    ).order_by(Attendance.date.desc()).limit(5).all()
    
    recent_leaves = Leave.query.filter_by(
        employee_id=employee.id
    ).order_by(Leave.created_at.desc()).limit(5).all()

    # ✅ Upcoming holidays ONLY for the current year
    upcoming_holidays = Holiday.query.filter(
        Holiday.date >= today,
        db.extract('year', Holiday.date) == today.year
    ).order_by(Holiday.date.asc()).limit(6).all()

    
    return render_template(
        'employee_dashboard.html',
        employee=employee,
        total_attendance=total_attendance,
        present_days=present_days,
        pending_leaves=pending_leaves,
        total_payslips=total_payslips,
        recent_attendance=recent_attendance,
        recent_leaves=recent_leaves,
        upcoming_holidays=upcoming_holidays,
        today=today
    )

@app.route('/employee/profile')
@login_required
def my_profile():
    if current_user.role != 'Employee':
        return redirect(url_for('dashboard'))
    
    employee = Employee.query.filter_by(email=current_user.email).first()
    if not employee:
        flash('Employee profile not found. Please contact HR.', 'danger')
        return redirect(url_for('logout'))
    
    return render_template('my_profile.html', employee=employee)

@app.route('/employee/attendance')
@login_required
def my_attendance():
    if current_user.role != 'Employee':
        return redirect(url_for('dashboard'))
    
    employee = Employee.query.filter_by(email=current_user.email).first()
    if not employee:
        flash('Employee profile not found. Please contact HR.', 'danger')
        return redirect(url_for('logout'))
    
    attendance_records = Attendance.query.filter_by(
        employee_id=employee.id
    ).order_by(Attendance.date.desc()).all()
    
    return render_template('my_attendance.html', 
                         employee=employee,
                         attendance_records=attendance_records)

@app.route('/employee/leaves')
@login_required
def my_leaves():
    if current_user.role != 'Employee':
        return redirect(url_for('dashboard'))

    employee = Employee.query.filter_by(email=current_user.email).first()
    if not employee:
        flash('Employee profile not found. Please contact HR.', 'danger')
        return redirect(url_for('logout'))

    leave_records = Leave.query.filter_by(
        employee_id=employee.id
    ).order_by(Leave.created_at.desc()).all()

    leave_types = LeaveType.query.filter(
    LeaveType.name.in_([
        'Sick Leave',
        'Casual Leave',
        'Earned Leave',
        'Compensatory Leave',
        'Unpaid Leave'
    ])
).all()


    today = date.today()
    year = today.year
    month = today.month

    # ✅ Only these are 1 PAID day each per month
    per_month_limit_names = {
        'Sick Leave': 1,
        'Casual Leave': 1,
    }

    monthly_allowed = {}
    monthly_used = {}
    monthly_remaining = {}

    for lt in leave_types:
        allowed = per_month_limit_names.get(lt.name)  # None for Earned/Comp/Unpaid
        monthly_allowed[lt.id] = allowed

        used_days = 0
        for lr in leave_records:
            if (
                lr.leave_type_id == lt.id
                and lr.status in ('approved', 'pending')
                and lr.start_date.year == year
                and lr.start_date.month == month
            ):
                used_days += lr.days or 0

        monthly_used[lt.id] = used_days
        if allowed is not None:
            monthly_remaining[lt.id] = max(0, allowed - used_days)
        else:
            monthly_remaining[lt.id] = None

    earned_used_total = sum(
        (lr.days or 0)
        for lr in leave_records
        if lr.leave_type and lr.leave_type.name == 'Earned Leave'
           and lr.status in ('approved', 'pending')
    )

    unpaid_used_total = sum(
        (lr.days or 0)
        for lr in leave_records
        if lr.leave_type and lr.leave_type.name == 'Unpaid Leave'
           and lr.status in ('approved', 'pending')
    )

    comp_used_total = sum(
        (lr.days or 0)
        for lr in leave_records
        if lr.leave_type and lr.leave_type.name == 'Compensatory Leave'
           and lr.status in ('approved', 'pending')
    )

    return render_template(
        'my_leaves.html',
        employee=employee,
        leave_records=leave_records,
        leave_types=leave_types,
        monthly_allowed=monthly_allowed,
        monthly_used=monthly_used,
        monthly_remaining=monthly_remaining,
        earned_used_total=earned_used_total,
        unpaid_used_total=unpaid_used_total,
        comp_used_total=comp_used_total
    )

@app.route('/employee/change-password', methods=['GET', 'POST'])
@login_required
def change_password():
    if current_user.role != 'Employee':
        return redirect(url_for('dashboard'))

    user = User.query.filter_by(email=current_user.email).first()

    if request.method == 'POST':
        new_password = request.form.get('new_password')
        confirm_password = request.form.get('confirm_password')

        if new_password != confirm_password:
            flash("Passwords do not match!", "danger")
            return redirect(url_for('change_password'))

        if len(new_password) < 4:
            flash("Password must be at least 4 characters.", "danger")
            return redirect(url_for('change_password'))

        # Update password
        user.password = generate_password_hash(new_password)
        db.session.commit()

        flash("Password updated successfully!", "success")
        return redirect(url_for('my_profile'))

    return render_template('change_password.html')

@app.route('/notifications/read/<int:notif_id>', methods=['POST'])
@login_required
def mark_notification_read(notif_id):
    n = Notification.query.filter_by(id=notif_id, user_id=current_user.id).first_or_404()
    n.is_read = True
    db.session.commit()

    # go to target url if present, else back to correct dashboard
    target = n.url or (url_for('employee_dashboard') if current_user.role == 'Employee'
                       else url_for('dashboard'))
    return redirect(target)

def get_unpaid_leave_days_for_month(employee_id, year, month):
    """
    Returns how many UNPAID leave days this employee has in the given month.
    Handles leaves that cross month boundaries.
    """
    unpaid_type = LeaveType.query.filter_by(name='Unpaid Leave').first()
    if not unpaid_type:
        return 0

    month_start = date(year, month, 1)
    last_day = monthrange(year, month)[1]
    month_end = date(year, month, last_day)

    # All unpaid leaves that overlap with this month
    leaves = Leave.query.filter(
        Leave.employee_id == employee_id,
        Leave.leave_type_id == unpaid_type.id,
        Leave.status == 'approved',
        Leave.start_date <= month_end,
        Leave.end_date >= month_start
    ).all()

    total_days = 0
    for leave in leaves:
        # Only the overlapping part should count
        start = max(leave.start_date, month_start)
        end = min(leave.end_date, month_end)
        total_days += (end - start).days + 1

    return total_days



@app.context_processor
def inject_notifications():
    if current_user.is_authenticated:
        # All notifications for this user, latest first
        notifications = Notification.query.filter_by(
            user_id=current_user.id
        ).order_by(Notification.created_at.desc()).all()

        # Count unread
        unread_count = sum(1 for n in notifications if not n.is_read)

        return dict(
            header_notifications=notifications,
            header_unread_count=unread_count
        )
    return dict(header_notifications=[], header_unread_count=0)



@app.route('/employee/payslips')
@login_required
def my_payslips():
    if current_user.role != 'Employee':
        return redirect(url_for('dashboard'))
    
    employee = Employee.query.filter_by(email=current_user.email).first()
    if not employee:
        flash('Employee profile not found. Please contact HR.', 'danger')
        return redirect(url_for('logout'))
    
    payslips = Payroll.query.filter_by(
        employee_id=employee.id
    ).order_by(Payroll.month.desc()).all()

    # 🔹 Recalculate unpaid days, total deductions, and net salary
    unpaid_days_map = {}
    total_deductions_map = {}
    net_salary_map = {}

    for p in payslips:
        m = p.month
        unpaid_days = get_unpaid_leave_days_for_month(
            p.employee_id,
            m.year,
            m.month
        )
        per_day_salary = p.basic_salary / 30.0
        unpaid_deduction = round(unpaid_days * per_day_salary, 2)

        other_deductions = round(max(0, p.deductions - unpaid_deduction), 2)
        total_deductions = unpaid_deduction + other_deductions
        net_salary_calc = p.gross_salary - total_deductions

        unpaid_days_map[p.id] = unpaid_days
        total_deductions_map[p.id] = total_deductions
        net_salary_map[p.id] = net_salary_calc
    
    return render_template(
        'my_payslips.html',
        employee=employee,
        payslips=payslips,
        unpaid_days_map=unpaid_days_map,
        total_deductions_map=total_deductions_map,
        net_salary_map=net_salary_map
    )


@app.route('/init-db')
def init_db():
    with app.app_context():
        db.create_all()
        
        if not Department.query.first():
            departments = [
                Department(name='IT', description='Information Technology'),
                Department(name='HR', description='Human Resources'),
                Department(name='Finance', description='Finance Department'),
                Department(name='Marketing', description='Marketing Department'),
                Department(name='Sales', description='Sales Department')
            ]
            db.session.add_all(departments)
            db.session.commit()
        
        if not LeaveType.query.first():
            leave_types = [
                LeaveType(name='Sick Leave', days_allowed=10),
                LeaveType(name='Casual Leave', days_allowed=12),
                LeaveType(name='Paid Leave', days_allowed=15),
                LeaveType(name='Maternity Leave', days_allowed=90),
                LeaveType(name='Paternity Leave', days_allowed=10)
            ]
            db.session.add_all(leave_types)
            db.session.commit()
        
        if not User.query.first():
            hr_user = User(
                username='admin',
                email='admin@hrms.com',
                password=generate_password_hash('admin123'),
                role='HR'
            )
            db.session.add(hr_user)
            db.session.commit()
        
        return 'Database initialized successfully! Default login: admin@hrms.com / admin123'

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)