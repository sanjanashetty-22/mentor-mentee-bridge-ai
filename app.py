from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, abort
import sqlite3, os
from pathlib import Path
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-only-change-this-secret')
DB = Path(__file__).with_name('mentorbridge.db')

def connect():
    db=sqlite3.connect(DB); db.row_factory=sqlite3.Row; db.execute('PRAGMA foreign_keys=ON'); return db

def init_db():
    with connect() as db:
        db.executescript('''
        CREATE TABLE IF NOT EXISTS alumni(id INTEGER PRIMARY KEY AUTOINCREMENT, full_name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, graduation_year TEXT DEFAULT '', branch TEXT DEFAULT '', company TEXT DEFAULT '', job_role TEXT DEFAULT '', skills TEXT DEFAULT '', experience TEXT DEFAULT '', bio TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS mentorship_requests(id INTEGER PRIMARY KEY AUTOINCREMENT, alumni_id INTEGER NOT NULL, student_name TEXT NOT NULL, student_email TEXT NOT NULL, topic TEXT DEFAULT '', message TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'Pending', created_at TEXT NOT NULL, FOREIGN KEY(alumni_id) REFERENCES alumni(id));
        CREATE TABLE IF NOT EXISTS mentees(id INTEGER PRIMARY KEY AUTOINCREMENT, alumni_id INTEGER NOT NULL, student_name TEXT NOT NULL, student_email TEXT NOT NULL, topic TEXT DEFAULT '', request_id INTEGER, created_at TEXT NOT NULL, UNIQUE(alumni_id,student_email), FOREIGN KEY(alumni_id) REFERENCES alumni(id), FOREIGN KEY(request_id) REFERENCES mentorship_requests(id));
        CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY AUTOINCREMENT, alumni_id INTEGER NOT NULL, mentee_id INTEGER NOT NULL, title TEXT NOT NULL, session_at TEXT NOT NULL, mode TEXT DEFAULT 'Online', notes TEXT DEFAULT '', status TEXT NOT NULL DEFAULT 'Upcoming', FOREIGN KEY(alumni_id) REFERENCES alumni(id), FOREIGN KEY(mentee_id) REFERENCES mentees(id));
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, alumni_id INTEGER NOT NULL, mentee_id INTEGER NOT NULL, sender TEXT NOT NULL, body TEXT NOT NULL, sent_at TEXT NOT NULL, FOREIGN KEY(alumni_id) REFERENCES alumni(id), FOREIGN KEY(mentee_id) REFERENCES mentees(id));
        ''')

def current_alumni():
    if not session.get('alumni_id'): return None
    with connect() as db: return db.execute('SELECT * FROM alumni WHERE id=?',(session['alumni_id'],)).fetchone()

def login_required(fn):
    from functools import wraps
    @wraps(fn)
    def wrapped(*args,**kwargs):
        if not current_alumni(): return redirect(url_for('login'))
        return fn(*args,**kwargs)
    return wrapped

@app.route('/')
def home(): return redirect(url_for('dashboard') if current_alumni() else url_for('login'))

@app.route('/register',methods=['GET','POST'])
def register():
    if request.method=='POST':
        name=request.form.get('full_name','').strip(); email=request.form.get('email','').strip().lower(); password=request.form.get('password','')
        if not name or '@' not in email or len(password)<8: flash('Enter your name, a valid email and a password of at least 8 characters.','error')
        else:
            try:
                with connect() as db: cur=db.execute('INSERT INTO alumni(full_name,email,password_hash) VALUES(?,?,?)',(name,email,generate_password_hash(password))); aid=cur.lastrowid
                session.clear(); session['alumni_id']=aid; session['alumni_name']=name; return redirect(url_for('profile'))
            except sqlite3.IntegrityError: flash('That email is already registered. Please log in.','error')
    return render_template('register.html')

@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        with connect() as db: person=db.execute('SELECT * FROM alumni WHERE email=?',(request.form.get('email','').strip().lower(),)).fetchone()
        if person and check_password_hash(person['password_hash'],request.form.get('password','')):
            session.clear(); session['alumni_id']=person['id']; session['alumni_name']=person['full_name']; return redirect(url_for('dashboard'))
        flash('Email or password is incorrect.','error')
    return render_template('login.html')

@app.route('/logout')
def logout(): session.clear(); return redirect(url_for('login'))

