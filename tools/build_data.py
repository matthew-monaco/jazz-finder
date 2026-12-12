#!/usr/bin/env python3
"""Build data/recordings.json from MusicBrainz (resumable; responses cached in ./cache).

Usage:  python tools/build_data.py tools/artists.txt --per-artist 150 --snowball --max-artists 300
artists.txt = one musician name per line (leaders, singers, sidemen...).
Rate limit: 1 request/second (MusicBrainz rule), so ~3,500 recordings per hour.
"""
import argparse, hashlib, json, os, time, requests

UA = "JazzFinder/0.1 ( matthew.t.monaco@gmail.com )"   # MusicBrainz requires a real contact
BASE = "https://musicbrainz.org/ws/2"
S = requests.Session(); S.headers["User-Agent"] = UA
os.makedirs("cache", exist_ok=True)
last = 0.0

def mb(path, **params):
    global last
    params["fmt"] = "json"
    key = hashlib.md5((path + json.dumps(params, sort_keys=True)).encode()).hexdigest()
    f = f"cache/{key}.json"
    if os.path.exists(f):
        return json.load(open(f))
    for _ in range(6):
        time.sleep(max(0, 1.05 - (time.time() - last))); last = time.time()
        r = S.get(f"{BASE}/{path}", params=params, timeout=60)
        if r.status_code in (429, 503):
            time.sleep(5); continue
        r.raise_for_status()
        json.dump(r.json(), open(f, "w"))
        return r.json()
    raise RuntimeError("MusicBrainz kept refusing: " + path)

def find_artist(name):
    a = mb("artist", query=f'artist:"{name}"', limit=1).get("artists", [])
    return a[0]["id"] if a and a[0].get("score", 0) >= 90 else None

def build(d, rec):
    credit = d.get("artist-credit", [])
    perf = [[c["artist"]["name"], "lead"] for c in credit]
    comp, lyr, work = [], [], None
    ids = [c["artist"]["id"] for c in credit]
    for rel in d.get("relations", []):
        t = rel["type"]
        if rel["target-type"] == "artist" and t in ("instrument", "vocal", "performer"):
            role = ", ".join(rel.get("attributes", [])) or ("vocals" if t == "vocal" else "performer")
            perf.append([rel["artist"]["name"], role]); ids.append(rel["artist"]["id"])
        elif rel["target-type"] == "work" and t == "performance":
            w = rel["work"]; work = w["id"]
            for wr in w.get("relations", []):
                if wr["target-type"] != "artist": continue
                if wr["type"] in ("composer", "writer"): comp.append(wr["artist"]["name"])
                elif wr["type"] == "lyricist": lyr.append(wr["artist"]["name"])
    return {
        "id": d["id"], "t": d["title"],
        "a": "".join(c["name"] + c.get("joinphrase", "") for c in credit),
        "y": int((rec.get("first-release-date") or "0000")[:4]) or None,
        "p": perf, "c": sorted(set(comp)), "l": sorted(set(lyr)), "w": work,
        "isrc": rec.get("isrcs", []), "src": ["musicbrainz"],
    }, ids

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("seeds"); ap.add_argument("--per-artist", type=int, default=150)
    ap.add_argument("--max-artists", type=int, default=100); ap.add_argument("--snowball", action="store_true")
    ap.add_argument("--out", default="data/recordings.json")
    a = ap.parse_args()
    queue = [i for i in (find_artist(n.strip()) for n in open(a.seeds) if n.strip()) if i]
    seen, recs = set(), {}
    while queue and len(seen) < a.max_artists:
        aid = queue.pop(0)
        if aid in seen: continue
        seen.add(aid); got = 0; off = 0
        while got < a.per_artist:
            page = mb("recording", artist=aid, inc="artist-credits+isrcs", limit=100, offset=off)
            for rec in page.get("recordings", []):
                if rec["id"] in recs or got >= a.per_artist: continue
                d = mb(f"recording/{rec['id']}", inc="artist-credits+artist-rels+work-rels+work-level-rels+isrcs")
                recs[rec["id"]], ids = build(d, rec); got += 1
                if a.snowball: queue += [i for i in ids if i not in seen]
            off += 100
            if off >= page.get("recording-count", 0): break
        print(f"[{len(seen)}] artist {aid}: {len(recs)} recordings total", flush=True)
        write(recs, a.out)
    write(recs, a.out)

def write(recs, out):
    first = {}                       # composition year is NOT reliably in MusicBrainz:
    for r in recs.values():          # estimate = earliest recording year of the same work in this dataset
        if r["w"] and r["y"]: first[r["w"]] = min(first.get(r["w"], 9999), r["y"])
    rows = [dict(r, yc=first.get(r["w"])) for r in recs.values()]
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(rows, open(out, "w"), separators=(",", ":"), ensure_ascii=False)

if __name__ == "__main__":
    main()
