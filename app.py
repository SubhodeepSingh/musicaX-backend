from flask import Flask, request, jsonify, Response
from flask_cors import CORS
import yt_dlp
import requests
import os
import tempfile

app = Flask(__name__)
CORS(app)

# ----------------------------------------
# HELPER: WRITE COOKIES FROM ENV TO FILE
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
# 2. EXTRACT AUDIO (COOKIES ENABLED)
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
        "ignoreerrors": True,
        "no_warnings": True,
        "cookiefile": cookies_file,
        "extractor_args": {
            "youtube": ["player_client=android"]
        },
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

        if not info or "url" not in info:
            return jsonify({"error": "Audio stream unavailable"}), 200

        return jsonify({
            "audio_url": info["url"],
            "title": info.get("title", "")
        })

    except Exception as e:
        print("yt-dlp error:", e)
        return jsonify({"error": "Audio extraction failed safely"}), 200


# ----------------------------------------
# 3. PROXY AUDIO STREAM
# ----------------------------------------
@app.route("/proxy", methods=["GET"])
def proxy_audio():
    target_url = request.args.get("url")
    if not target_url:
        return jsonify({"error": "Missing URL"}), 400

    try:
        headers = {}
        if "Range" in request.headers:
            headers["Range"] = request.headers["Range"]

        r = requests.get(
            target_url,
            stream=True,
            headers=headers,
            timeout=10
        )

        response = Response(
            r.iter_content(chunk_size=8192),
            status=r.status_code,
            content_type=r.headers.get("Content-Type", "audio/mpeg")
        )

        # 🔑 Forward critical headers
        for h in [
            "Content-Range",
            "Accept-Ranges",
            "Content-Length"
        ]:
            if h in r.headers:
                response.headers[h] = r.headers[h]

        return response

    except Exception as e:
        print("Proxy error:", e)
        return jsonify({"error": "Proxy failed"}), 200



# ----------------------------------------
# RUN (LOCAL ONLY)
# ----------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)