@app.route('/dashboard')
@login_required
def dashboard():
    person=current_alumni(); aid=person['id']
    with connect() as db:
        counts={ 'mentees':db.execute('SELECT COUNT(*) FROM mentees WHERE alumni_id=?',(aid,)).fetchone()[0], 'sessions':db.execute("SELECT COUNT(*) FROM sessions WHERE alumni_id=? AND status='Upcoming'",(aid,)).fetchone()[0], 'requests':db.execute("SELECT COUNT(*) FROM mentorship_requests WHERE alumni_id=? AND status='Pending'",(aid,)).fetchone()[0] }
        upcoming=db.execute("SELECT s.*,m.student_name FROM sessions s JOIN mentees m ON m.id=s.mentee_id WHERE s.alumni_id=? AND s.status='Upcoming' ORDER BY s.session_at LIMIT 4",(aid,)).fetchall()
    fields=['graduation_year','branch','company','job_role','skills']; completion=round(sum(bool(person[f]) for f in fields)/len(fields)*100)
    return render_template('dashboard.html',alumni=person,completion=completion,counts=counts,upcoming=upcoming)

@app.route('/profile',methods=['GET','POST'])
@login_required
def profile():
    person=current_alumni()
    if request.method=='POST':
        fields=['full_name','graduation_year','branch','company','job_role','skills','experience','bio']; vals=[request.form.get(f,'').strip() for f in fields]
        if not vals[0]: flash('Full name is required.','error')
        else:
            with connect() as db: db.execute('UPDATE alumni SET full_name=?,graduation_year=?,branch=?,company=?,job_role=?,skills=?,experience=?,bio=? WHERE id=?',(*vals,person['id']))
            session['alumni_name']=vals[0]; flash('Profile saved.','success'); return redirect(url_for('profile'))
    return render_template('profile.html',alumni=person)

@app.route('/requests')
@login_required
def requests_page():
    with connect() as db: rows=db.execute('SELECT * FROM mentorship_requests WHERE alumni_id=? ORDER BY created_at DESC',(session['alumni_id'],)).fetchall()
    return render_template('feature.html',page='requests',title='Student Requests',items=rows)

@app.post('/requests/<int:rid>/<action>')
@login_required
def handle_request(rid,action):
    if action not in ('accept','decline'): abort(404)
    aid=session['alumni_id']
    with connect() as db:
        req=db.execute('SELECT * FROM mentorship_requests WHERE id=? AND alumni_id=?',(rid,aid)).fetchone()
        if not req: abort(404)
        if req['status']=='Pending':
            status='Accepted' if action=='accept' else 'Declined'
            db.execute('UPDATE mentorship_requests SET status=? WHERE id=?',(status,rid))
            if action=='accept': db.execute('INSERT OR IGNORE INTO mentees(alumni_id,student_name,student_email,topic,request_id,created_at) VALUES(?,?,?,?,?,?)',(aid,req['student_name'],req['student_email'],req['topic'],rid,datetime.now().isoformat(timespec='minutes')))
    flash('Request '+('accepted. Student added to your mentees.' if action=='accept' else 'declined.'),'success'); return redirect(url_for('requests_page'))

@app.route('/mentees')
@login_required
def mentees_page():
    with connect() as db: rows=db.execute('SELECT m.*, (SELECT COUNT(*) FROM messages x WHERE x.mentee_id=m.id) AS message_count FROM mentees m WHERE alumni_id=? ORDER BY student_name',(session['alumni_id'],)).fetchall()
    return render_template('feature.html',page='mentees',title='My Mentees',items=rows)

@app.route('/sessions',methods=['GET','POST'])
@login_required
def sessions_page():
    aid=session['alumni_id']
    if request.method=='POST':
        mentee_id=request.form.get('mentee_id'); title=request.form.get('title','').strip(); when=request.form.get('session_at','').strip(); mode=request.form.get('mode','Online'); notes=request.form.get('notes','').strip()
        with connect() as db:
            valid=db.execute('SELECT id FROM mentees WHERE id=? AND alumni_id=?',(mentee_id,aid)).fetchone() if mentee_id else None
            if valid and title and when:
                db.execute('INSERT INTO sessions(alumni_id,mentee_id,title,session_at,mode,notes) VALUES(?,?,?,?,?,?)',(aid,mentee_id,title,when,mode,notes)); flash('Mentorship session scheduled.','success')
            else: flash('Choose a mentee and enter a title and date/time.','error')
        return redirect(url_for('sessions_page'))
    with connect() as db:
        mentees=db.execute('SELECT * FROM mentees WHERE alumni_id=? ORDER BY student_name',(aid,)).fetchall()
        rows=db.execute('SELECT s.*,m.student_name FROM sessions s JOIN mentees m ON m.id=s.mentee_id WHERE s.alumni_id=? ORDER BY s.session_at DESC',(aid,)).fetchall()
    return render_template('feature.html',page='sessions',title='Mentorship Sessions',items=rows,mentees=mentees)

@app.post('/sessions/<int:sid>/<action>')
@login_required
def session_action(sid,action):
    status={'complete':'Completed','cancel':'Cancelled'}.get(action)
    if not status: abort(404)
    with connect() as db: db.execute('UPDATE sessions SET status=? WHERE id=? AND alumni_id=?',(status,sid,session['alumni_id']))
    flash('Session updated.','success'); return redirect(url_for('sessions_page'))

