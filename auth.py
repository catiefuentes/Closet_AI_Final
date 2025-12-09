from flask import Blueprint, render_template, request, redirect, url_for, session

auth = Blueprint("auth", __name__)

USERS = {
    "demo": "password"
}

@auth.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        if username in USERS and USERS[username] == password:
            session["username"] = username
            return redirect(url_for("index"))

        return "Invalid credentials"

    return render_template("login.html")

@auth.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("auth.login"))
