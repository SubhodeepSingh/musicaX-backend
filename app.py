from flask import Flask, request, jsonify, Response
from flask_cors import CORS
import yt_dlp
import requests

app = Flask(__name__)
CORS(app)

# ----------------------------------------
# HEALTH CHECK (OPTIONAL BUT USEFUL)
# ----------------------------------------
@app.route("/", methods=["GET"])
def health():
    return jsonify({
        "status": "MusicaX backend is running"
    })


# ----------------------------------------
# 1. SEARCH YOUTUBE (STABLE METHOD)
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
# 2. EXTRACT AUDIO STREAM (SAFE VERSION)
# ----------------------------------------
@app.route("/audio", methods=["GET"])
def get_audio():
    video_id = request.args.get("id")
    if not video_id:
        return jsonify({"error": "Missing video_id"}), 400

    url = f"https://www.youtube.com/watch?v={video_id}"

    ydl_opts = {
        "format": "bestaudio/best",
        "quiet": True,
        "noplaylist": True,

        # 🔑 CRITICAL: prevent worker crash
        "ignoreerrors": True,
        "no_warnings": True,

        # 🔑 Android client workaround
        "extractor_args": {
            "youtube": ["player_client=android"]
        },

        # 🔑 Realistic User-Agent
        "http_headers": {
            "User-Agent": (
                "Mozilla/5.0 (Linux; Android 10; Mobile) "
                "AppleWebKit/537.36 Chrome/114.0.0.0 "
                "Mobile Safari/537.36"
            )
        }
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

        # If extraction failed or blocked
        if not info or "url" not in info:
            return jsonify({
                "error": "Audio stream unavailable (blocked by YouTube)"
            }), 200

        return jsonify({
            "audio_url": info["url"],
            "title": info.get("title", "")
        })

    except Exception as e:
        print("yt-dlp handled error:", e)
        return jsonify({
            "error": "Audio extraction failed safely"
        }), 200


# ----------------------------------------
# 3. PROXY AUDIO STREAM (FOR BROWSER)
# ----------------------------------------
@app.route("/proxy", methods=["GET"])
def proxy_audio():
    target_url = request.args.get("url")
    if not target_url:
        return jsonify({"error": "Missing URL"}), 400

    try:
        r = requests.get(
            target_url,
            stream=True,
            timeout=10,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Linux; Android 10; Mobile) "
                    "AppleWebKit/537.36 Chrome/114.0.0.0 "
                    "Mobile Safari/537.36"
                )
            }
        )

        return Response(
            r.iter_content(chunk_size=8192),
            content_type="audio/mpeg",
            headers={
                "Accept-Ranges": "bytes"
            }
        )

    except Exception as e:
        print("Proxy error:", e)
        return jsonify({"error": "Proxy failed"}), 200


# ----------------------------------------
# RUN (LOCAL ONLY)
# ----------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
