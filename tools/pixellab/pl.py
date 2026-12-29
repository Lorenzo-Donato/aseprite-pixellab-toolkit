"""Cliente PixelLab v2. Credencial: nunca fica aqui.
Defina PIXELLAB_API (ex.: http://127.0.0.1:8777 de um relay local) ou PIXELLAB_TOKEN no ambiente."""
import base64, io, json, os, time, urllib.request, urllib.error, threading
from PIL import Image
API = os.environ.get("PIXELLAB_API", "http://127.0.0.1:8777"); TOK = os.environ.get("PIXELLAB_TOKEN")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")); RAW = os.path.join(ROOT, "art_src"); os.makedirs(RAW, exist_ok=True)
LOG = os.path.join(RAW, "manifest.jsonl"); _l = threading.Lock()

def call(m, path, body=None, raw=False, tries=6):
    for t in range(tries):
        h = {"Content-Type": "application/json", "User-Agent": "game-tools"}
        if TOK: h["Authorization"] = "Bearer " + TOK
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, json.dumps(body).encode() if body is not None else None, h, method=m), timeout=300) as r: d = r.read()
            return d if raw else json.loads(d)
        except urllib.error.HTTPError as e:
            s = e.read().decode(errors="replace")[:600]
            if e.code in (429, 423, 599, 502, 503, 504) and t < tries - 1: time.sleep(8 + 8 * t); continue
            raise RuntimeError(f"{e.code} {path}: {s}")

def wait(job, tmax=900):
    t0 = time.time(); n = 5
    while time.time() - t0 < tmax:
        r = call("GET", f"/background-jobs/{job}")
        if r["status"] == "completed": return r
        if r["status"] in ("failed", "cancelled", "error"): raise RuntimeError("job " + json.dumps(r)[:500])
        time.sleep(n); n = min(n + 1, 10)
    raise TimeoutError(job)

def b64(im):
    b = io.BytesIO(); im.save(b, "PNG"); return {"type": "base64", "base64": base64.b64encode(b.getvalue()).decode(), "format": "png"}
def unb64(o):
    s = o["base64"] if isinstance(o, dict) else o
    if s.startswith("data:"): s = s.split(",", 1)[1]
    d = base64.b64decode(s)
    if isinstance(o, dict) and o.get("type") == "rgba_bytes": return Image.frombytes("RGBA", (o["width"], len(d) // 4 // o["width"]), d)
    return Image.open(io.BytesIO(d)).convert("RGBA")
def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "game-tools"}), timeout=120) as r: return r.read()
def log(**k):
    with _l, open(LOG, "a") as f: f.write(json.dumps(dict(ts=time.strftime("%F %T"), **k), ensure_ascii=False) + "\n")
def bal(): return call("GET", "/balance")["subscription"]["generations"]
