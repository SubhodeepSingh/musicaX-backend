from flask import Flask, request, jsonify, Response, send_file
from flask_cors import CORS
import yt_dlp
import requests
import io

app = Flask(__name__)
CORS(app)

# ----------------------------------------
# 1. SEARCH YOUTUBE
# ----------------------------------------
@app.route("/search", methods=["GET"])
def search_song():
    query = request.args.get("q")
    if not query:
        return jsonify({"error": "Missing search query"}), 400

    search_url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}+audio"
    
    try:
        ydl_opts = {"quiet": True, "extract_flat": "in_playlist"}
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            result = ydl.extract_info(search_url, download=False)
        
        # Pick the first result that actually has an ID
        for entry in result.get("entries", []):
            if entry and entry.get("id"):
                video_id = entry["id"]
                return jsonify({
                    "video_id": video_id,
                    "title": entry.get("title", "")
                })
        
        return jsonify({"error": "No video found"}), 404

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ----------------------------------------
# 2. EXTRACT AUDIO STREAM URL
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
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            audio_url = info["url"]

        return jsonify({
            "audio_url": audio_url,
            "title": info.get("title", "")
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ----------------------------------------
# 3. PROXY (IMPORTANT FOR PLAYBACK)
# ----------------------------------------
@app.route("/proxy")
def proxy_audio():
    target_url = request.args.get("url")
    if not target_url:
        return "Missing URL", 400

    try:
        r = requests.get(target_url, stream=True)
        return Response(
            r.iter_content(chunk_size=1024),
            content_type="audio/mpeg"
        )
    except:
        return "Proxy failed", 500

# ----------------------------------------
# RUN
# ----------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
