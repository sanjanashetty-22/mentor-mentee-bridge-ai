from flask import Flask, render_template, request, redirect, session, url_for
import sqlite3, os

app = Flask(__name__, template_folder='../frontend/templates')
app.secret_key = 'secret123'
DB = 'mentor.db'

MCQ = [
    {"q": "What is Python?", "options": ["Language", "Snake", "Car", "Food"], "answer": "Language"},
    {"q": "What does HTML stand for?", "options": ["Hyper Text Markup Language", "High Text Machine Language", "Hyper Tabular Markup Language", "None"], "answer": "Hyper Text Markup Language"},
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
    conn.execute("CREATE TABLE IF NOT EXISTS users (username TEXT PRIMARY KEY, password TEXT, role TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS results (mentee TEXT, score INTEGER, result TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS alumni (name TEXT, skill TEXT, company TEXT)")
    conn.execute("INSERT OR IGNORE INTO alumni VALUES ('Rahul', 'Python', 'Infosys')")
    conn.execute("INSERT OR IGNORE INTO alumni VALUES ('Priya', 'Web Dev', 'Wipro')")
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
            return redirect('/index')
        return "Wrong login! <a href='/login'>Try Again</a>"
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        try:
            conn = get_db()
            conn.execute("INSERT INTO users VALUES (?,?,?)", (request.form['username'], request.form['password'], request.form['role']))
            conn.commit(); conn.close()
            return redirect('/login')
        except:
            return "User already exists! <a href='/signup'>Try Again</a>"
    return render_template('signup.html')

@app.route('/forgot', methods=['GET', 'POST'])
def forgot():
    if request.method == 'POST':
        conn = get_db()
        conn.execute("UPDATE users SET password=? WHERE username=?", (request.form['new_password'], request.form['username']))
        conn.commit(); conn.close()
        return redirect('/login')
    return render_template('forgot.html')

@app.route('/index')
def index():
    if 'username' not in session: return redirect('/login')
    return render_template('index.html')

@app.route('/quiz')
def quiz():
    if 'username' not in session: return redirect('/login')
    return render_template('quiz.html', mcq=MCQ)

@app.route('/submit-quiz', methods=['POST'])
def submit_quiz():
    score = 0
    answers = []
    for i, item in enumerate(MCQ):
        ans = request.form.get(f'q{i}', '')
        answers.append(ans)
        if ans == item['answer']: score += 1
    result = "Excellent!" if score >= 4 else "Good, Keep Practicing!" if score >= 2 else "Need Improvement"
    conn = get_db()
    conn.execute("INSERT INTO results VALUES (?,?,?)", (session.get('username',''), score, result))
    conn.commit(); conn.close()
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

@app.route('/chat')
def chat():
    return render_template('chat.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

if __name__ == '__main__':
    app.run(debug=True)