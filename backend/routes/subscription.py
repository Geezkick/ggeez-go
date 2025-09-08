from flask import Blueprint, jsonify, request
import os, json
from threading import Lock

subscription_bp = Blueprint("subscription", __name__)
USERS_FILE = os.path.join(os.path.dirname(__file__), "..", "users.json")
_lock = Lock()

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

@subscription_bp.route("/update", methods=["POST"])
def update_subscription():
    data = request.json or {}
    username = data.get("username")
    plan = data.get("plan")
    if not username or not plan:
        return jsonify({"error":"username and plan required"}), 400
    users = _load_users()
    user = users.get(username)
    if not user:
        return jsonify({"error":"user not found"}), 404
    user["subscription"] = plan
    users[username] = user
    _save_users(users)
    return jsonify({"status":"ok", "user": {k:v for k,v in user.items() if k != 'password'}}), 200
