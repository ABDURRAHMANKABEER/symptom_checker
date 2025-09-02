from flask import Flask, render_template, request, redirect, url_for, session, flash
import requests
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
import os
from dotenv import load_dotenv

# Loading environment variables from .env file
load_dotenv()

app = Flask(__name__)

# Secret key for sessions
app.secret_key = os.getenv("SECRET_KEY", "dev-fallback-key")

# PAYSTACK KEYS 
PAYSTACK_SECRET_KEY = os.getenv("PAYSTACK_SECRET_KEY")
PAYSTACK_PUBLIC_KEY = os.getenv("PAYSTACK_PUBLIC_KEY")

# OpenRouter API
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_MODEL = "openai/gpt-3.5-turbo"

# Pricing config
PRICING = {
    "premium": {
        "label": "Premium",
        "amount": 50000  # in kobo (NGN x100). Change to your desired amount.
    },
    "pro": {
        "label": "Pro",
        "amount": 100000  # in kobo (NGN x100). Change to your desired amount.
    }
}

# --- Database helper ---
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        database=os.getenv("DB_NAME"),
        port=int(os.getenv("DB_PORT", 3306))
    )

# Helper to ensure the payment/subscription tables exist
def ensure_payment_tables():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS payments (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                plan VARCHAR(50),
                amount BIGINT,
                reference VARCHAR(255),
                status VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT,
                plan VARCHAR(50),
                status VARCHAR(20) DEFAULT 'active',
                start_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                end_date TIMESTAMP NULL
            )
        """)
        conn.commit()
    except Exception as e:
        # no crashing — just log to console (viewable in PythonAnywhere error logs)
        print("ensure_payment_tables error:", e)
    finally:
        try:
            cursor.close()
            conn.close()
        except:
            pass

# ---------- ROUTES ----------

@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("symptom_checker"))
    return redirect(url_for("login"))

@app.route("/pricing")
def pricing():
    return render_template("pricing.html", pricing=PRICING)

@app.route("/create_payment", methods=["POST"])
def create_payment():
    # Initialize payment (Paystack) and redirect user to Paystack checkout
    if "user_id" not in session:
        flash("Please login to upgrade your plan.", "error")
        return redirect(url_for("login"))

    plan = request.form.get("plan")
    if not plan or plan not in PRICING:
        flash("Invalid plan selected.", "error")
        return redirect(url_for("pricing"))

    # Get user info (username). Your users table doesn't store email — we use placeholder.
    try:
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT username FROM users WHERE id=%s", (session["user_id"],))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
    except Exception as e:
        flash("Database error while fetching user info.", "error")
        print("create_payment user fetch error:", e)
        return redirect(url_for("pricing"))

    username = user["username"] if user else "user"
    # Use a placeholder email for Paystack; replace with real email if you add email to users table
    email = f"{username}@example.com"

    amount = PRICING[plan]["amount"]  # in kobo (integer)

    # Build payload for Paystack initialize
    callback = url_for("payment_callback", _external=True)
    payload = {
        "email": email,
        "amount": amount,
        "callback_url": callback,
        "metadata": {
            "user_id": session["user_id"],
            "plan": plan
        }
    }

    headers = {
        "Authorization": f"Bearer {PAYSTACK_SECRET_KEY}",
        "Content-Type": "application/json"
    }

    try:
        r = requests.post(
            "https://api.paystack.co/transaction/initialize",
            json=payload,
            headers=headers,
            timeout=15
        )
    except Exception as e:
        flash("Payment initialization failed (network). Try again.", "error")
        print("create_payment request error:", e)
        return redirect(url_for("pricing"))

    if r.status_code in (200, 201):
        data = r.json()
        # redirect to Paystack authorization_url for user to complete payment
        auth_url = data.get("data", {}).get("authorization_url")
        if auth_url:
            return redirect(auth_url)
        else:
            flash("Payment initialization error: missing auth URL.", "error")
            print("create_payment missing auth url:", data)
            return redirect(url_for("pricing"))
    else:
        # show Paystack error
        try:
            err = r.json()
        except:
            err = r.text
        flash("Payment initialization failed. Try again.", "error")
        print("create_payment paystack error:", r.status_code, err)
        return redirect(url_for("pricing"))

@app.route("/payment_callback")
def payment_callback():
    # Paystack will redirect the user here with ?reference=...
    reference = request.args.get("reference")
    if not reference:
        flash("Payment reference missing.", "error")
        return redirect(url_for("pricing"))

    headers = {
        "Authorization": f"Bearer {PAYSTACK_SECRET_KEY}"
    }
    verify_url = f"https://api.paystack.co/transaction/verify/{reference}"

    try:
        r = requests.get(verify_url, headers=headers, timeout=15)
    except Exception as e:
        flash("Payment verification failed (network).", "error")
        print("payment_callback verify request error:", e)
        return redirect(url_for("pricing"))

    if r.status_code != 200:
        flash("Payment verification failed. Try again.", "error")
        print("payment_callback verification response:", r.status_code, r.text)
        return redirect(url_for("pricing"))

    data = r.json()
    status = data.get("data", {}).get("status")
    amount = data.get("data", {}).get("amount")  # in kobo
    metadata = data.get("data", {}).get("metadata", {})
    plan = metadata.get("plan") or request.args.get("plan") or "unknown"
    user_id = metadata.get("user_id") or session.get("user_id")

    # Ensure tables exist before inserting
    ensure_payment_tables()

    # Log payment & create subscription if successful
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        # insert into payments log
        cursor.execute(
            "INSERT INTO payments (user_id, plan, amount, reference, status) VALUES (%s, %s, %s, %s, %s)",
            (user_id, plan, amount, reference, status)
        )

        # If transaction successful, upsert subscription (simple approach)
        if status == "success":
            # Deactivate any existing subscription for the user (simple logic)
            cursor.execute(
                "UPDATE subscriptions SET status='cancelled', end_date=NOW() WHERE user_id=%s AND status='active'",
                (user_id,)
            )
            # Create new subscription record
            cursor.execute(
                "INSERT INTO subscriptions (user_id, plan, status) VALUES (%s, %s, %s)",
                (user_id, plan, "active")
            )

        conn.commit()
    except Exception as e:
        # don't crash the app; surface friendly message
        flash("Payment recorded but DB update failed. Contact admin.", "error")
        print("payment_callback DB error:", e, "verify data:", data)
        try:
            cursor.close()
            conn.close()
        except:
            pass
        return redirect(url_for("symptom_checker"))
    finally:
        try:
            cursor.close()
            conn.close()
        except:
            pass

    if status == "success":
        flash("Payment successful! Your plan has been upgraded.", "success")
    else:
        flash(f"Payment status: {status}. If you believe this is an error, contact support.", "info")

    return redirect(url_for("symptom_checker"))


# ---------- Existing routes retained with DB-per-request pattern ----------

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
                        "You are Dr. UMMI, a compassionate and knowledgeable virtual health assistant. "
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
