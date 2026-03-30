
from flask import Flask, render_template, request, redirect, url_for, session, flash
import pickle
import pandas as pd
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
import sqlite3

app = Flask(__name__)
app.secret_key = "your_secret_key"

# Load ML model
with open("diabetes.pkl", "rb") as f:
    model = pickle.load(f)

# base de donnee connection
db = sqlite3.connect("diabetes.db", check_same_thread=False)
db.row_factory = sqlite3.Row 
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS admin (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS predictions (
    cin TEXT PRIMARY KEY,
    name TEXT,
    prenom TEXT,
    pregnancies REAL,
    glucose REAL,
    blood_pressure REAL,
    skin_thickness REAL,
    bmi REAL,
    dpf REAL,
    age REAL,
    result TEXT,
    probability REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

db.commit()
cursor.execute("INSERT OR IGNORE INTO admin (username, password) VALUES (?, ?)", ("doctor1", "doctor123"))
db.commit()

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

# Login route

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        
        
        cursor.execute("SELECT * FROM admin WHERE username=? AND password=?", (username, password))
        user = cursor.fetchone()
        
        if user:
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("predictions"))
        else:
            flash("Invalid username or password")
    
    return render_template("login.html")

# Logout
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

# Home page / prediction
@app.route("/", methods=["GET", "POST"])
def home():
    prediction_text = None
    prob = None
    if request.method == "POST":
        try:
            
            name = request.form["name"]
            prenom = request.form["prenom"]
            cin = request.form["cin"]

            # Prediction data
            data = {
                "Pregnancies": float(request.form["Pregnancies"]),
                "Glucose": float(request.form["Glucose"]),
                "BloodPressure": float(request.form["BloodPressure"]),
                "SkinThickness": float(request.form["SkinThickness"]),
                "BMI": float(request.form["BMI"]),
                "DiabetesPedigreeFunction": float(request.form["DPF"]),
                "Age": float(request.form["Age"])
            }

            df = pd.DataFrame([data])
            prediction = model.predict(df)[0]
            probability = model.predict_proba(df)[0][1]
            result = "Diabetes" if prediction == 1 else "No Diabetes"

            
            cursor.execute("""
              INSERT INTO predictions 
              (cin, name, prenom, pregnancies, glucose, blood_pressure, skin_thickness, bmi, dpf, age, result, probability)
              VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
              ON CONFLICT(cin) DO UPDATE SET
              name=?, prenom=?, pregnancies=?, glucose=?, blood_pressure=?,
              skin_thickness=?, bmi=?, dpf=?, age=?, result=?, probability=?, created_at=CURRENT_TIMESTAMP
              """, (
              cin, name, prenom,
              data["Pregnancies"], data["Glucose"], data["BloodPressure"], data["SkinThickness"], data["BMI"], data["DiabetesPedigreeFunction"], data["Age"],
              result, round(probability,2),

              
              name, prenom,
              data["Pregnancies"], data["Glucose"], data["BloodPressure"], data["SkinThickness"], data["BMI"], data["DiabetesPedigreeFunction"], data["Age"],
              result, round(probability,2)
              ))
            db.commit()
            print("DATA INSERTED")

            

            prediction_text = result
            prob = round(probability,2)

        except Exception as e:  
          prediction_text = "Error in input"

    return render_template("home.html", prediction_text=prediction_text, prob=prob)

# Doctor view all predictions
@app.route("/predictions")
@login_required
def predictions():
    cursor.execute("SELECT * FROM predictions")
    records = cursor.fetchall()
    return render_template("predictions.html", records=records)


if __name__ == "__main__":
    app.run(debug=True)