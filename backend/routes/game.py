from flask import Blueprint, jsonify, request

game_bp = Blueprint("game", __name__)

scores = []

@game_bp.route("/start", methods=["POST"])
def start_game():
    return jsonify({"status": "Game started", "players": request.json.get("players", [])})

@game_bp.route("/score", methods=["POST"])
def add_score():
    data = request.json
    scores.append(data)
    return jsonify({"status": "Score added", "scores": scores})

@game_bp.route("/leaderboard", methods=["GET"])
def leaderboard():
    sorted_scores = sorted(scores, key=lambda x: x["points"], reverse=True)
    return jsonify(sorted_scores)
