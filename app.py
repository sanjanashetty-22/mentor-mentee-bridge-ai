from flask import Flask, render_template, request, redirect, session, url_for
import sqlite3, os

app = Flask(__name__, template_folder='../frontend/templates')
app.secret_key = 'secret123'
DB = 'mentor.db'

MCQ = [
    {"q": "What is Python?", "options": ["Language", "Snake", "Car", "Food"], "answer": "Language"},
    {"q": "What does HTML stand for?", "options": ["Hyper Text Markup Language", "High Text Machine Language", "Hyper Tabular Markup", "None"], "answer": "Hyper Text Markup Language"},
    {"q": "Which is a Python framework?", "options": ["Flask", "Photoshop", "Excel", "Word"], "answer": "Flask"},
    {"q": "What is CSS used for?", "options": ["Styling", "Database", "Logic", "Server"], "answer": "Styling"},
    {"q": "Which database is used here?", "options": ["SQLite", "Oracle", "Mongo", "MySQL"], "answer": "SQLite"},
]

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    conn.execute("CREATE TABLE IF NOT EXISTS queries (id INTEGER PRIMARY KEY AUTOINCREMENT, mentor TEXT, question TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS answers (query_id INTEGER, student TEXT, answer TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS results (mentee TEXT, score INTEGER, result TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS alumni (name TEXT, skill TEXT, company TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS groups (mentor_name TEXT, alumni_name TEXT, student_name TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS profiles (username TEXT, branch TEXT, semester TEXT, skills TEXT, interests TEXT, goal TEXT)")
    conn.commit()
    conn.close()

init_db()

@app.route('/')
def home():
    return redirect('/login')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        conn = get_db()
        u = conn.execute("SELECT * FROM users WHERE username=? AND password=? AND role=?", (request.form['username'], request.form['password'], request.form['role'])).fetchone()
        conn.close()
        if u:
            session['username'] = u['username']
            session['role'] = u['role']
            if u['role'] == 'Student':
                return redirect('/student_dashboard')
            elif u['role'] == 'Alumni':
                return redirect('/alumni_dashboard')
            return redirect('/index')
        return "Wrong login! <a href='/login'>Try Again</a>"
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        try:
            conn = get_db()
            conn.execute("INSERT INTO users VALUES (?,?,?)", (request.form['username'], request.form['password'], request.form['role']))
            conn.commit()
            conn.close()
            return redirect('/login')
        except:
            return "User already exists! <a href='/signup'>Try Again</a>"
    return render_template('signup.html')

@app.route('/forgot', methods=['GET', 'POST'])
def forgot():
    if request.method == 'POST':
        conn = get_db()
        conn.execute("UPDATE users SET password=? WHERE username=?", (request.form['new_password'], request.form['username']))
        conn.commit()
        conn.close()
        return redirect('/login')
    return render_template('forgot.html')
