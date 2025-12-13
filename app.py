from flask import Flask, request, jsonify, Response
from flask_cors import CORS
import yt_dlp
import requests
import os
import tempfile

app = Flask(__name__)
CORS(app)

# ----------------------------------------
# HELPER: CREATE TEMP COOKIE FILE FROM ENV
# ----------------------------------------
def get_cookies_file():
    cookies = os.environ.get("YTDLP_COOKIES")
    if not cookies:
        return None

    tmp = tempfile.NamedTemporaryFile(delete=False)
    tmp.write(cookies.encode("utf-8"))
    tmp.close()
    return tmp.name


# ----------------------------------------
# HEALTH CHECK
# ----------------------------------------
@app.route("/", methods=["GET"])
def health():
    return jsonify({"status": "MusicaX backend is running"})


# ----------------------------------------
# 1. SEARCH YOUTUBE
# ----------------------------------------
@app.route("/search", methods=["GET"])
def search_song():
    query = request.args.get("q")
    if not query:
        return jsonify({"error": "Missing search query"}), 400

    search_query = f"ytsearch5:{query} audio"

    try:
        ydl_opts = {
            "quiet": True,
            "extract_flat": True,
            "skip_download": True
        }

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            result = ydl.extract_info(search_query, download=False)

        for entry in result.get("entries", []):
            if entry and entry.get("id"):
                return jsonify({
                    "video_id": entry["id"],
                    "title": entry.get("title", "")
                })

        return jsonify({"error": "No video found"}), 200

    except Exception as e:
        print("Search error:", e)
        return jsonify({"error": "Search failed"}), 200


# ----------------------------------------
# 2. EXTRACT AUDIO STREAM (COOKIES ENABLED)
# ----------------------------------------
@app.route("/audio", methods=["GET"])
def get_audio():
    video_id = request.args.get("id")
    if not video_id:
        return jsonify({"error": "Missing video_id"}), 400

    url = f"https://www.youtube.com/watch?v={video_id}"
    cookies_file = get_cookies_file()

    ydl_opts = {
        "format": "bestaudio/best",
        "quiet": True,
        "noplaylist": True,

        # 🔑 prevent Gunicorn crashes
        "ignoreerrors": True,
        "no_warnings": True,

        # 🍪 cookies from Render env
        "cookiefile": cookies_file,

        # 📱 Android client workaround
        "extractor_args": {
            "youtube": ["player_client=android"]
        },

        # 🧠 realistic User-Agent
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Linux; Android 10; Mobile) "
                "AppleWebKit/537.36 Chrome/114.0.0.0 "
                "Mobile Safari/537.36"
            )
        }
    }

    try:
