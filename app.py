from flask import Flask, render_template, request, redirect, Response, flash
import sqlite3
import random
import re
import os
import json
import calendar
import dateparser
import statistics
import csv
import io
from dateparser.search import search_dates
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'super_secret_dev_key')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'reminders.db')

# -------------------------
# DATABASE
# -------------------------

def init_db():

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS reminders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task TEXT NOT NULL,
            reminder_time TEXT NOT NULL,
            priority TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            category TEXT DEFAULT 'Personal'
        )
    ''')

    # Migration: add category column to existing DB if missing
    try:
        c.execute("ALTER TABLE reminders ADD COLUMN category TEXT DEFAULT 'Personal'")
        conn.commit()
    except Exception:
        pass

    # Migration: add completed_time column to existing DB if missing
    try:
        c.execute("ALTER TABLE reminders ADD COLUMN completed_time TEXT")
        conn.commit()
    except Exception:
        pass

    conn.commit()
    conn.close()

init_db()

# -------------------------
# QUOTES
# -------------------------

quotes = [
    "Small progress is still progress 🚀",
    "Discipline beats motivation 🔥",
    "Stay consistent ✨",
    "Keep pushing forward 💡",
    "Done is better than perfect 🎯",
    "One task at a time 🧩",
    "Your future self will thank you 🌟"
]

def get_quote():
    return random.choice(quotes)

# -------------------------
# AI MESSAGE  (GPT-powered with fallback)
# -------------------------

def generate_ai_message(total_tasks, completed_tasks, task_list=None):

    # --- Rule-based fallback ---
    if total_tasks == 0:
        return "Start by adding your first reminder 🚀"
    ratio = completed_tasks / total_tasks if total_tasks > 0 else 0
    if completed_tasks >= 5 or ratio >= 0.8:
        return "Amazing productivity today! You're crushing it 🔥"
    if ratio >= 0.5:
        return "Great progress! More than halfway done ✅"
    if completed_tasks == 0:
        return "You have pending tasks. Let's get started 💡"
    return "You're doing well — keep the momentum going ⚡"

# -------------------------
# CATEGORY DETECTION
# -------------------------

def detect_category(text):

    text = text.lower()

    if any(w in text for w in [
        "work", "meeting", "office", "project", "client",
        "boss", "email", "report", "presentation", "deadline"
    ]):
        return "Work"

    if any(w in text for w in [
        "gym", "doctor", "health", "medicine", "exercise",
        "workout", "hospital", "pills", "yoga", "run", "jog"
    ]):
        return "Health"

    if any(w in text for w in [
        "study", "learn", "read", "exam", "homework",
        "assignment", "class", "lecture", "revision", "test"
    ]):
        return "Study"

    return "Personal"

# -------------------------
# AI SMART INPUT  (GPT-powered with fallback)
# -------------------------

def parse_natural_input(text):

    # --- Rule-based fallback ---
    original_text = text
    text_lower    = text.lower()
    
    category = detect_category(original_text)

    priority = 'Medium'
    high_keywords = ['urgent', 'asap', 'important', 'critical', 'must', 'immediately', 'emergency', 'top priority']
    low_keywords = ['later', 'sometime', 'when i have time', 'no rush', 'chill', 'whenever', 'low priority']
    
    if any(k in text_lower for k in high_keywords):
        priority = 'High'
    elif any(k in text_lower for k in low_keywords):
        priority = 'Low'

    parsed_results = search_dates(
        text_lower,
        languages=['en'],
        settings={'PREFER_DATES_FROM': 'future'}
    )
    
    parsed_date = parsed_results[-1][1] if parsed_results else None

    reminder_time = (
        parsed_date.strftime('%Y-%m-%dT%H:%M')
        if parsed_date
        else datetime.now().strftime('%Y-%m-%dT%H:%M')
    )

    task = original_text
    for pattern in [
        r'\bremind me to\b', r'\bremind me\b', r'\btomorrow\b',
        r'\btoday\b', r'\bnext\b', r'\bat\b', r'\bpm\b', r'\bam\b',
    ]:
        task = re.sub(pattern, '', task, flags=re.IGNORECASE)
    task = re.sub(r'\d{1,2}:\d{2}', '', task)
    task = re.sub(r'\b\d{1,2}\b', '', task)
    task = ' '.join(task.split())
    if not task:
        task = "Untitled Task"

    return task, reminder_time, priority, category

# -------------------------
# HOME
# -------------------------

@app.route('/')
def home():

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM reminders ORDER BY id DESC")
    reminders = c.fetchall()
    conn.close()

    total_tasks      = len(reminders)
    completed_tasks  = sum(1 for r in reminders if r[4] == 'Completed')
    pending_tasks    = total_tasks - completed_tasks
    productivity_score = int((completed_tasks / total_tasks) * 100) if total_tasks > 0 else 0
    ai_message = generate_ai_message(total_tasks, completed_tasks, task_list=reminders)

    return render_template(
        'index.html',
        reminders=reminders,
        total_tasks=total_tasks,
        completed_tasks=completed_tasks,
        pending_tasks=pending_tasks,
        productivity_score=productivity_score,
        ai_message=ai_message,
        quote=get_quote()
    )

# -------------------------
# ADD REMINDER
# -------------------------

@app.route('/add', methods=['POST'])
def add():

    task          = request.form['task']
    reminder_time = request.form['reminder_time']
    priority      = request.form['priority']
    category      = request.form.get('category', 'Personal')

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        'INSERT INTO reminders(task, reminder_time, priority, category) VALUES (?, ?, ?, ?)',
        (task, reminder_time, priority, category)
    )
    conn.commit()
    conn.close()
    return redirect('/')

# -------------------------
# AI ADD REMINDER
# -------------------------

@app.route('/ai-add', methods=['POST'])
def ai_add():

    user_input = request.form['ai_text']
    task, reminder_time, priority, category = parse_natural_input(user_input)

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        'INSERT INTO reminders(task, reminder_time, priority, category) VALUES (?, ?, ?, ?)',
        (task, reminder_time, priority, category)
    )
    conn.commit()
    conn.close()
    return redirect('/')

# -------------------------
# COMPLETE TASK
# -------------------------

@app.route('/complete/<int:id>')
def complete(id):

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    now_str = datetime.now().strftime('%Y-%m-%dT%H:%M')
    c.execute("UPDATE reminders SET status='Completed', completed_time=? WHERE id=?", (now_str, id))
    conn.commit()
    conn.close()
    return redirect('/')

# -------------------------
# DELETE TASK
# -------------------------

@app.route('/delete/<int:id>')
def delete(id):

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM reminders WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect('/')

# -------------------------
# EDIT REMINDER
# -------------------------

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
def edit(id):

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    if request.method == 'POST':
        task          = request.form['task']
        reminder_time = request.form['reminder_time']
        priority      = request.form['priority']
        category      = request.form.get('category', 'Personal')
        c.execute(
            "UPDATE reminders SET task=?, reminder_time=?, priority=?, category=? WHERE id=?",
            (task, reminder_time, priority, category, id)
        )
        conn.commit()
        conn.close()
        return redirect('/')

    c.execute("SELECT * FROM reminders WHERE id=?", (id,))
    reminder = c.fetchone()
    conn.close()

    return render_template('edit.html', reminder=reminder)

# -------------------------
# CLEAR COMPLETED
# -------------------------

@app.route('/clear-completed')
def clear_completed():

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM reminders WHERE status='Completed'")
    conn.commit()
    conn.close()
    return redirect('/')

# -------------------------
# EXPORT CSV
# -------------------------

@app.route('/export')
def export():

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM reminders')
    data = c.fetchall()
    conn.close()

    def generate():
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['ID', 'Task', 'Time', 'Priority', 'Status', 'Category'])
        yield output.getvalue()
        output.truncate(0)
        output.seek(0)
        
        for row in data:
            cat = row[5] if len(row) > 5 and row[5] else 'Personal'
            writer.writerow([row[0], row[1], row[2], row[3], row[4], cat])
            yield output.getvalue()
            output.truncate(0)
            output.seek(0)

    return Response(
        generate(),
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment; filename=reminders.csv'}
    )

# -------------------------
# ANALYTICS
# -------------------------

@app.route('/analytics')
def analytics():

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM reminders")
    reminders = c.fetchall()
    conn.close()

    total     = len(reminders)
    completed = sum(1 for r in reminders if r[4] == 'Completed')
    pending   = total - completed
    score     = int((completed / total) * 100) if total > 0 else 0

    priority_counts  = {'High': 0, 'Medium': 0, 'Low': 0}
    category_counts  = {}

    from datetime import timedelta
    now = datetime.now()
    heatmap_data = {}
    for i in range(59, -1, -1):
        d = (now - timedelta(days=i)).strftime('%Y-%m-%d')
        heatmap_data[d] = 0

    for r in reminders:
        p = r[3]
        if p in priority_counts:
            priority_counts[p] += 1
        cat = r[5] if len(r) > 5 and r[5] else 'Personal'
        category_counts[cat] = category_counts.get(cat, 0) + 1
        
        if r[4] == 'Completed' and len(r) > 6 and r[6]:
            date_str = r[6][:10]
            if date_str in heatmap_data:
                heatmap_data[date_str] += 1

    return render_template(
        'analytics.html',
        total=total,
        completed=completed,
        pending=pending,
        score=score,
        priority_counts=priority_counts,
        category_counts=category_counts,
        heatmap_data=heatmap_data
    )

# -------------------------
# CALENDAR VIEW
# -------------------------

@app.route('/calendar')
@app.route('/calendar/<int:year>/<int:month>')
def calendar_view(year=None, month=None):

    now = datetime.now()

    if year is None:
        year = now.year
    if month is None:
        month = now.month

    cal        = calendar.monthcalendar(year, month)
    month_name = calendar.month_name[month]

    # Previous / next month navigation
    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1

    if month == 12:
        next_year, next_month = year + 1, 1
    else:
        next_year, next_month = year, month + 1

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM reminders")
    all_reminders = c.fetchall()
    conn.close()

    # Map reminders by day number
    reminders_by_day = {}
    for r in all_reminders:
        try:
            dt = datetime.strptime(r[2][:16], "%Y-%m-%dT%H:%M")
            if dt.year == year and dt.month == month:
                reminders_by_day.setdefault(dt.day, []).append(r)
        except Exception:
            pass

    today_day = now.day if (now.year == year and now.month == month) else -1

    return render_template(
        'calendar.html',
        cal=cal,
        year=year,
        month=month,
        month_name=month_name,
        prev_year=prev_year,
        prev_month=prev_month,
        next_year=next_year,
        next_month=next_month,
        reminders_by_day=reminders_by_day,
        today_day=today_day
    )

# -------------------------
# CATEGORIES
# -------------------------

CATEGORY_LIST = ['Work', 'Personal', 'Health', 'Study', 'Other']

@app.route('/categories')
@app.route('/categories/<cat_filter>')
def categories(cat_filter=None):

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    if cat_filter and cat_filter in CATEGORY_LIST:
        c.execute(
            "SELECT * FROM reminders WHERE category=? ORDER BY id DESC",
            (cat_filter,)
        )
    else:
        c.execute("SELECT * FROM reminders ORDER BY id DESC")
        cat_filter = None

    reminders = c.fetchall()
    conn.close()

    # Count per category for badges
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    cat_counts = {}
    for cat in CATEGORY_LIST:
        c.execute("SELECT COUNT(*) FROM reminders WHERE category=?", (cat,))
        cat_counts[cat] = c.fetchone()[0]
    conn.close()

    return render_template(
        'categories.html',
        reminders=reminders,
        cat_filter=cat_filter,
        category_list=CATEGORY_LIST,
        cat_counts=cat_counts
    )

# -------------------------
# HISTORY
# -------------------------

@app.route('/history')
def history():

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT * FROM reminders WHERE status='Completed' ORDER BY id DESC")
    completed = c.fetchall()
    conn.close()

    return render_template('history.html', completed=completed)


# -------------------------
# RUN APP
# -------------------------

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080, debug=True)