@app.route('/index')
def index():
    if 'username' not in session:
        return redirect('/login')
    username = session['username']
    role = session.get('role')
    conn = sqlite3.connect("mentor.db")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS users (username TEXT, password TEXT, role TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS groups (mentor_name TEXT, alumni_name TEXT, student_name TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS queries (id INTEGER PRIMARY KEY AUTOINCREMENT, mentor TEXT, question TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS answers (query_id INTEGER, student TEXT, answer TEXT)")
    my_queries = []
    all_answers = []
    mentor = None
    queries = []
    students = []
    alerts = []
    total_students = 0
    answered_count = 0
    student_report = []
    alumni_name = 'Not Assigned Yet'
    if role == 'Mentor':
        my_queries = conn.execute("SELECT * FROM queries WHERE mentor=?", (username,)).fetchall()
        all_answers = conn.execute("SELECT * FROM answers").fetchall()
        rows = conn.execute("SELECT student_name FROM groups WHERE mentor_name=? AND student_name IS NOT NULL", (username,)).fetchall()
        students = [r[0] for r in rows]
        total_students = len(set(students))
        answered_students = set([a['student'] for a in all_answers if a['query_id'] in [q['id'] for q in my_queries]])
        answered_count = len(answered_students)
        arow = conn.execute("SELECT alumni_name FROM groups WHERE mentor_name=? AND alumni_name IS NOT NULL AND alumni_name!='Not Assigned Yet' GROUP BY alumni_name ORDER BY COUNT(*) DESC LIMIT 1", (username,)).fetchone()
        if arow:
            alumni_name = arow[0]
        for a in all_answers:
            txt = (a['answer'] or '').lower()
            if any(k in txt for k in ['stress','depress','family problem','teacher','not okay','scared','fear']):
                alerts.append(a)
    else:
        g = conn.execute("SELECT mentor_name FROM groups WHERE student_name=? LIMIT 1", (username,)).fetchone()
        mentor = g[0] if g else None
        if mentor:
            queries = conn.execute("SELECT * FROM queries WHERE mentor=?", (mentor,)).fetchall()
    if role == 'Mentor':
        for s in sorted(set(students)):
            s_answers = [a for a in all_answers if a['student'] == s and a['query_id'] in [q['id'] for q in my_queries]]
            last = s_answers[-1]['answer'] if s_answers else 'No Answer Yet'
            status = 'Pending'
            if s_answers:
                txt2 = ' '.join([x['answer'].lower() for x in s_answers])
                if any(k in txt2 for k in ['stress','depress','family problem','teacher','not okay','scared','fear']):
                    status = '🔴 Need Help'
                else:
                    status = '🟢 OK'
            student_report.append({'name': s, 'count': len(s_answers), 'last': last, 'status': status})
    conn.close()
    return render_template('index.html', username=username, role=role, my_queries=my_queries, all_answers=all_answers, mentor=mentor, queries=queries, students=students, total_students=total_students, answered_count=answered_count, alerts=alerts, student_report=student_report, alumni_name=alumni_name)

@app.route('/quiz')
def quiz():
    if 'username' not in session:
        return redirect('/login')
    return render_template('quiz.html', mcq=MCQ)

@app.route('/submit-quiz', methods=['POST'])
def submit_quiz():
    score = 0
    answers = []
    for i, item in enumerate(MCQ):
        ans = request.form.get(f'q{i}', '')
        answers.append(ans)
        if ans == item['answer']:
            score += 1
    result = "Excellent!" if score >= 4 else "Good, Keep Practicing!" if score >= 2 else "Need Improvement"
    conn = get_db()
    conn.execute("INSERT INTO results VALUES (?,?,?)", (session.get('username'), score, result))
    conn.commit()
    conn.close()
    return render_template('result.html', score=score, result=result, mcq=MCQ, answers=answers)

@app.route('/mentor-view')
def mentor_view():
    conn = get_db()
    rows = conn.execute("SELECT * FROM results").fetchall()
    conn.close()
    return render_template('mentor.html', rows=rows)

@app.route('/alumni')
def alumni():
    conn = get_db()
    rows = conn.execute("SELECT * FROM alumni").fetchall()
    conn.close()
    return render_template('alumni.html', rows=rows)

@app.route('/chat', methods=['GET', 'POST'])
def chat():
    if 'username' not in session:
        return redirect('/login')
    username = session['username']
    role = session.get('role')
    conn = sqlite3.connect("mentor.db")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE IF NOT EXISTS messages (id INTEGER PRIMARY KEY AUTOINCREMENT, sender TEXT, receiver TEXT, message TEXT, is_read INTEGER DEFAULT 0)")
    partner = None
    if role == 'Alumni':
        r = conn.execute("SELECT mentor_name FROM groups WHERE alumni_name=? LIMIT 1", (username,)).fetchone()
        partner = r[0] if r else None
    elif role == 'Mentor':
        r = conn.execute("SELECT alumni_name FROM groups WHERE mentor_name=? AND alumni_name IS NOT NULL AND alumni_name!='Not Assigned Yet' GROUP BY alumni_name ORDER BY COUNT(*) DESC LIMIT 1", (username,)).fetchone()
        partner = r[0] if r else None
    elif role == 'Student':
        r = conn.execute("SELECT mentor_name FROM groups WHERE student_name=? LIMIT 1", (username,)).fetchone()
        partner = r[0] if r else None
    if request.method == 'POST' and partner:
        msg = request.form.get('message', '').strip()
        if msg:
            conn.execute("INSERT INTO messages (sender, receiver, message) VALUES (?,?,?)", (username, partner, msg))
            conn.commit()
        conn.close()
        return redirect('/chat')
    msgs = []
    if partner:
        msgs = conn.execute("SELECT * FROM messages WHERE (sender=? AND receiver=?) OR (sender=? AND receiver=?) ORDER BY id", (username, partner, partner, username)).fetchall()
        conn.execute("UPDATE messages SET is_read=1 WHERE receiver=? AND sender=?", (username, partner))
        conn.commit()
    conn.close()
    return render_template('chat.html', username=username, role=role, partner=partner, msgs=msgs)

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

@app.route('/register', methods=['GET','POST'])
def register():
    con = sqlite3.connect("mentor.db")
    con.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS groups (mentor_name TEXT, alumni_name TEXT, student_name TEXT)")
    if request.method == 'POST':
        username = request.form.get('username') or request.form.get('name')
        password = request.form.get('password')
        role = request.form.get('role')
        mentor_choice = request.form.get('mentor_choice') or 'Not Assigned Yet'
        alumni_choice = request.form.get('alumni_choice') or 'Not Assigned Yet'
        try:
            con.execute("INSERT INTO users VALUES (?,?,?)", (username, password, role))
            if role == 'Student':
                con.execute("INSERT INTO groups VALUES (?,?,?)", (mentor_choice, alumni_choice, username))
            con.commit()
        except:
            con.close()
            return "Username already exists! Go back and use different name. <a href='/register'>Back</a>"
        con.close()
        return redirect('/login')
    all_mentors = con.execute("SELECT username FROM users WHERE role='Mentor'").fetchall()
    all_alumni = con.execute("SELECT username FROM users WHERE role='Alumni'").fetchall()
    con.close()
    return render_template('register.html', mentors=all_mentors, alumni=all_alumni, all_mentors=all_mentors, all_alumni=all_alumni)
@app.route('/student_profile', methods=['GET', 'POST'])
def student_profile():
    if 'username' not in session:
        return redirect('/login')
    if request.method == 'POST':
        conn = sqlite3.connect("mentor.db")
        c = conn.cursor()
        c.execute("CREATE TABLE IF NOT EXISTS profiles (username TEXT, branch TEXT, semester TEXT, skills TEXT, interests TEXT, goal TEXT)")
        c.execute("DELETE FROM profiles WHERE username=?", (session['username'],))
        c.execute("INSERT INTO profiles VALUES (?,?,?,?,?,?)", (session['username'], request.form.get('branch'), request.form.get('semester'), request.form.get('skills'), request.form.get('interests'), request.form.get('goal')))
        conn.commit()
        conn.close()
        return redirect('/student_dashboard')
    return render_template('student_profile.html')

@app.route('/student_dashboard')
def student_dashboard():
    if 'username' not in session:
        return redirect('/login')
    conn = sqlite3.connect("mentor.db")
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS profiles (username TEXT, branch TEXT, semester TEXT, skills TEXT, interests TEXT, goal TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS groups (mentor_name TEXT, student_name TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS queries (id INTEGER PRIMARY KEY AUTOINCREMENT, mentor TEXT, question TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS answers (query_id INTEGER, student TEXT, answer TEXT)")
    c.execute("SELECT branch, semester, skills, interests, goal FROM profiles WHERE username=?", (session['username'],))
    profile = c.fetchone()
    c.execute("SELECT username, role FROM users WHERE role IN ('Mentor','Alumni')")
    mentors = c.fetchall()
    c.execute("SELECT mentor_name FROM groups WHERE student_name=? LIMIT 1", (session['username'],))
    g = c.fetchone()
    mentor = g[0] if g else None
    queries = []
    if mentor:
        c.execute("SELECT * FROM queries WHERE mentor=? AND id NOT IN (SELECT query_id FROM answers WHERE student=?)", (mentor, session['username']))
        queries = c.fetchall()
    conn.close()
    return render_template('student_dashboard.html', username=session['username'], profile=profile, mentors=mentors, mentor=mentor, queries=queries)
@app.route('/my_group')
def my_group():
    username = session.get('username')
    role = session.get('role')
    con = sqlite3.connect("mentor.db")
    if role == 'Mentor':
        group = con.execute("SELECT mentor_name, alumni_name, student_name FROM groups WHERE mentor_name=?", (username,)).fetchall()
    elif role == 'Alumni':
        group = con.execute("SELECT mentor_name, alumni_name, student_name FROM groups WHERE alumni_name=?", (username,)).fetchall()
    else:
        group = con.execute("SELECT mentor_name, alumni_name, student_name FROM groups WHERE student_name=?", (username,)).fetchall()
    con.close()
    return render_template('my_group.html', group=group, username=username)
@app.route('/give_query', methods=['GET','POST'])
def give_query():
    if session.get('role') != 'Mentor':
        return redirect('/login')
    mentor = session['username']
    ALL_Q = [
    "Are you understanding all subjects clearly? Which subject is difficult?",
    "Are you able to complete your assignments on time?",
    "Do you have enough time for revision before exams?",
    "Are you facing any problem with any teacher? Only I will see.",
    "Do you understand what is taught in class, or do you feel lost?",
    "Are you comfortable asking doubts in class?",
    "Do you have a proper study timetable at home?",
    "Are you getting good marks, or are marks going down?",
    "How are you feeling today? Are you feeling stressed?",
    "Do you feel exam pressure from family or teachers?",
    "Do you get proper sleep at night, or do you overthink?",
    "Do you feel tired even after sleeping?",
    "Do you feel like crying or giving up sometimes?",
    "Is there too much pressure to get good marks?",
    "Do you compare yourself with other students?",
    "Do you feel scared about your future and placement?",
    "Is everything okay at home? Any family problem?",
    "Are you comfortable in college? Any problem with friends?",
    "Do you feel lonely in college even when friends are around?",
    "Do you have someone to share your problems with?",
    "Are you feeling sad, angry, or scared these days?",
    "Are you facing any bullying or teasing in college?",
    "Are you managing your phone / social media time well?",
    "Do you feel happy to come to college every day?",
    "What is one thing you wish your Mentor / Alumni knew about you?",
    ]
    conn = get_db()
    # Option 2 - Remove All Repeats button
    if request.args.get('clean') == '1':
        conn.execute("DELETE FROM queries WHERE mentor=? AND id NOT IN (SELECT MIN(id) FROM queries WHERE mentor=? GROUP BY question)", (mentor, mentor))
        conn.execute("DELETE FROM answers WHERE query_id NOT IN (SELECT id FROM queries)")
        conn.commit()
        conn.close()
        return redirect('/give_query')
    if request.method == 'POST':
        qs = request.form.getlist('question')
        custom = request.form.get('custom_question', '').strip()
        if custom:
            qs.append(custom)
        for q in qs:
            if q:
                old = conn.execute("SELECT * FROM queries WHERE mentor=? AND question=?", (mentor, q)).fetchone()
                if not old:
                    conn.execute("INSERT INTO queries (mentor, question) VALUES (?,?)", (mentor, q))
        conn.commit()
        conn.close()
        return redirect('/give_query')
    my_queries = conn.execute("SELECT * FROM queries WHERE mentor=?", (mentor,)).fetchall()
    all_answers = conn.execute("SELECT * FROM answers").fetchall()
    conn.close()
    html = "<h2>Give Query - Mentor: "+mentor+"</h2>"
    html += "<a href='/give_query?clean=1'><button style='padding:12px 20px;background:red;color:white;font-size:16px'>🧹 Remove All Repeats</button></a><br><br>"
    html += "<form method='POST'><h3>Tick Questions - Select Many:</h3>"
    for q in ALL_Q:
        html += f"<p><label><input type='checkbox' name='question' value=\"{q}\"> {q}</label></p>"
    html += "<p>OR Type Your Own:<br><input name='custom_question' placeholder='Type your own question' style='width:400px;padding:10px'></p><br><button style='padding:12px 25px;background:green;color:white;font-size:16px'>Submit All Selected Together ✅</button></form><h3>My Queries</h3>"
    for qq in my_queries:
        html += f"<p><b>Q{qq['id']}:</b> {qq['question']}<br>"
        for a in all_answers:
            if a['query_id'] == qq['id']:
                html += f" &nbsp; - {a['student']}: {a['answer']}<br>"
        html += "</p>"
    html += "<br><a href='/index'>Back</a>"
    return html
@app.route('/my_queries', methods=['GET','POST'])
def my_queries():
    if 'username' not in session:
        return redirect('/login')
    student = session['username']
    conn = get_db()
    g = conn.execute("SELECT mentor_name FROM groups WHERE student_name=? LIMIT 1", (student,)).fetchone()
    mentor = g[0] if g else None
    if request.method == 'POST':
        queries = conn.execute("SELECT * FROM queries WHERE mentor=?", (mentor,)).fetchall() if mentor else []
        for qq in queries:
            ans = request.form.get(f"answer_{qq['id']}", "").strip()
            if ans:
                old = conn.execute("SELECT * FROM answers WHERE query_id=? AND student=?", (qq['id'], student)).fetchone()
                if not old:
                    conn.execute("INSERT INTO answers VALUES (?,?,?)", (qq['id'], student, ans))
        conn.commit()
        conn.close()
        return redirect('/student_dashboard')
    queries = conn.execute("SELECT * FROM queries WHERE mentor=?", (mentor,)).fetchall() if mentor else []
    answered = conn.execute("SELECT query_id, answer FROM answers WHERE student=?", (student,)).fetchall()
    answered_ids = {a['query_id']: a['answer'] for a in answered}
    conn.close()
    html = f"<h2>My Mentor: {mentor} - Queries</h2><form method='POST'>"
    for qq in queries:
        if qq['id'] in answered_ids:
            html += f"<p><b>Q:</b> {qq['question']}<br><b>Your Answer:</b> {answered_ids[qq['id']]}<br><button disabled>Submitted ✅</button></p>"
        else:
            html += f"<p><b>Q:</b> {qq['question']}<br><input name='answer_{qq['id']}' placeholder='Your Answer' style='width:80%;padding:10px'></p>"
    html += "<br><button style='padding:12px 30px;background:green;color:white;font-size:16px'>Submit All Answers Together ✅</button></form><br><a href='/student_dashboard'>Back</a>"
    return html
@app.route('/alumni_dashboard')
def alumni_dashboard():
    if session.get('role') != 'Alumni':
        return redirect('/login')
    name = session.get('username') or session.get('user')
    con = sqlite3.connect("mentor.db")
    row = con.execute("SELECT mentor_name FROM groups WHERE alumni_name=? LIMIT 1", (name,)).fetchone()
    mentor_name = row[0] if row else 'Not Assigned Yet'
    students = con.execute("SELECT student_name FROM groups WHERE alumni_name=? AND mentor_name=?", (name, mentor_name)).fetchall()
    con.close()
    student_list = "".join([f"<li>{s[0]}</li>" for s in students]) or "<li>No students yet</li>"
    return f"""
    <html><head><style>
    body{{margin:0;font-family:'Segoe UI',sans-serif;background:#eef2ff;color:#1e293b}}
    .top{{background:linear-gradient(135deg,#4f46e5,#7c3aed);color:white;padding:35px 45px}}
    .top h1{{margin:0}} .wrap{{max-width:900px;margin:30px auto;padding:0 20px}}
    .card{{background:white;border-radius:18px;padding:25px;margin-bottom:20px;box-shadow:0 10px 25px rgba(79,70,229,.12)}}
    .card h3{{color:#4f46e5;margin-top:0}}
    .btn{{display:inline-block;background:#4f46e5;color:white;padding:13px 24px;border-radius:10px;text-decoration:none;font-weight:600;margin:5px}}
    .logout{{background:#ef4444}}
    </style></head><body>
    <div class="top"><h1>🎓 Alumni Dashboard</h1><p>Welcome, {name}!</p></div>
    <div class="wrap">
      <div class="card"><h3>Your Details</h3>
      <p><b>Graduation Completed at:</b> St Agnes College 🎓</p>
      <p><b>Assigned Mentor:</b> {mentor_name}</p>
      <p><b>Profile Completion:</b> 100%</p></div>
      <div class="card"><h3>Your Students ({len(students)})</h3><ul>{student_list}</ul></div>
      <div class="card">
        <a class="btn" href="/alumni_messages">💬 Student Messages</a>
        <a class="btn" href="/chat">💬 Chat with Mentor</a>
        <a class="btn" href="/alumni_analysis">📊 Alumni Analysis</a>
        <a class="btn logout" href="/logout">Logout</a>
      </div>
    </div></body></html>
    """
@app.route('/talk_to_alumni', methods=['GET','POST'])
def talk_to_alumni():
    if session.get('role') != 'Student':
        return "Only students can use this"
    student = session['username']
    con = sqlite3.connect("mentor.db")
    con.execute("CREATE TABLE IF NOT EXISTS alumni_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, student_name TEXT, alumni_name TEXT, mentor_name TEXT, message TEXT, status TEXT DEFAULT 'New')")
    # Find my assigned alumni + mentor from groups
    row = con.execute("SELECT mentor_name, alumni_name FROM groups WHERE student_name=?", (student,)).fetchone()
    if request.method == 'POST':
        msg = request.form.get('message')
        con.execute("INSERT INTO alumni_messages (student_name, alumni_name, mentor_name, message) VALUES (?,?,?,?)", (student, row[1], row[0], msg))
        con.commit()
        con.close()
        return "<h2>Sent to your Alumni! ✅</h2><p>Your Alumni will talk to your Mentor for you.</p><a href='/student_dashboard'>Back to Dashboard</a>"
    con.close()
    if not row:
        return "No Alumni assigned yet. Register again with Alumni choice."
    return f"""
    <h1>💬 Talk to Your Alumni</h1>
    <p>Your Alumni: <b>{row[1]}</b></p>
    <p>Your Mentor: <b>{row[0]}</b></p>
    <p>Your Alumni will forward this to your Mentor. You don't need to talk to Mentor directly.</p>
    <form method="POST">
    <textarea name="message" rows="5" cols="40" placeholder="Tell your problem here... I am uncomfortable to tell mentor that..." required></textarea><br><br>
    <button type="submit">Send to Alumni</button>
    </form>
    <br><a href='/student_dashboard'>Back</a>
    """
@app.route('/alumni_messages')
def alumni_messages():
    if session.get('role','').lower() != 'alumni':
        return "Only alumni can see this"
    alumni = session['username']
    con = sqlite3.connect("mentor.db")
    try:
        con.execute("ALTER TABLE alumni_messages ADD COLUMN reply TEXT DEFAULT ''")
        con.commit()
    except: pass
    msgs = con.execute("SELECT id, student_name, mentor_name, message, status, reply FROM alumni_messages WHERE alumni_name=? ORDER BY id DESC", (alumni,)).fetchall()
    con.close()
    html = f"<h1>💬 Student Messages for You, {alumni}</h1>"
    if not msgs:
        html += "<p>No messages yet.</p>"
    for m in msgs:
        html += f"<div style='border:1px solid #ccc; padding:10px; margin:10px;'><b>From Student:</b> {m[1]}<br><b>For Mentor:</b> {m[2]}<br><b>Problem:</b> {m[3]}<br><b>Status:</b> {m[4]}<br><b>Your Reply:</b> {m[5] if m[5] else 'Not replied yet'}<br><br><form method='POST' action='/reply_to_student/{m[0]}'><input type='text' name='reply' placeholder='Type your reply to student...' style='width:70%; padding:8px;' required> <button>Reply to Student</button></form><br><a href='/forward_to_mentor/{m[0]}'>➡️ Forward to Mentor</a></div>"
    html += "<br><a href='/alumni_dashboard'>Back to Dashboard</a>"
    return html

@app.route('/reply_to_student/<int:mid>', methods=['POST'])
def reply_to_student(mid):
    reply = request.form.get('reply')
    con = sqlite3.connect("mentor.db")
    con.execute("UPDATE alumni_messages SET reply=?, status='Replied by Alumni' WHERE id=?", (reply, mid))
    con.commit()
    con.close()
    return "<h2>Reply Sent to Student! ✅</h2><a href='/alumni_messages'>Back</a>"

@app.route('/my_alumni_replies')
def my_alumni_replies():
    student = session['username']
    con = sqlite3.connect("mentor.db")
    msgs = con.execute("SELECT alumni_name, message, reply, status FROM alumni_messages WHERE student_name=? ORDER BY id DESC", (student,)).fetchall()
    con.close()
    html = f"<h1>💬 Replies from Your Alumni</h1>"
    for m in msgs:
        html += f"<div style='border:1px solid #ccc; padding:10px; margin:10px;'><b>You asked:</b> {m[1]}<br><b>Alumni {m[0]} replied:</b> {m[2] if m[2] else 'Waiting for reply...'}<br><b>Status:</b> {m[3]}</div>"
    html += "<br><a href='/student_dashboard'>Back</a>"
    return html

@app.route('/forward_to_mentor/<int:mid>')
def forward_to_mentor(mid):
    con = sqlite3.connect("mentor.db")
    con.execute("UPDATE alumni_messages SET status='Forwarded to Mentor' WHERE id=?", (mid,))
    con.commit()
    con.close()
    return "<h2>Forwarded to Mentor! ✅</h2><p>Mentor will now see this problem.</p><a href='/alumni_messages'>Back</a>"
@app.route('/alumni_analysis')
def alumni_analysis():
    if session.get('role','').lower() != 'alumni':
        return "Only alumni can see this"
    alumni = session['username']
    con = sqlite3.connect("mentor.db")
    row = con.execute("SELECT mentor_name FROM groups WHERE alumni_name=? GROUP BY mentor_name ORDER BY COUNT(*) DESC LIMIT 1", (alumni,)).fetchone()
    mentor_name = row[0] if row else 'Not Assigned Yet'
    students = con.execute("SELECT student_name, mentor_name FROM groups WHERE alumni_name=? AND mentor_name=?", (alumni, mentor_name)).fetchall()
    total_students = len(students)
    total_msgs = con.execute("SELECT COUNT(*) FROM alumni_messages WHERE alumni_name=?", (alumni,)).fetchone()[0]
    replied = con.execute("SELECT COUNT(*) FROM alumni_messages WHERE alumni_name=? AND status='Replied by Alumni'", (alumni,)).fetchone()[0]
    forwarded = con.execute("SELECT COUNT(*) FROM alumni_messages WHERE alumni_name=? AND status='Forwarded to Mentor'", (alumni,)).fetchone()[0]
    pending = con.execute("SELECT COUNT(*) FROM alumni_messages WHERE alumni_name=? AND status='New'", (alumni,)).fetchone()[0]
    con.close()
    student_list = "".join([f"<li>{s[0]} (Mentor: {s[1]})</li>" for s in students])
    return f"""
    <html><head><style>
    body{{margin:0;font-family:'Segoe UI',sans-serif;background:#eef2ff;color:#1e293b}}
    .top{{background:linear-gradient(135deg,#4f46e5,#7c3aed);color:white;padding:35px 45px}}
    .top h1{{margin:0}} .wrap{{max-width:900px;margin:30px auto;padding:0 20px}}
    .card{{background:white;border-radius:18px;padding:25px;margin-bottom:20px;box-shadow:0 10px 25px rgba(79,70,229,.12)}}
    .card h3{{color:#4f46e5;margin-top:0}}
    .btn{{display:inline-block;background:#4f46e5;color:white;padding:13px 24px;border-radius:10px;text-decoration:none;font-weight:600}}
    </style></head><body>
    <div class="top"><h1>📊 Alumni Analysis</h1><p>{alumni} - Alumni of St Agnes College 🎓</p></div>
    <div class="wrap">
      <div class="card"><h3>Your Details</h3>
      <p><b>Graduation Completed at:</b> St Agnes College, Mangalore</p>
      <p><b>Assigned Mentor:</b> {mentor_name}</p>
      <p><b>Profile Completion:</b> 100%</p></div>
      <div class="card"><h3>Your Impact</h3>
      <p>👥 Total Students Assigned: <b>{total_students}</b></p>
      <ul>{student_list}</ul>
      <p>💬 Total Messages Received: <b>{total_msgs}</b></p>
      <p>✅ Replied to Students: <b>{replied}</b></p>
      <p>➡️ Forwarded to Mentor: <b>{forwarded}</b></p>
      <p>⏳ Pending Messages: <b>{pending}</b></p></div>
      <div class="card"><canvas id='myChart' width='400' height='200'></canvas></div>
      <a class="btn" href='/alumni_dashboard'>Back to Dashboard</a>
    </div>
    <script src='https://cdn.jsdelivr.net/npm/chart.js'></script>
    <script>
    new Chart(document.getElementById('myChart'), {{
        type: 'bar',
        data: {{ labels: ['Replied','Forwarded to Mentor','Pending'],
        datasets: [{{ label: 'Messages', data: [{replied},{forwarded},{pending}], backgroundColor: ['#22c55e','#4f46e5','#f97316'] }}] }}
    }});
    </script></body></html>
    """
@app.route('/mentor_forwarded')
def mentor_forwarded():
    if session.get('role') != 'Mentor':
        return redirect('/login')
    mentor = session['username']
    con = sqlite3.connect("mentor.db")
    con.execute("CREATE TABLE IF NOT EXISTS alumni_messages (id INTEGER PRIMARY KEY AUTOINCREMENT, student_name TEXT, alumni_name TEXT, mentor_name TEXT, message TEXT, status TEXT DEFAULT 'New', reply TEXT DEFAULT '')")
    msgs = con.execute("SELECT student_name, alumni_name, message, status FROM alumni_messages WHERE mentor_name=? AND status='Forwarded to Mentor' ORDER BY id DESC", (mentor,)).fetchall()
    con.close()
    html = f"<h1>🔴 Forwarded Student Problems for {mentor}</h1>"
    if not msgs:
        html += "<p>No forwarded problems yet.</p>"
    for m in msgs:
        html += f"<div style='border:2px solid red; padding:12px; margin:10px; border-radius:10px;'><b>Student:</b> {m[0]}<br><b>Forwarded by Alumni:</b> {m[1]}<br><b>Problem:</b> {m[2]}<br><b>Status:</b> {m[3]}</div>"
    html += "<br><a href='/index'>Back to Dashboard</a>"
    return html
if __name__ == '__main__':
    app.run(debug=True)
