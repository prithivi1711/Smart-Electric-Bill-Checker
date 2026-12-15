import os
import re
import sqlite3
from datetime import datetime
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

try:
    import pytesseract
    from PIL import Image
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-for-deployment")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
UPLOAD_FOLDER = os.path.join("static", "uploads")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

DB_PATH = "electricity.db"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

# DEMO tariff only. Replace with the current tariff for your electricity provider.
SLABS = [(50, 2.00), (50, 3.00), (100, 4.00), (float("inf"), 6.00)]


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS bills (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            bill_month TEXT NOT NULL,
            units REAL NOT NULL,
            amount REAL NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )""")


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapper


def calculate_bill(units):
    remaining = max(0, float(units))
    total = 0.0
    for block, rate in SLABS:
        used = min(remaining, block)
        total += used * rate
        remaining -= used
        if remaining <= 0:
            break
    return round(total, 2)


def get_user_bills(user_id):
    with db() as conn:
        rows = conn.execute(
            "SELECT id, bill_month, units, amount FROM bills WHERE user_id=? ORDER BY bill_month ASC",
            (user_id,)
        ).fetchall()
    return [dict(row) for row in rows]


@app.route("/")
def home():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 6:
            flash("Enter your name, a valid email and a password of at least 6 characters.", "error")
            return render_template("register.html")
        try:
            with db() as conn:
                conn.execute(
                    "INSERT INTO users(name,email,password) VALUES(?,?,?)",
                    (name, email, generate_password_hash(password))
                )
            flash("Account created. Please log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email address is already registered.", "error")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with db() as conn:
            user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "error")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    bills = get_user_bills(session["user_id"])
    total_units = sum(b["units"] for b in bills)
    total_amount = sum(b["amount"] for b in bills)
    latest = bills[-1] if bills else None
    prediction = round(bills[-1]["amount"] if bills else 0, 2)
    if len(bills) >= 2:
        prediction = round(max(0, bills[-1]["amount"] + (bills[-1]["amount"] - bills[-2]["amount"])), 2)
    return render_template(
        "dashboard.html", name=session.get("name", "User"), bills=bills,
        total_units=round(total_units, 2), total_amount=round(total_amount, 2),
        latest=latest, prediction=prediction
    )


@app.route("/add_bill", methods=["POST"])
@login_required
def add_bill():
    try:
        units = float(request.form.get("units", ""))
        month = request.form.get("bill_month", "").strip()
        datetime.strptime(month, "%Y-%m")
        if units < 0 or units > 100000:
            raise ValueError()
    except (ValueError, TypeError):
        flash("Enter a valid month and a non-negative unit value.", "error")
        return redirect(url_for("dashboard"))

    amount = calculate_bill(units)
    with db() as conn:
        conn.execute(
            "INSERT INTO bills(user_id,bill_month,units,amount,created_at) VALUES(?,?,?,?,?)",
            (session["user_id"], month, units, amount, datetime.now().isoformat(timespec="seconds"))
        )
    flash(f"Bill saved. Estimated energy charge: ₹{amount:.2f}", "success")
    return redirect(url_for("dashboard"))


@app.route("/api/bills")
@login_required
def api_bills():
    return jsonify(get_user_bills(session["user_id"]))


@app.route("/upload_bill", methods=["POST"])
@login_required
def upload_bill():
    file = request.files.get("bill_image")
    if not file or not file.filename:
        flash("Choose a bill image first.", "error")
        return redirect(url_for("dashboard"))
    filename = secure_filename(file.filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in ALLOWED_EXTENSIONS:
        flash("Upload a PNG, JPG, JPEG or WEBP image.", "error")
        return redirect(url_for("dashboard"))

    stored_name = f"user{session['user_id']}_{int(datetime.now().timestamp())}_{filename}"
    path = os.path.join(app.config["UPLOAD_FOLDER"], stored_name)
    file.save(path)

    if not OCR_AVAILABLE:
        flash("Image uploaded, but OCR packages are not installed. Install requirements and Tesseract to scan it. You can enter units manually.", "error")
        return redirect(url_for("dashboard"))

    try:
        extracted = pytesseract.image_to_string(Image.open(path))
        # Look for common labels followed by a number, e.g. 'Units Consumed: 125'
        patterns = [
            r"(?:units?\s*(?:consumed|used)?|consumption)\s*[:\-]?\s*(\d+(?:\.\d+)?)",
            r"(?:kwh)\s*[:\-]?\s*(\d+(?:\.\d+)?)"
        ]
        found = None
        for pattern in patterns:
            match = re.search(pattern, extracted, re.IGNORECASE)
            if match:
                found = float(match.group(1))
                break
        if found is not None and 0 <= found <= 100000:
            session["scanned_units"] = found
            flash(f"OCR found approximately {found:g} units. Check the value and save it using the calculator.", "success")
        else:
            flash("Image uploaded, but units could not be identified. Please enter the units manually.", "error")
    except Exception:
        flash("Could not read this image. Try a clear, well-lit bill photo or enter units manually.", "error")
    return redirect(url_for("dashboard"))


@app.route("/scanned_units")
@login_required
def scanned_units():
    value = session.pop("scanned_units", None)
    return jsonify({"units": value})


init_db()

if __name__ == "__main__":
    app.run(debug=True)
