"""Local HTTP transport shared by the desktop window and the Cloud preview."""
import argparse
import json
import mimetypes
import os
import platform
import queue
import re
import shutil
import sqlite3
import subprocess
import tempfile
import threading
import urllib.parse
import uuid
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image

from . import ai, asset_providers, resource_preview, video3d
from .asset_library import Library
from .engine import FORMATS, MEDIA_ID, dependencies, dimensions, frame, parse_source, piper_model, png, project
from .render import Cancelled, Render

ROOT = Path(__file__).resolve().parents[1]
DEMO_SLUGS = ("saryquest", "trilhume", "sinal-de-valor")
IMAGE_EXT = {"png", "jpg", "jpeg", "webp"}
VIDEO_FORMATS = {"mp4": "mov", "mov": "mov", "mkv": "matroska", "webm": "matroska"}
AUDIO_FORMATS = {"wav": "wav", "mp3": "mp3", "ogg": "ogg", "flac": "flac", "m4a": "mov"}
JOB_ID = re.compile(r"[a-f0-9]{32}")
Image.MAX_IMAGE_PIXELS = 32_000_000


def demo(slug):
    if slug not in DEMO_SLUGS:
        raise ValueError("Projeto demonstrativo desconhecido.")
    return project(json.loads((ROOT / "demos" / slug / "projeto.sary").read_text(encoding="utf-8")))


