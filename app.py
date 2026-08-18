from flask import Flask, render_template, request, redirect, session, send_file
import os
import sqlite3
import PyPDF2
import re
import csv

# ML
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

app = Flask(__name__)
app.secret_key = "secret123"

UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER


# -----------------------------
# DATABASE INIT
# -----------------------------
def init_db():

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    # USERS TABLE
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE,
        password TEXT
    )
    """)

    # CANDIDATES TABLE
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS candidates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        email TEXT,
        score INTEGER,
        skills TEXT,
        job_role TEXT
    )
    """)

    conn.commit()
    conn.close()


init_db()


# -----------------------------
# EMAIL EXTRACTION
# -----------------------------
def extract_email(text):

    match = re.findall(
        r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-z]{2,}",
        text
    )

    return match[0] if match else "Not Found"


# -----------------------------
# ML SCORE
# -----------------------------
def ml_score(resume_text, jd_text):

    if not jd_text:
        return 50, "No JD Provided"

    docs = [resume_text, jd_text]

    vectorizer = TfidfVectorizer(stop_words='english')

    tfidf = vectorizer.fit_transform(docs)

    similarity = cosine_similarity(
        tfidf[0:1],
        tfidf[1:2]
    )[0][0]

    score = int(similarity * 100)

    # TOP SKILLS
    features = vectorizer.get_feature_names_out()

    resume_vec = tfidf[0].toarray()[0]

    top_idx = resume_vec.argsort()[-10:]

    skills = [features[i] for i in top_idx]

    return score, ", ".join(skills)


# -----------------------------
# HOME
# -----------------------------
@app.route("/")
def home():
    return redirect("/login")


# -----------------------------
# SIGNUP
# -----------------------------
@app.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        try:

            cursor.execute(
                "INSERT INTO users (email, password) VALUES (?, ?)",
                (email, password)
            )

            conn.commit()
            conn.close()

            return redirect("/login")

        except:

            conn.close()

            return render_template(
                "signup.html",
                error="Email already exists"
            )

    return render_template("signup.html")


# -----------------------------
# LOGIN
# -----------------------------
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")

        conn = sqlite3.connect("database.db")
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE email=? AND password=?",
            (email, password)
        )

        user = cursor.fetchone()

        conn.close()

        if user:

            session["user"] = email

            return redirect("/dashboard")

        else:

            return render_template(
                "login.html",
                error="Invalid Credentials"
            )

    return render_template("login.html")


# -----------------------------
# DASHBOARD
# -----------------------------
@app.route("/dashboard")
def dashboard():

    if "user" not in session:
        return redirect("/login")

    return render_template("dashboard.html")


# -----------------------------
# UPLOAD
# -----------------------------
@app.route("/upload", methods=["POST"])
def upload():

    if "user" not in session:
        return redirect("/login")

    jd_text = request.form.get("jobdesc", "")

    job_role = request.form.get("job_role")

    files = request.files.getlist("resume")

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    for file in files:

        if file.filename == "":
            continue

        filepath = os.path.join(
            app.config["UPLOAD_FOLDER"],
            file.filename
        )

        file.save(filepath)

        text = ""

        # READ PDF
        if file.filename.endswith(".pdf"):

            try:

                with open(filepath, "rb") as f:

                    reader = PyPDF2.PdfReader(f)

                    for page in reader.pages:

                        content = page.extract_text()

                        if content:
                            text += content

            except:

                text = ""

        text = text.lower()

        # EMAIL
        email = extract_email(text)

        # ML SCORE
        score, skills = ml_score(text, jd_text)

        # INSERT
        cursor.execute("""

        INSERT INTO candidates
        (name, email, score, skills, job_role)

        VALUES (?, ?, ?, ?, ?)

        """, (

            "",
            email,
            score,
            skills,
            job_role

        ))

    conn.commit()
    conn.close()

    return redirect("/results")


# -----------------------------
# RESULTS
# -----------------------------
@app.route("/results")
def results():

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    rows = cursor.execute("""

        SELECT
        id,
        email,
        score,
        skills,
        job_role

        FROM candidates

        ORDER BY score DESC

    """).fetchall()

    conn.close()

    candidates = []

    for r in rows:

        candidates.append({

            "id": r[0],
            "email": r[1],
            "score": r[2],
            "skills": r[3],
            "job_role": r[4]

        })

    return render_template(
        "results.html",
        candidates=candidates
    )


# -----------------------------
# DELETE
# -----------------------------
@app.route("/delete/<int:id>")
def delete(id):

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM candidates WHERE id=?",
        (id,)
    )

    conn.commit()
    conn.close()

    return redirect("/results")


# -----------------------------
# DOWNLOAD CSV
# -----------------------------
@app.route("/download")
def download():

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    data = cursor.execute("""

        SELECT
        email,
        score,
        skills,
        job_role

        FROM candidates

    """).fetchall()

    conn.close()

    filename = "report.csv"

    with open(filename, "w", newline="") as f:

        writer = csv.writer(f)

        writer.writerow([
            "Email",
            "Score",
            "Skills",
            "Role"
        ])

        writer.writerows(data)

    return send_file(
        filename,
        as_attachment=True
    )


# -----------------------------
# ADMIN DASHBOARD
# -----------------------------
@app.route("/admin")
def admin():

    conn = sqlite3.connect("database.db")
    cursor = conn.cursor()

    total = cursor.execute(
        "SELECT COUNT(*) FROM candidates"
    ).fetchone()[0]

    selected = cursor.execute(
        "SELECT COUNT(*) FROM candidates WHERE score >= 50"
    ).fetchone()[0]

    rejected = cursor.execute(
        "SELECT COUNT(*) FROM candidates WHERE score < 50"
    ).fetchone()[0]

    rows = cursor.execute("""

        SELECT email, score
        FROM candidates
        ORDER BY score DESC

    """).fetchall()

    conn.close()

    labels = [r[0] for r in rows]
    scores = [r[1] for r in rows]

    return render_template(

        "admin.html",

        total=total,
        selected=selected,
        rejected=rejected,
        labels=labels,
        scores=scores

    )


# -----------------------------
# LOGOUT
# -----------------------------
@app.route("/logout")
def logout():

    session.clear()

    return redirect("/login")


# -----------------------------
# RUN
# -----------------------------
if __name__ == "__main__":

    if not os.path.exists("uploads"):
        os.makedirs("uploads")

    app.run(debug=True)