from flask import Flask, render_template, request, redirect, url_for, session, flash
import requests
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

app = Flask(__name__)

# Secret key for sessions
app.secret_key = os.getenv("SECRET_KEY", "dev-fallback-key")

#PAYSTACK KEYS
PAYSTACK_SECRET_KEY = os.getenv("PAYSTACK_SECRET_KEY")
PAYSTACK_PUBLIC_KEY = os.getenv("PAYSTACK_PUBLIC_KEY")

# OpenRouter API
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = "openai/gpt-3.5-turbo"  # you can change to llama, mistral, etc.


# --- Database helper ---
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
    )


# ---------- ROUTES ----------

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("symptom_checker"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = generate_password_hash(request.form["password"])

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO users (username, password) VALUES (%s, %s)",
                (username, password),
            )
            conn.commit()
            flash("Account created successfully! Please login.", "success")
            return redirect(url_for("login"))
        except:
            flash("Username already exists! Try another one.", "error")
            return redirect(url_for("register"))
        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            flash("Login successful!", "success")
            return redirect(url_for("symptom_checker"))
        else:
            flash("Invalid credentials! Please try again.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))


@app.route("/symptom_checker", methods=["GET", "POST"])
def symptom_checker():
    if "user_id" not in session:
        flash("Please login first!", "error")
        return redirect(url_for("login"))

    result = ""
    if request.method == "POST":
        symptoms = request.form["symptoms"]

        # OpenRouter API call
        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": OPENROUTER_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are Dr. Aida, a compassionate and knowledgeable virtual health assistant. "
                        "When users describe their symptoms, respond in a clear, empathetic, and human tone. "
                        "Your response should include:\n"
                        "- A short reassuring introduction.\n"
                        "- Possible health conditions listed in bullet points, each with a brief explanation.\n"
                        "- Simple, safe self-care steps the user could try *at home*, if appropriate.\n"
                        "- A strong reminder that this is not a diagnosis, and that they must consult a qualified medical doctor for accurate evaluation.\n\n"
                        "Be helpful, warm, and professional. If symptoms could indicate something urgent, gently suggest seeking medical attention promptly."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"A patient is reporting the following symptoms: {symptoms}. "
                        "What possible conditions should they be aware of, and what safe steps could they take while waiting to see a doctor?"
                    ),
                },
            ]
        }


        response = requests.post("https://openrouter.ai/api/v1/chat/completions",  headers=headers, json=payload)

        if response.status_code == 200:
            data = response.json()
            try:
                result = data["choices"][0]["message"]["content"]
            except Exception as e:
                result = f"Parse error: {e}, raw={data}"
        else:
            result = f"API error {response.status_code}: {response.text}"

        # Save to DB
        conn = get_db_connection()
        cursor = conn.cursor()
        sql = "INSERT INTO symptom_history (user_id, symptoms, result) VALUES (%s, %s, %s)"
        cursor.execute(sql, (session["user_id"], symptoms, result))
        conn.commit()
        cursor.close()
        conn.close()

    return render_template("index.html", result=result)


@app.route("/history")
def history():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(
        "SELECT symptoms, result, created_at FROM symptom_history WHERE user_id=%s ORDER BY created_at DESC",
        (session["user_id"],),
    )
    history_data = cursor.fetchall()
    cursor.close()
    conn.close()

    return render_template("history.html", history=history_data)


if __name__ == "__main__":
    app.run(debug=True)