class Store:
    def __init__(self, folder):
        self.folder = folder.resolve()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.db = self.folder / "workspace.sqlite"
        self.media = self.folder / "media"
        self.output = self.folder / "exports"
        self.media.mkdir(exist_ok=True)
        self.output.mkdir(exist_ok=True)
        self.resources = Library(self.folder / "resources")
        self.voice_slots = threading.BoundedSemaphore(2)
        self.lock = threading.RLock()
        self.tasks = queue.Queue()
        self.events = {}
        with self.connect() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY, data TEXT, updated TEXT DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS revisions(id INTEGER PRIMARY KEY, project TEXT, data TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY, name TEXT, kind TEXT, duration REAL, license TEXT DEFAULT '', favorite INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, title TEXT, format TEXT, height INTEGER, status TEXT, progress REAL,
                    message TEXT, filename TEXT, source TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
                UPDATE jobs SET status='interrompido', message='O aplicativo foi fechado durante esta exportação.'
                WHERE status IN ('renderizando','na fila');
            """)
            if not db.execute("SELECT 1 FROM projects LIMIT 1").fetchone():
                for slug in DEMO_SLUGS:
                    db.execute("INSERT INTO projects(id,data) VALUES (?,?)", (slug, json.dumps(demo(slug))))
        threading.Thread(target=self.worker, daemon=True).start()

    def connect(self):
        db = sqlite3.connect(self.db, factory=ClosingConnection)
        db.row_factory = sqlite3.Row
        return db

    def read_project(self, key):
        with self.connect() as db:
            row = db.execute("SELECT data FROM projects WHERE id=?", (key,)).fetchone()
        if row is None:
            raise FileNotFoundError("Projeto não encontrado.")
        return json.loads(row["data"])

    def save(self, key, data):
        data = project(data)
        for scene in data["scenes"]:
            for slot, resource in scene.get("resources", {}).items():
                if self.resources.get(resource)["kind"] != slot:
                    raise ValueError("O tipo do recurso não corresponde ao item da cena.")
        value = json.dumps(data, ensure_ascii=False)
        with self.lock, self.connect() as db:
            old = db.execute("SELECT data FROM projects WHERE id=?", (key,)).fetchone()
            if old and value != old["data"]:
                db.execute("INSERT INTO revisions(project,data) VALUES (?,?)", (key, old["data"]))
                db.execute("DELETE FROM revisions WHERE project=? AND id NOT IN "
                           "(SELECT id FROM revisions WHERE project=? ORDER BY id DESC LIMIT 100)", (key, key))
            db.execute("INSERT INTO projects(id,data) VALUES (?,?) ON CONFLICT(id) DO UPDATE "
                       "SET data=excluded.data,updated=CURRENT_TIMESTAMP", (key, value))
        return json.loads(value)

    def submit(self, data, fmt, height):
        if fmt not in FORMATS or height not in (360, 720, 1080, 1440, 2160):
            raise ValueError("Formato ou resolução inválidos.")
        return self.enqueue(data, fmt, height)

    def enqueue(self, data, fmt, height):
        key = uuid.uuid4().hex
        filetype = {"png": "zip", "video3d": "mp4"}.get(fmt, fmt)
        with self.lock, self.connect() as db:
            db.execute("INSERT INTO jobs(id,title,format,height,status,progress,message,filename,source) "
                       "VALUES (?,?,?,?,'na fila',0,'Aguardando executor',?,?)",
                       (key, data["title"], fmt, height, f"{key}.{filetype}", json.dumps(data)))
            self.events[key] = threading.Event()
            self.tasks.put(key)
        return key

    def status(self, key, status, progress, message):
        with self.connect() as db:
            db.execute("UPDATE jobs SET status=?,progress=?,message=? WHERE id=?", (status, progress, message, key))

    def job(self, key):
        with self.connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (key,)).fetchone()
        if row is None:
            raise FileNotFoundError("Exportação não encontrada.")
        return row

    def cancel(self, key):
        with self.lock:
            event = self.events.get(key)
            if event:
                event.set()
            if self.job(key)["status"] == "na fila":
                self.status(key, "cancelado", 0, "Cancelado pelo usuário.")

    def generate_video(self, job, event):
        key = job["id"]
        self.status(key, "renderizando", 2, "Consultando o acervo e planejando a cena")
        plan = video3d.resolve(json.loads(job["source"]), self.resources)
        if event.is_set():
            raise Cancelled()
        with self.connect() as db:
            db.execute("UPDATE jobs SET title=? WHERE id=?", (plan["title"], key))
        with tempfile.TemporaryDirectory(dir=self.output, prefix="video3d-") as staging:
            directory = Path(staging)
            output = directory / "animation.mp4"
            renderer = Render({"ratio": "16:9"}, 360, "mp4", self.media, output,
                              lambda p, m: self.status(key, "renderizando", p, m), event)
            video3d.render(renderer, plan, directory, self.resources)
            renderer.check()
            with output.open("rb") as clip:
                asset = self.import_asset(plan["title"] + ".mp4", (output.stat().st_size, clip))
            try:
                renderer.check()
                self.save(key, {"title": plan["title"], "fps": plan["fps"], "captions": False, "scenes": [
                    {"title": plan["title"], "kind": "video", "duration": asset["duration"], "media": asset["id"]}
                ]})
            except Exception:
                with self.connect() as db:
                    db.execute("DELETE FROM assets WHERE id=?", (asset["id"],))
                (self.media / asset["id"]).unlink(missing_ok=True)
                raise
            with self.connect() as db:
                db.execute("UPDATE jobs SET filename=? WHERE id=?", (asset["id"], key))

    def worker(self):
        while True:
            key = self.tasks.get()
            try:
                with self.lock:
                    event = self.events[key]
                    job = self.job(key)
                    if event.is_set():
                        continue
                    self.status(key, "renderizando", 0, "Preparando exportação")
                if job["format"] == "video3d":
                    self.generate_video(job, event)
                else:
                    renderer = Render(json.loads(job["source"]), job["height"], job["format"],
                                      self.media, self.output / job["filename"],
                                      lambda p, m: self.status(key, "renderizando", p, m), event)
                    renderer.run()
                self.status(key, "concluído", 100, "Arquivo disponível")
            except Cancelled:
                self.status(key, "cancelado", 0, "Cancelado pelo usuário.")
            except Exception as error:
                self.status(key, "falhou", 0, str(error))
            finally:
                with self.lock:
                    self.events.pop(key, None)
                self.tasks.task_done()

    def backup(self, folder):
        snapshot = folder / self.db.name
        with self.lock, self.connect() as db, sqlite3.connect(snapshot, factory=ClosingConnection) as target:
            db.backup(target)
            assets = db.execute("SELECT id FROM assets").fetchall()
        archive = folder / "sary-backup.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as bundle:
            bundle.write(snapshot, self.db.name)
            self.resources.backup(bundle)
            for asset in assets:
                key = asset["id"]
                bundle.write(self.media / key, f"media/{key}")
            with self.connect() as db:
                exports = db.execute("SELECT filename FROM jobs WHERE status='concluído'").fetchall()
            for item in exports:
                file = self.output / item["filename"]
                if file.is_file():
                    bundle.write(file, f"exports/{file.name}")
        return archive

    def import_asset(self, name, body):
        extension = Path(name).suffix.lower().lstrip(".")
        kind = "image" if extension in IMAGE_EXT else "video" if extension in VIDEO_FORMATS else "audio"
        fmt = (VIDEO_FORMATS if kind == "video" else AUDIO_FORMATS).get(extension)
        if kind != "image" and not fmt:
            raise ValueError("Formato de mídia não suportado.")
        key = uuid.uuid4().hex + "." + extension
        path = self.media / key
        try:
            with path.open("xb") as output:
                remaining, source = body
                while remaining:
                    chunk = source.read(min(remaining, 1024*1024))
                    if not chunk:
                        raise ValueError("Envio incompleto.")
                    output.write(chunk)
                    remaining -= len(chunk)
            duration = 0
            if kind == "image":
                with Image.open(path, formats=["PNG","JPEG","WEBP"]) as image:
                    if image.width*image.height > Image.MAX_IMAGE_PIXELS:
                        raise ValueError("Imagem grande demais.")
                    image.verify()
            else:
                result = subprocess.run(
                    ["ffprobe", "-v", "error", "-f", fmt, "-protocol_whitelist", "file", "-show_entries",
                     "format=duration:stream=codec_type", "-of", "json", str(path)],
                    capture_output=True, timeout=12, check=True,
                )
                info = json.loads(result.stdout)
                if not any(stream["codec_type"] == kind for stream in info.get("streams", [])):
                    raise ValueError("A mídia não contém a faixa esperada.")
                duration = float(info["format"]["duration"])
                if not 0 < duration <= 86400:
                    raise ValueError("Duração da mídia inválida.")
            with self.connect() as db:
                db.execute("INSERT INTO assets(id,name,kind,duration) VALUES (?,?,?,?)", (key, name, kind, duration))
            return dict(id=key, name=name, kind=kind, duration=duration, license="", favorite=0)
        except Exception:
            path.unlink(missing_ok=True)
            raise


class ClosingConnection(sqlite3.Connection):
    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()


class Handler(BaseHTTPRequestHandler):
    server_version = "SaryEditor/0.1"

    @property
    def store(self):
        return self.server.store

    def endpoint(self):
        return urllib.parse.urlsplit(self.path)

    def send_bytes(self, content, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Content-Type", mime)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(content)

    def response(self, data, status=200):
        self.send_bytes(json.dumps(data, ensure_ascii=False).encode(), "application/json; charset=utf-8", status)

    def file(self, path, download=None):
        if not path.is_file():
            raise FileNotFoundError("Arquivo indisponível.")
        total = path.stat().st_size
        start, end = 0, total-1
        requested = self.headers.get("Range", "")
        if requested:
            match = re.fullmatch(r"bytes=(\d+)-(\d*)", requested)
            if not match or int(match[1]) >= total:
                self.send_error(416)
                return
            start = int(match[1])
            end = min(end, int(match[2])) if match[2] else end
            if end < start:
                self.send_error(416)
                return
        self.send_response(206 if requested else 200)
        self.send_header("Content-Type", mimetypes.guess_type(path.name)[0] or "application/octet-stream")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end-start+1))
        if requested:
            self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
        if download:
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{urllib.parse.quote(download, safe='')}")
        self.end_headers()
        with path.open("rb") as stream:
            stream.seek(start)
            remaining = end-start+1
            while remaining:
                chunk = stream.read(min(remaining, 1024*256))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)

    def handle_errors(self, handler):
        self.connection.settimeout(200)
        try:
            handler()
        except (BrokenPipeError, ConnectionResetError):
            return
        except FileNotFoundError as error:
            self.response({"error": str(error)}, 404)
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, subprocess.SubprocessError) as error:
            self.response({"error": str(error)}, 400)
        except Exception as error:
            self.log_error("Erro: %r", error)
            self.response({"error": "Erro interno no processamento."}, 500)

    def do_GET(self):
        self.handle_errors(self.get)

    def do_POST(self):
        self.handle_errors(self.post)

    def get(self):
        url = self.endpoint()
        route = url.path
        parts = route.strip("/").split("/")
        if route == "/api/projects":
            with self.store.connect() as db:
                rows = db.execute("SELECT id,data FROM projects ORDER BY updated DESC,id").fetchall()
            return self.response([{"id": row["id"], "title": json.loads(row["data"])["title"]} for row in rows])
        if parts[:2] == ["api","projects"] and len(parts) == 3:
            return self.response(self.store.read_project(parts[2]))
        if parts[:2] == ["api","history"] and len(parts) == 3:
            with self.store.connect() as db:
                rows = db.execute("SELECT id,at FROM revisions WHERE project=? ORDER BY id DESC", (parts[2],)).fetchall()
            return self.response([dict(row) for row in rows])
        if route == "/api/generate/poster":
            return self.file(ROOT / "demos" / "aranha-na-arvore" / "poster.jpg")
        if route == "/api/generate/demo":
            return self.file(ROOT / "demos" / "aranha-na-arvore" / "video.mp4")
        if parts[:2] == ["api", "generated-video"] and len(parts) == 3 and JOB_ID.fullmatch(parts[2]):
            job = self.store.job(parts[2])
            if job["status"] != "concluído" or job["format"] != "video3d":
                raise FileNotFoundError("O vídeo ainda não está disponível.")
            return self.file(self.store.media / job["filename"])
        if route == "/api/jobs":
            with self.store.connect() as db:
                jobs = db.execute("SELECT id,title,format,height,status,progress,message,created FROM jobs ORDER BY rowid DESC").fetchall()
            return self.response([dict(row) for row in jobs])
        if parts[:2] == ["api","download"] and len(parts) == 3 and JOB_ID.fullmatch(parts[2]):
            job = self.store.job(parts[2])
            if job["status"] != "concluído":
                raise FileNotFoundError("Exportação indisponível.")
            extension = Path(job["filename"]).suffix
            folder = self.store.media if job["format"] == "video3d" else self.store.output
            return self.file(folder / job["filename"], job["title"] + extension)
        if route == "/api/backup":
            with tempfile.TemporaryDirectory(prefix="backup-", dir=self.store.folder) as folder:
                return self.file(self.store.backup(Path(folder)), "sary-backup.zip")
        if route == "/api/dependencies":
            return self.response(dict(tools=dependencies(), piper_pt=piper_model() is not None, os=platform.system(), cpu=os.cpu_count(),
                                      disk=shutil.disk_usage(self.store.folder).free))
        if route == "/api/models":
            return self.response(ai.models())
        if parts[:2] == ["api", "resources"]:
            return self.get_resources(parts[2:], urllib.parse.parse_qs(url.query))
        if route == "/api/assets":
            with self.store.connect() as db:
                rows = db.execute("SELECT * FROM assets ORDER BY favorite DESC,name COLLATE NOCASE").fetchall()
            return self.response([dict(row) for row in rows])
        if len(parts) == 2 and parts[0] == "media" and MEDIA_ID.fullmatch(parts[1]):
            return self.file(self.store.media / parts[1])
        if parts[0] in ("api", "media"):
            raise FileNotFoundError("Rota desconhecida.")
        web = ROOT / "dist"
        path = (web / route.lstrip("/")).resolve() if route != "/" else web / "index.html"
        if not path.is_relative_to(web):
            raise FileNotFoundError("Arquivo desconhecido.")
        self.file(path)

    def get_resources(self, parts, query):
        library = self.store.resources
        if not parts:
            return self.response([library.public(item) for item in library.entries()])
        if parts == ["search"]:
            offset = int(query.get("offset", ["0"])[0])
            if not 0 <= offset <= 10000:
                raise ValueError("Página de recursos inválida.")
            items, more = asset_providers.search(library.client, query["provider"][0], query["kind"][0],
                                                 query.get("q", [""])[0], offset)
            return self.response({"items": items, "more": more})
        if len(parts) == 2 and parts[0] == "jobs":
            return self.response(library.job(parts[1]))
        if len(parts) == 2 and parts[0] == "preview":
            item = library.get(parts[1])
            return self.file(library.previews / (item["id"] + ".png"))
        if len(parts) == 3 and parts[0] == "file":
            record = library.get(parts[1])
            files = record["files"]
            index = int(parts[2])
            if not 0 <= index < len(files):
                raise FileNotFoundError("Arquivo local não encontrado.")
            return self.file(library.blob(files[index]["blob"]), Path(files[index]["path"]).name)
        if parts == ["export"] or (len(parts) == 2 and parts[0] == "export"):
            items = library.entries() if len(parts) == 1 else [library.get(parts[1])]
            if not items:
                raise ValueError("A biblioteca ainda está vazia.")
            with tempfile.TemporaryDirectory(dir=self.store.folder, prefix="library-") as folder:
                path = Path(folder) / "biblioteca-sary.zip"
                library.export(path, items)
                return self.file(path, path.name)
        raise FileNotFoundError("Rota desconhecida.")

    def post(self):
        route = self.endpoint().path
        origin = self.headers.get("Origin")
        if origin and urllib.parse.urlsplit(origin).netloc not in self.server.allowed_hosts(self.headers.get("Host", "")):
            self.response({"error": "Origem não autorizada."}, 403)
            return
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            self.response({"error": "Origem não autorizada."}, 403)
            return
        length = int(self.headers.get("Content-Length", 0))
        if route == "/api/assets/upload":
            if not 0 < length <= 512*1024*1024 or self.headers.get_content_type() != "application/octet-stream":
                raise ValueError("Envie mídia binária de até 512 MiB.")
            name = urllib.parse.unquote(self.headers.get("X-Asset-Name", ""))
            if not name or len(name) > 180 or "/" in name or "\\" in name:
                raise ValueError("Nome de arquivo inválido.")
            return self.response(self.store.import_asset(name, (length, self.rfile)))
        if not 0 < length <= 1024*1024 or self.headers.get_content_type() != "application/json":
            raise ValueError("Envie um objeto JSON de até 1 MiB.")
        body = json.loads(self.rfile.read(length))
        if not isinstance(body, dict):
            raise ValueError("Envie um objeto JSON.")
        if route == "/api/projects/new":
            key = uuid.uuid4().hex
            data = self.store.save(key, body["data"])
            return self.response({"id": key, "data": data}, 201)
        if route == "/api/projects/save":
            key = body["id"]
            self.store.read_project(key)
            return self.response(self.store.save(key, body["data"]))
        if route == "/api/history/restore":
            key = body["project"]
            with self.store.connect() as db:
                row = db.execute("SELECT data FROM revisions WHERE id=? AND project=?", (body["id"], key)).fetchone()
            if not row:
                raise FileNotFoundError("Revisão indisponível.")
            return self.response(self.store.save(key, json.loads(row["data"])))
        if route == "/api/demo":
            return self.response(demo(body["slug"]))
        if route == "/api/code":
            return self.response(parse_source(body["source"], body["language"]))
        if route == "/api/generate/video":
            request = video3d.request(body)
            video3d.prerequisites()
            return self.response({"id": self.store.enqueue(request, "video3d", 360)}, 202)
        if route == "/api/generate":
            data = ai.generate(body)
            if body.get("select_resources") is True:
                data = ai.select_resources(data, body["model"], self.store.resources.entries())
            return self.response(data)
        if route == "/api/resources/options":
            return self.response(self.store.resources.options(body["provider"], body["identifier"]))
        if route == "/api/resources/download":
            return self.response({"id": self.store.resources.enqueue(body["items"])}, 202)
        if route == "/api/resources/render":
            data = project(body["project"])
            index = body["index"]
            if type(index) is not int or not 0 <= index < len(data["scenes"]):
                raise ValueError("Cena inválida.")
            return self.response(resource_preview.render(self.store, data["scenes"][index].get("resources", {})), 201)
        if route == "/api/resources/select":
            return self.response(ai.select_resources(project(body["project"]), body["model"],
                                                     self.store.resources.entries()))
        if route == "/api/voice/preview":
            fields = ("narration", "voice", "voice_speed", "duration")
            scene = project({"scenes": [{field: body[field] for field in fields}]})["scenes"][0]
            if not scene["narration"]:
                raise ValueError("Escreva a narração da cena antes de ouvir.")
            if not shutil.which("ffmpeg"):
                raise RuntimeError("Instale FFmpeg para ouvir a narração.")
            with self.store.voice_slots, tempfile.TemporaryDirectory(prefix="voice-", dir=self.store.folder) as temp:
                folder = Path(temp)
                render = Render({"ratio": "16:9"}, 360, "wav", self.store.media,
                                folder / "voice.wav", lambda *_: None, threading.Event())
                return self.file(render.audio_scene(scene, folder, 0, scene["duration"]))
        if route == "/api/preview":
            data = project(body["project"])
            scene = data["scenes"][int(body["index"])]
            media = self.store.media / scene["media"] if scene["kind"] == "image" else None
            image = frame(scene, dimensions(data["ratio"], 480), time=min(300, max(0, float(body.get("time", 0)))), image_path=media)
            return self.send_bytes(png(image), "image/png")
        if route == "/api/render":
            return self.response({"id": self.store.submit(project(body["project"]), body["format"], body["height"])}, 202)
        if route == "/api/render/cancel":
            self.store.cancel(body["id"])
            return self.response({"ok": True})
        if route == "/api/render/retry":
            job = self.store.job(body["id"])
            submission = self.store.enqueue if job["format"] == "video3d" else self.store.submit
            return self.response({"id": submission(json.loads(job["source"]), job["format"], job["height"])}, 202)
        if route == "/api/assets/update":
            with self.store.connect() as db:
                db.execute("UPDATE assets SET license=?,favorite=? WHERE id=?",
                           (str(body["license"])[:220], int(bool(body["favorite"])), body["id"]))
            return self.response({"ok": True})
        raise FileNotFoundError("Rota desconhecida.")


class Server(ThreadingHTTPServer):
    def __init__(self, address, store, preview_host=""):
        self.store, self.preview_host = store, preview_host
        super().__init__(address, Handler)

    def allowed_hosts(self, current):
        return {current, self.preview_host}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3000)
    parser.add_argument("--data", type=Path, default=Path(os.environ.get("SARY_DATA", ROOT / ".sary")))
    parser.add_argument("--preview-host", default="")
    parser.add_argument("--desktop", action="store_true")
    args = parser.parse_args()
    if args.desktop:
        try:
            import webview
        except ImportError:
            parser.error("Instale o pacote desktop pywebview seguindo INSTALACAO.md.")
        if args.host != "127.0.0.1":
            parser.error("A janela desktop requer loopback.")
    store = Store(args.data)
    for provider in ("quaternius", "kenney"):
        store.resources.seed_bundled(ROOT / "assets" / provider, provider)
    server = Server((args.host, 0 if args.desktop else args.port), store, args.preview_host)
    try:
        if args.desktop:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            webview.settings["ALLOW_DOWNLOADS"] = True
            webview.create_window("SaryEditor AI", f"http://127.0.0.1:{server.server_port}", width=1430, height=900, min_size=(850, 600))
            webview.start()
            server.shutdown()
        else:
            print(f"SaryEditor AI em http://{args.host}:{server.server_port}", flush=True)
            server.serve_forever()
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
