"""Paste an X link, get a WhatsApp sticker (.webp). Needs: python3, ffmpeg. No pip installs."""
import json, os, re, subprocess, tempfile, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

PAGE = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html"), "rb").read()
UA = {"User-Agent": "Mozilla/5.0"}

def fetch(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read()

def find_media(link):
    m = re.search(r"(?:x|twitter)\.com/([^/]+)/status/(\d+)", link)
    if not m:
        raise ValueError("That doesn't look like an X post link.")
    data = json.loads(fetch(f"https://api.fxtwitter.com/{m.group(1)}/status/{m.group(2)}"))
    media = (data.get("tweet") or {}).get("media") or {}
    items = media.get("all") or []
    if not items:
        raise ValueError("No image, GIF or video in that post.")
    it = items[0]
    return it["url"], it.get("type", "photo")

def make_sticker(src, kind):
    d = tempfile.mkdtemp()
    inp = os.path.join(d, "in" + (".mp4" if kind in ("gif", "video") else ".jpg"))
    open(inp, "wb").write(fetch(src))
    out = os.path.join(d, "s.webp")
    animated = kind in ("gif", "video")
    limit = 500_000 if animated else 100_000
    vf = "scale=512:512:force_original_aspect_ratio=decrease:flags=bilinear,pad=512:512:(ow-iw)/2:(oh-ih)/2:color=0x00000000,format=yuva420p"
    for q in (55, 40, 30, 20, 10):
        fps = 12 if q > 30 else 10
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", inp]
        if animated:
            cmd += ["-t", "5", "-vf", f"fps={fps},{vf}", "-loop", "0"]
        else:
            cmd += ["-vf", vf, "-frames:v", "1"]
        cmd += ["-c:v", "libwebp", "-quality", str(q), "-compression_level", "4", "-an", out]
        subprocess.run(cmd, check=True)
        if os.path.getsize(out) <= limit:
            return open(out, "rb").read()
    raise ValueError("Could not shrink it under WhatsApp's size limit.")

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers(); self.wfile.write(PAGE)
        else:
            self.send_error(404)
    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            src, kind = find_media(body.get("url", ""))
            webp = make_sticker(src, kind)
            self.send_response(200); self.send_header("Content-Type", "image/webp")
            self.send_header("Content-Length", str(len(webp))); self.end_headers(); self.wfile.write(webp)
        except Exception as e:
            msg = str(e) if isinstance(e, ValueError) else "Something failed fetching or converting that post."
            self.send_response(400); self.send_header("Content-Type", "text/plain"); self.end_headers(); self.wfile.write(msg.encode())

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"Open http://localhost:{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
