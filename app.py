from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import click
from flask import g, current_app
from flask.cli import with_appcontext

app = Flask(__name__)
app.secret_key = 'your_secret_key'  # Replace with strong secret key

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

def get_db_connection():
    if 'db' not in g:
        g.db = sqlite3.connect('database.db')
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    db = get_db_connection()
    with current_app.open_resource('schema.sql') as f:
        db.executescript(f.read().decode('utf8'))

@click.command('init-db')
@with_appcontext
def init_db_command():
    """Clear existing data and create new tables."""
    init_db()
    click.echo('Initialized the database.')

app.cli.add_command(init_db_command)

# User class
class User(UserMixin):
    def __init__(self, id_, email, suc_number, password_hash):
        self.id = id_
        self.email = email
        self.suc_number = suc_number
        self.password_hash = password_hash

    def verify_password(self, password):
        return check_password_hash(self.password_hash, password)

@login_manager.user_loader
def load_user(user_id):
    conn = get_db_connection()
    user = conn.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    if user:
        return User(user['id'], user['email'], user['suc_number'], user['password'])
    return None

@app.route('/')
def home():
    return redirect(url_for('students_page'))

# --------------------------------
# Students Management

@app.route('/students_page')
@login_required
def students_page():
    conn = get_db_connection()
    students = conn.execute('SELECT * FROM students').fetchall()
    return render_template('index.html', students=students)

@app.route('/add_student', methods=['GET', 'POST'])
@login_required
def add_student_form():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        if not name or not email:
            flash('Name and email are required!')
            return redirect(url_for('add_student_form'))
        try:
            conn = get_db_connection()
            conn.execute('INSERT INTO students (name, email) VALUES (?, ?)', (name, email))
            conn.commit()
            flash('Student added successfully!')
            return redirect(url_for('students_page'))
        except sqlite3.IntegrityError:
            flash('Email already exists.')
            return redirect(url_for('add_student_form'))
    return render_template('add_student.html')

# --------------------------------
# Teachers CRUD

@app.route('/teachers_page')
@login_required
def teachers_page():
    conn = get_db_connection()
    teachers = conn.execute('SELECT * FROM teachers').fetchall()
    return render_template('teachers.html', teachers=teachers)

@app.route('/add_teacher', methods=['GET', 'POST'])
@login_required
def add_teacher():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        conn = get_db_connection()
        conn.execute('INSERT INTO teachers (name, email, phone) VALUES (?, ?, ?)', (name, email, phone))
        conn.commit()
        flash("Teacher added successfully!")
        return redirect(url_for('teachers_page'))
    return render_template('add_teacher.html')

@app.route('/edit_teacher/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_teacher(id):
    conn = get_db_connection()
    teacher = conn.execute('SELECT * FROM teachers WHERE id = ?', (id,)).fetchone()
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        phone = request.form.get('phone')
        conn.execute('UPDATE teachers SET name = ?, email = ?, phone = ? WHERE id = ?',
                     (name, email, phone, id))
        conn.commit()
        flash('Teacher updated successfully!')
        return redirect(url_for('teachers_page'))
    return render_template('edit_teacher.html', teacher=teacher)

@app.route('/delete_teacher/<int:id>', methods=['POST'])
@login_required
def delete_teacher(id):
    conn = get_db_connection()
    conn.execute('DELETE FROM teachers WHERE id = ?', (id,))
    conn.commit()
    flash('Teacher deleted successfully!')
    return redirect(url_for('teachers_page'))

# --------------------------------
# User Authentication

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('students_page'))
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        suc_number = request.form['suc_number']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE email = ? AND suc_number = ?', (email, suc_number)).fetchone()
        if user and check_password_hash(user['password'], password):
            user_obj = User(user['id'], user['email'], user['suc_number'], user['password'])
            login_user(user_obj)
            return redirect(url_for('students_page'))
        flash('Invalid email, suc number, or password.')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.')
    return redirect(url_for('login'))

@app.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    if request.method == 'POST':
        current_password = request.form['current_password']
        new_password = request.form['new_password']
        if current_user.verify_password(current_password):
            conn = get_db_connection()
            hashed_pw = generate_password_hash(new_password)
            conn.execute('UPDATE users SET password = ? WHERE id = ?', (hashed_pw, current_user.id))
            conn.commit()
            flash('Password updated!')
            return redirect(url_for('students_page'))
        else:
            flash('Incorrect current password')
    return render_template('change_password.html')

# --------------------------------
# 404 Error Handler

@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404

if __name__ == '__main__':
    app.run(debug=false)
