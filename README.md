# Jazz Finder

Static GitHub Pages site: search jazz recordings by composer, lyricist, performer/sideman (by instrument) and year, and play results through Spotify.

## 1. Build the data (once, locally)
    pip install -r requirements.txt
    # edit UA in tools/build_data.py (put a real contact email), edit tools/artists.txt
    python tools/build_data.py tools/artists.txt --per-artist 150 --snowball --max-artists 300
Output: `data/recordings.json` (resumable; MusicBrainz allows 1 request/second). Commit it.

## 2. Spotify app
1. https://developer.spotify.com/dashboard -> Create app, enable **Web API** and **Web Playback SDK**.
2. Redirect URI: exactly `https://YOUR-USER.github.io/YOUR-REPO/` (trailing slash; use `http://127.0.0.1:8000/` to test locally).
3. Copy the Client ID; click "Connect Spotify" on the site and paste it (stored in your browser only).
Development-mode limits (2026): app owner needs Premium, max 5 authorized users per Client ID. Each listener also needs Premium.

## 3. Publish
Push to GitHub -> Settings -> Pages -> Deploy from branch `main` / root.
Local test: `python -m http.server 8000`