@app.route('/chat')
@login_required
def chat_page():
    aid=session['alumni_id']; selected=request.args.get('mentee',type=int)
    with connect() as db:
        mentees=db.execute('SELECT * FROM mentees WHERE alumni_id=? ORDER BY student_name',(aid,)).fetchall()
        if not selected and mentees: selected=mentees[0]['id']
        active=db.execute('SELECT * FROM mentees WHERE id=? AND alumni_id=?',(selected,aid)).fetchone() if selected else None
        messages=db.execute('SELECT * FROM messages WHERE alumni_id=? AND mentee_id=? ORDER BY sent_at',(aid,selected)).fetchall() if active else []
    return render_template('feature.html',page='chat',title='Chat',mentees=mentees,active=active,items=messages)

@app.post('/chat/send')
@login_required
def send_message():
    aid=session['alumni_id']; mid=request.form.get('mentee_id',type=int); body=request.form.get('body','').strip()
    with connect() as db:
        valid=db.execute('SELECT id FROM mentees WHERE id=? AND alumni_id=?',(mid,aid)).fetchone()
        if valid and body: db.execute("INSERT INTO messages(alumni_id,mentee_id,sender,body,sent_at) VALUES(?,?,'Alumni',?,?)",(aid,mid,body,datetime.now().strftime('%Y-%m-%d %H:%M')))
    return redirect(url_for('chat_page',mentee=mid))

@app.route('/settings',methods=['GET','POST'])
@login_required
def settings_page():
    person=current_alumni()
    if request.method=='POST':
        email=request.form.get('email','').strip().lower(); old=request.form.get('current_password',''); new=request.form.get('new_password','')
        if not email or '@' not in email: flash('Enter a valid email address.','error')
        elif not check_password_hash(person['password_hash'],old): flash('Current password is incorrect.','error')
        elif new and len(new)<8: flash('New password must contain at least 8 characters.','error')
        else:
            try:
                with connect() as db:
                    if new: db.execute('UPDATE alumni SET email=?,password_hash=? WHERE id=?',(email,generate_password_hash(new),person['id']))
                    else: db.execute('UPDATE alumni SET email=? WHERE id=?',(email,person['id']))
                flash('Account settings updated.','success'); return redirect(url_for('settings_page'))
            except sqlite3.IntegrityError: flash('That email is already used by another account.','error')
    return render_template('feature.html',page='settings',title='Settings',alumni=person)

# Integration endpoints for the connected student module. Add authentication before deployment.
@app.post('/api/mentorship-requests')
def api_create_request():
    data=request.get_json(silent=True) or {}
    try: aid=int(data.get('alumni_id'))
    except (TypeError,ValueError): return jsonify(error='alumni_id is required'),400
    name=str(data.get('student_name','')).strip(); email=str(data.get('student_email','')).strip().lower()
    if not name or '@' not in email: return jsonify(error='Valid student_name and student_email are required'),400
    with connect() as db:
        if not db.execute('SELECT id FROM alumni WHERE id=?',(aid,)).fetchone(): return jsonify(error='Alumni account not found'),404
        cur=db.execute('INSERT INTO mentorship_requests(alumni_id,student_name,student_email,topic,message,created_at) VALUES(?,?,?,?,?,?)',(aid,name,email,str(data.get('topic','')).strip(),str(data.get('message','')).strip(),datetime.now().isoformat(timespec='minutes')))
    return jsonify(ok=True,request_id=cur.lastrowid),201

@app.post('/api/chat/messages')
def api_student_message():
    data=request.get_json(silent=True) or {}
    try: aid=int(data.get('alumni_id')); mid=int(data.get('mentee_id'))
    except (TypeError,ValueError): return jsonify(error='alumni_id and mentee_id are required'),400
    body=str(data.get('message','')).strip()
    if not body: return jsonify(error='message is required'),400
    with connect() as db:
        valid=db.execute('SELECT id FROM mentees WHERE id=? AND alumni_id=?',(mid,aid)).fetchone()
        if not valid: return jsonify(error='Mentee relationship not found'),404
        cur=db.execute("INSERT INTO messages(alumni_id,mentee_id,sender,body,sent_at) VALUES(?,?,'Student',?,?)",(aid,mid,body,datetime.now().strftime('%Y-%m-%d %H:%M')))
    return jsonify(ok=True,message_id=cur.lastrowid),201

@app.get('/api/alumni')
def api_alumni_list():
    with connect() as db:
        rows=db.execute('SELECT id,full_name,graduation_year,branch,company,job_role,skills,bio FROM alumni ORDER BY full_name').fetchall()
    return jsonify([dict(row) for row in rows])

if __name__=='__main__':
    init_db(); app.run(debug=os.environ.get('FLASK_DEBUG')=='1')
