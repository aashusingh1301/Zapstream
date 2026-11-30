import importlib.util as iu
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request

os.chdir(os.path.dirname(os.path.abspath(__file__)))
PORT = 8000

with socket.socket() as s:
    if s.connect_ex(("127.0.0.1", PORT)) == 0:
        print("ZapStream backend is already running on port", PORT)
        sys.exit(0)

need = {"fastapi": "fastapi", "uvicorn": "uvicorn", "yt_dlp": "yt-dlp"}
pkgs = [p for m, p in need.items() if iu.find_spec(m) is None]
if not shutil.which("ffmpeg") and iu.find_spec("imageio_ffmpeg") is None:
    pkgs.append("imageio-ffmpeg")

# yt-dlp breaks often as sites change, so refresh it once a week
stamp = ".ytdlp_stamp"
if not pkgs and (not os.path.exists(stamp) or time.time() - os.path.getmtime(stamp) > 7 * 86400):
    pkgs.append("yt-dlp")

if pkgs:
    print("Installing/updating:", ", ".join(pkgs))
    subprocess.call([sys.executable, "-m", "pip", "install", "-U", *pkgs])
    open(stamp, "w").write("ok")

OLLAMA = "http://127.0.0.1:11434"


def wanted_model():
    m = os.environ.get("OLLAMA_MODEL")
    if not m and os.path.exists(".env"):
        for line in open(".env", encoding="utf-8"):
            if line.strip().startswith("OLLAMA_MODEL="):
                m = line.split("=", 1)[1].strip().strip('"')
    return m or "llama3.2"


def ensure_model():
    model = wanted_model()
    names = []
    for _ in range(120):  # wait up to ~10 minutes for Ollama to start
        try:
            with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=2) as r:
                names = [m["name"] for m in json.loads(r.read()).get("models", [])]
            break
        except Exception:
            time.sleep(5)
    else:
        print("Ollama not found. Open the Ollama app to enable AI notes.")
        return
    if any(n == model or n.split(":")[0] == model for n in names):
        print("AI model ready:", model)
        return
    print(f"Downloading AI model '{model}' (about 2 GB, one time). Please wait...")
    try:
        body = json.dumps({"model": model, "name": model, "stream": False}).encode()
        req = urllib.request.Request(OLLAMA + "/api/pull", body, {"content-type": "application/json"})
        urllib.request.urlopen(req, timeout=3600).read()
        print("AI model downloaded:", model)
    except Exception as e:
        print("Model download failed:", e)


threading.Thread(target=ensure_model, daemon=True).start()

import uvicorn
uvicorn.run("backend:app", host="127.0.0.1", port=PORT)