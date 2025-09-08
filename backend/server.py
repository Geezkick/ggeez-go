from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit, join_room, leave_room

app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# In-memory store for demo
players = {}
subscriptions = {}

# --------- Auth Routes ---------
@app.route("/auth/profile", methods=["GET"])
def profile():
    username = request.args.get("username", "Guest")
    return jsonify({"username": username, "balance": 1000, "plan": subscriptions.get(username,"Free")})

# --------- Subscription Route ---------
@app.route("/subscription/update", methods=["POST"])
def update_subscription():
    data = request.get_json()
    username = data.get("username")
    plan = data.get("plan")
    subscriptions[username] = plan
    return jsonify({"success": True})

# --------- Socket.IO ---------
@socketio.on("join")
def handle_join(data):
    username = data.get("username")
    players[username] = {"x":0,"y":0,"score":0}
    emit("players_update", players, broadcast=True)

@socketio.on("move")
def handle_move(data):
    username = data["username"]
    players[username] = data["pos"]
    emit("players_update", players, broadcast=True)

@socketio.on("disconnect")
def handle_disconnect():
    # remove player
    sid = request.sid
    # optional: remove player logic

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
