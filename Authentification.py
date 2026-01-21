from flask import Blueprint, request, redirect, session
from utils import load_json, save_json, hash_password, verify_password

auth_bp = Blueprint("auth", __name__)

@auth_bp.route("/login", methods=["POST"])
def login():
    users = load_json("data/users.json")
    username = request.form["username"]
    password = request.form["password"]

    for u in users:
        if u["username"] == username and verify_password(password, u["password"]):
            session["user"] = u
            return redirect(f"/dashboard/{u['role']}")

    return "Identifiants invalides"

@auth_bp.route("/register", methods=["POST"])
def register():
    users = load_json("data/users.json")

    new_user = {
        "id": len(users) + 1,
        "username": request.form["username"],
        "password": hash_password(request.form["password"]),
        "role": "contact",
        "name": request.form["name"]
    }

    users.append(new_user)
    save_json("data/users.json", users)
    return redirect("/login")
