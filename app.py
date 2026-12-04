
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import (
    LoginManager,
    UserMixin,
    login_user,
    login_required,
    logout_user,
    current_user
)
from werkzeug.security import generate_password_hash, check_password_hash

from database import db, User, Job, Application

# --------------------------------
# Flask Configuration
# --------------------------------

app = Flask(__name__)

app.config['SECRET_KEY'] = 'job-portal-secret-key-change-later'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///job_portal.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


# --------------------------------
# User Authentication
# --------------------------------

class LoginUser(UserMixin):

    def __init__(self, user):
        self.id = str(user.id)
        self.user = user

    @property
    def role(self):
        return self.user.role


@login_manager.user_loader
def load_user(user_id):

    user = db.session.get(User, int(user_id))

    if user:
        return LoginUser(user)

    return None


# --------------------------------
# Home Page
# --------------------------------

@app.route('/')
def home():

    location = request.args.get('location', '').strip()
    category = request.args.get('category', '').strip()
    company = request.args.get('company', '').strip()

    query = Job.query

    if location:
        query = query.filter(
            Job.location.ilike(f'%{location}%')
        )

    if category:
        query = query.filter(
            Job.category.ilike(f'%{category}%')
        )

    if company:
        query = query.filter(
            Job.company.ilike(f'%{company}%')
        )

    jobs = query.order_by(Job.id.desc()).all()

    return render_template(
        'index.html',
        jobs=jobs
    )


# --------------------------------
# Registration
# --------------------------------

@app.route('/register', methods=['GET', 'POST'])
def register():

    if request.method == 'POST':

        name = request.form['name'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        role = request.form['role']

        if not name or not email or not password:
            flash('Please fill all required fields.')
            return redirect(url_for('register'))

        if len(password) < 8:
            flash('Password must contain at least 8 characters.')
            return redirect(url_for('register'))

        if role not in ['seeker', 'employer']:
            flash('Please select a valid account type.')
            return redirect(url_for('register'))

        existing_user = User.query.filter_by(
            email=email
        ).first()

        if existing_user:
            flash('Email already registered.')
            return redirect(url_for('register'))

        user = User(
            name=name,
            email=email,
            password=generate_password_hash(password),
            role=role
        )

        db.session.add(user)
        db.session.commit()

        flash('Registration successful! Please login.')

        return redirect(url_for('login'))

    return render_template('register.html')


# --------------------------------
# Login
# --------------------------------

@app.route('/login', methods=['GET', 'POST'])
def login():

    if request.method == 'POST':

        email = request.form['email'].strip().lower()
        password = request.form['password']

        user = User.query.filter_by(
            email=email
        ).first()

        if user and check_password_hash(
            user.password, password
        ):

            login_user(LoginUser(user))

            flash('Login successful!')

            if user.role == 'employer':
                return redirect(
                    url_for('employer_dashboard')
                )

            elif user.role == 'admin':
                return redirect(
                    url_for('admin_dashboard')
                )

            return redirect(
                url_for('seeker_dashboard')
            )

        flash('Invalid email or password.')

    return render_template('login.html')


# --------------------------------
# Job Seeker Dashboard
# --------------------------------

@app.route('/seeker-dashboard')
@login_required
def seeker_dashboard():

    if current_user.role != 'seeker':
        return 'Access denied.', 403

    location = request.args.get(
        'location', ''
    ).strip()

    category = request.args.get(
        'category', ''
    ).strip()

    query = Job.query

    if location:
        query = query.filter(
            Job.location.ilike(f'%{location}%')
        )

    if category:
        query = query.filter(
            Job.category.ilike(f'%{category}%')
        )

    jobs = query.order_by(
        Job.id.desc()
    ).all()

    return render_template(
        'seeker_dashboard.html',
        jobs=jobs
    )


# --------------------------------
# Job Details
# --------------------------------

@app.route('/job/<int:job_id>')
def job_details(job_id):

    job = db.get_or_404(Job, job_id)

    return render_template(
        'job_details.html',
        job=job
    )


# --------------------------------
# Post Job
# --------------------------------

@app.route('/post-job', methods=['GET', 'POST'])
@login_required
def post_job():

    if current_user.role != 'employer':
        return 'Access denied.', 403

    if request.method == 'POST':

        job = Job(
            title=request.form['title'].strip(),
            description=request.form['description'].strip(),
            salary=request.form.get('salary', '').strip(),
            location=request.form['location'].strip(),
            category=request.form['category'].strip(),
            company=request.form['company'].strip(),
            employer_id=int(current_user.id)
        )

        db.session.add(job)
        db.session.commit()

        flash('Job posted successfully!')

        return redirect(
            url_for('employer_dashboard')
        )

    return render_template('post_job.html')


# --------------------------------
# Apply For Job
# --------------------------------

@app.route('/apply/<int:job_id>', methods=['POST'])
@login_required
def apply_job(job_id):

    if current_user.role != 'seeker':
        return 'Only job seekers can apply.', 403

    job = db.get_or_404(Job, job_id)

    existing_application = Application.query.filter_by(
        job_id=job.id,
        user_id=int(current_user.id)
    ).first()

    if existing_application:

        flash('You have already applied for this job.')

    else:

        application = Application(
            job_id=job.id,
            user_id=int(current_user.id)
        )

        db.session.add(application)
        db.session.commit()

        flash('Application submitted successfully!')

    return redirect(
        url_for('job_details', job_id=job.id)
    )


# --------------------------------
# Employer Dashboard
# --------------------------------

@app.route('/employer-dashboard')
@login_required
def employer_dashboard():

    if current_user.role != 'employer':
        return 'Access denied.', 403

    jobs = Job.query.filter_by(
        employer_id=int(current_user.id)
    ).order_by(Job.id.desc()).all()

    return render_template(
        'employer_dashboard.html',
        jobs=jobs
    )


# --------------------------------
# Admin Dashboard
# --------------------------------

@app.route('/admin-dashboard')
@login_required
def admin_dashboard():

    if current_user.role != 'admin':
        return 'Access denied.', 403

    users = User.query.all()
    jobs = Job.query.all()

    return render_template(
        'admin_dashboard.html',
        users=users,
        jobs=jobs
    )


# My Applications
@app.route('/my-applications')
@login_required
def my_applications():

    if current_user.role != 'seeker':
        return 'Access denied.', 403

    applications = Application.query.filter_by(
        user_id=int(current_user.id)
    ).all()

    return render_template(
        'application.html',
        applications=applications
    )


# General Dashboard
@app.route('/dashboard')
@login_required
def dashboard():

    return render_template('dashboard.html')



# --------------------------------
# Logout
# --------------------------------

@app.route('/logout')
@login_required
def logout():

    logout_user()

    flash('You have logged out successfully.')

    return redirect(
        url_for('home')
    )

@app.route('/check-jobs')
def check_jobs():
    jobs = Job.query.all()

    return '<br>'.join([
        f'{job.title} | {job.company} | {job.location} | {job.category}'
        for job in jobs
    ]) or 'No jobs found in database'


# --------------------------------
# Run Application
# --------------------------------

__name__ == '__main__'

with app.app_context():
        db.create_all()

app.run(debug=True)
