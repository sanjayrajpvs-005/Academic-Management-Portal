import os
from flask import Flask, render_template, redirect, url_for, flash, request
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash
from datetime import datetime

from models import db, User, Event, Registration

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///events.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# --- Routes ---

@app.route('/')
def index():
    events = Event.query.order_by(Event.date).all()
    return render_template('index.html', events=events)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            flash('Logged in successfully.', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        role = request.form.get('role', 'student') # 'student' or 'admin'
        
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email address already exists.', 'danger')
            return redirect(url_for('register'))
            
        new_user = User(username=username, email=email, role=role)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful. Please log in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'admin':
        # Admin dashboard: shows events created by this admin
        events = Event.query.filter_by(created_by=current_user.id).order_by(Event.date).all()
        return render_template('dashboard.html', events=events)
    else:
        # Student dashboard: shows registered events
        registrations = Registration.query.filter_by(user_id=current_user.id).all()
        return render_template('dashboard.html', registrations=registrations)

@app.route('/event/create', methods=['GET', 'POST'])
@login_required
def event_create():
    if current_user.role != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        date_str = request.form.get('date') # Format: YYYY-MM-DDTHH:MM
        location = request.form.get('location')
        capacity = request.form.get('capacity', type=int)
        
        try:
            date_obj = datetime.strptime(date_str, '%Y-%m-%dT%H:%M')
        except ValueError:
            flash('Invalid date format.', 'danger')
            return redirect(url_for('event_create'))
            
        new_event = Event(
            title=title, 
            description=description, 
            date=date_obj,
            location=location,
            capacity=capacity,
            created_by=current_user.id
        )
        db.session.add(new_event)
        db.session.commit()
        flash('Event created successfully!', 'success')
        return redirect(url_for('dashboard'))
        
    return render_template('event_create.html')

@app.route('/event/<int:id>')
def event_details(id):
    event = Event.query.get_or_404(id)
    registration = None
    if current_user.is_authenticated:
        registration = Registration.query.filter_by(user_id=current_user.id, event_id=id).first()
    return render_template('event_details.html', event=event, registration=registration)

@app.route('/event/<int:id>/register', methods=['POST'])
@login_required
def event_register(id):
    event = Event.query.get_or_404(id)
    if current_user.role == 'admin':
        flash('Admins cannot register for events.', 'warning')
        return redirect(url_for('event_details', id=id))
        
    existing_reg = Registration.query.filter_by(user_id=current_user.id, event_id=id).first()
    if existing_reg:
        flash('Already registered.', 'info')
        return redirect(url_for('event_details', id=id))
        
    if event.attendees.count() >= event.capacity:
        flash('Event is full.', 'danger')
        return redirect(url_for('event_details', id=id))
        
    new_reg = Registration(user_id=current_user.id, event_id=id)
    db.session.add(new_reg)
    db.session.commit()
    flash('Successfully registered for the event!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/event/<int:id>/cancel', methods=['POST'])
@login_required
def event_cancel(id):
    reg = Registration.query.filter_by(user_id=current_user.id, event_id=id).first()
    if reg:
        db.session.delete(reg)
        db.session.commit()
        flash('Registration cancelled successfully.', 'success')
    else:
        flash('Registration not found.', 'danger')
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
