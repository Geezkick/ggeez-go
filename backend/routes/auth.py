from flask import Blueprint, jsonify, request
import os
import json
from threading import Lock

auth_bp = Blueprint("auth", __name__)
USERS_FILE = os.path.join(os.path.dirname(__file__), "..", "users.json")
_lock = Lock()

DEFAULT_USER_TEMPLATE = {
    "username": "",
    "password": "",
    "balance": 500,
    "subscription": "Free",
    "high_score": 0,
    "settings": {
        "sound": True,
        "difficulty": "Medium",
        "theme": "ACCENT"
    }
}

def _load_users():
    if not os.path.exists(USERS_FILE):
        return {}
    try:
        with open(USERS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}

def _save_users(users):
    with _lock:
        with open(USERS_FILE, "w") as f:
            json.dump(users, f, indent=2)

@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.json or {}
    username = data.get("username")
    password = data.get("password", "")
    if not username:
        return jsonify({"error": "username required"}), 400
    users = _load_users()
    if username in users:
        return jsonify({"error": "user exists"}), 400
    user = DEFAULT_USER_TEMPLATE.copy()
    user["username"] = username
    user["password"] = password
    # merge optional fields (balance, subscription)
    if "balance" in data:
        user["balance"] = data["balance"]
    if "subscription" in data:
        user["subscription"] = data["subscription"]
    users[username] = user
    _save_users(users)
    return jsonify({"status": "ok", "user": {k:v for k,v in user.items() if k != "password"}}), 201

@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.json or {}
    username = data.get("username")
    password = data.get("password", "")
    if not username:
        return jsonify({"error": "username required"}), 400
    users = _load_users()
    user = users.get(username)
    if not user or user.get("password") != password:
        return jsonify({"error": "invalid credentials"}), 401
    return jsonify({"status": "ok", "user": {k:v for k,v in user.items() if k != "password"}}), 200

@auth_bp.route("/profile", methods=["GET"])
def get_profile():
    username = request.args.get("username")
    if not username:
        return jsonify({"error":"username query param required"}), 400
    users = _load_users()
    user = users.get(username)
    if not user:
        return jsonify({"error":"not found"}), 404
    return jsonify({k:v for k,v in user.items() if k != "password"}), 200

@auth_bp.route("/profile/update", methods=["POST"])
def update_profile():
    data = request.json or {}
    username = data.get("username")
    if not username:
        return jsonify({"error":"username required"}), 400
    users = _load_users()
    user = users.get(username)
    if not user:
        return jsonify({"error":"user not found"}), 404
    # allow updates for balance, subscription, high_score, settings
    for key in ("balance", "subscription", "high_score"):
        if key in data:
            user[key] = data[key]
    if "settings" in data and isinstance(data["settings"], dict):
        user.setdefault("settings", {}).update(data["settings"])
    users[username] = user
    _save_users(users)
    return jsonify({"status":"ok", "user": {k:v for k,v in user.items() if k != "password"}}), 200
