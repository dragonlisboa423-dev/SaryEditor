"""Persistent catalog, download queue and portable ZIP packages for provider assets."""
import hashlib
import io
import json
import queue
import re
import shutil
import tempfile
import threading
import uuid
import zipfile
from pathlib import Path, PurePosixPath, PureWindowsPath

from PIL import Image

from . import asset_providers as providers

RESOURCE_ID = re.compile(r"[a-f0-9]{32}")
BLOB_ID = re.compile(r"[a-f0-9]{64}")
MAX_BATCH = 12
MAX_VARIANT = 2 * providers.MAX_FILE


def safe_path(value):
    path = PurePosixPath(value)
    if (not value or len(value) > 240 or path.is_absolute()
            or any(not part or part in (".", "..") or part.endswith((".", " "))
                   or any(char in part for char in '\\:*?"<>|') or any(ord(char) < 32 for char in part)
                   or PureWindowsPath(part).is_reserved() for part in value.split("/"))):
        raise ValueError("O recurso contém um caminho de arquivo inválido.")
    return path.as_posix()


def public_variant(variant):
    return {key: value for key, value in variant.items() if key != "files"}


def write_json(path, data):
    with tempfile.TemporaryDirectory(dir=path.parent, prefix="write-") as folder:
        staged = Path(folder) / "record.json"
        staged.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        staged.replace(path)


class Library:
    def __init__(self, folder):
        self.folder = folder
        self.blobs = folder / "files"
        self.records = folder / "catalog"
        self.previews = folder / "previews"
        for path in (self.blobs, self.records, self.previews):
            path.mkdir(parents=True, exist_ok=True)
        self.client = providers.ProviderClient(folder / "metadata")
        self.lock = threading.Lock()
        self.tasks = queue.Queue(4)
        self.jobs = {}
        self.worker = None

    def seed_bundled(self, folder, provider):
        """Register the CC0 files distributed with this build without network requests."""
        for asset in json.loads((folder / "manifest.json").read_bytes()):
            identifier = providers.asset_id(asset["identifier"])
            key = hashlib.sha256((provider + ":" + identifier).encode()).hexdigest()[:32]
            record = self.records / (key + ".json")
            if record.is_file():
                continue
            files = []
            for file in asset["files"]:
                path = safe_path(file["path"])
                content = (folder / identifier / path).read_bytes()
                blob = hashlib.sha256(content).hexdigest()
                target = self.blob(blob)
                if not target.is_file():
                    with tempfile.TemporaryDirectory(dir=self.blobs, prefix="bundled-") as staging:
                        temporary = Path(staging) / "file"
                        temporary.write_bytes(content)
                        temporary.replace(target)
                files.append({**file, "path": path, "blob": blob, "size": len(content), "md5": ""})
            format_name = Path(files[0]["path"]).suffix.lstrip(".")
            preview = folder / identifier / "preview.png"
            if preview.is_file():
                shutil.copyfile(preview, self.previews / (key + ".png"))
            write_json(record, {**asset, "id": key, "provider": provider, "license": providers.CC0,
                               "license_url": providers.PROVIDERS[provider][1], "thumbnail": "",
                               "variant": {"key": "original-" + format_name, "resolution": "Original",
                                           "format": format_name, "size": sum(file["size"] for file in files)},
                               "files": files})

    def add_generated(self, title, path):
        content = path.read_bytes()
        blob = hashlib.sha256(content).hexdigest()
        key = blob[:32]
        record = self.records / (key + ".json")
        if record.is_file():
            return key
        target = self.blob(blob)
        if not target.is_file():
            with tempfile.TemporaryDirectory(dir=self.blobs, prefix="generated-") as staging:
                temporary = Path(staging) / "file"
                temporary.write_bytes(content)
                temporary.replace(target)
        write_json(record, {"id": key, "identifier": "generated-" + key, "provider": "saryeditor",
                            "title": title, "kind": "model", "tags": ["procedural", title],
                            "source": "", "thumbnail": "", "license": "Gerado no workspace", "license_url": "",
                            "variant": {"key": "procedural-glb", "resolution": "Original",
                                        "format": "glb", "size": len(content)},
                            "files": [{"path": "modelo.glb", "blob": blob, "size": len(content),
                                       "source": "", "md5": ""}]})
        return key

    def get(self, key):
        if not isinstance(key, str) or not RESOURCE_ID.fullmatch(key):
            raise ValueError("Identificador local inválido.")
        path = self.records / (key + ".json")
        if not path.is_file():
            raise FileNotFoundError("Recurso local não encontrado.")
        return json.loads(path.read_bytes())

    def blob(self, key):
        if not BLOB_ID.fullmatch(key):
            raise ValueError("Identificador de arquivo inválido.")
        return self.blobs / key

    def entries(self):
        return sorted((json.loads(path.read_bytes()) for path in self.records.glob("*.json")),
                      key=lambda item: (item["title"].casefold(), item["variant"]["key"]))

    def public(self, record):
        key = record["id"]
        return {**record, "thumbnail": f"/api/resources/preview/{key}"
                if (self.previews / (key + ".png")).is_file() else "",
                "files": [{"path": file["path"], "size": file["size"]} for file in record["files"]]}

    def options(self, provider, identifier):
        local = [item for item in self.entries()
                 if item["provider"] == provider and item["identifier"] == identifier]
        downloaded = {item["variant"]["key"]: item["id"] for item in local}
        try:
            asset, variants = providers.details(self.client, provider, identifier)
            options = [public_variant(variant) for variant in variants]
        except (OSError, ValueError, RuntimeError, FileNotFoundError):
            if not local:
                raise
            asset, options = local[0], []
        known = {option["key"] for option in options}
        options.extend(item["variant"] for item in local if item["variant"]["key"] not in known)
        return {"asset": {key: asset[key] for key in (
            "provider", "identifier", "kind", "title", "tags", "source", "license", "license_url")},
            "options": [{**option, "cached": downloaded.get(option["key"], "")} for option in options]}

    def fetch_file(self, provider, spec):
        url = providers.valid_url(provider, spec["url"])
        expected = spec["size"]
        if expected < 0 or expected > providers.MAX_FILE:
            raise ValueError("Arquivo acima do limite de 1 GiB.")
        digest = spec["md5"].lower()
        key = hashlib.sha256(json.dumps([url, expected, digest]).encode()).hexdigest()
        dest = self.blob(key)
        if dest.is_file() and (not expected or dest.stat().st_size == expected):
            return key, dest.stat().st_size
        checksum = hashlib.md5(usedforsecurity=False) if digest else None
        with tempfile.TemporaryDirectory(dir=self.blobs, prefix="partial-") as staging:
            path = Path(staging) / "file"
            count = 0
            with self.client.open(provider, url) as response, path.open("wb") as output:
                length = response.headers.get("Content-Length")
                if length and int(length) > providers.MAX_FILE:
                    raise ValueError("Arquivo acima do limite de 1 GiB.")
                if "text/html" in response.headers.get("Content-Type", "").lower():
                    raise ValueError("O provedor retornou uma página em vez do arquivo.")
                while chunk := response.read(1024 * 1024):
                    count += len(chunk)
                    if count > providers.MAX_FILE or (expected and count > expected):
                        raise ValueError("O arquivo excedeu o tamanho anunciado.")
                    if checksum:
                        checksum.update(chunk)
                    output.write(chunk)
            if not count or (expected and count != expected) or (length and count != int(length)):
                raise ValueError("Download incompleto.")
            if checksum and checksum.hexdigest() != digest:
                raise ValueError("O checksum do arquivo não confere com o publicado.")
            path.replace(dest)
        return key, count

    def save_preview(self, asset, key):
        if not asset["thumbnail"]:
            return
        path = self.previews / (key + ".png")
        if path.is_file():
            return
        previous = next((self.previews / (item["id"] + ".png") for item in self.entries()
                         if item["provider"] == asset["provider"] and item["identifier"] == asset["identifier"]
                         and (self.previews / (item["id"] + ".png")).is_file()), None)
        try:
            if previous:
                shutil.copyfile(previous, path)
                return
            with self.client.open(asset["provider"], asset["thumbnail"]) as response:
                data = response.read(2 * 1024**2 + 1)
            if len(data) > 2 * 1024**2:
                return
            with Image.open(io.BytesIO(data), formats=["PNG", "JPEG", "WEBP"]) as image:
                if image.width * image.height > 4_000_000:
                    return
                image.thumbnail((384, 384))
                image.convert("RGB").save(path, format="PNG")
        except (OSError, ValueError, RuntimeError, Image.DecompressionBombError):
            path.unlink(missing_ok=True)

    def download(self, provider, identifier, variant_key):
        key = hashlib.sha256(json.dumps([provider, identifier, variant_key]).encode()).hexdigest()[:32]
        try:
            return self.get(key)
        except FileNotFoundError:
            pass
        asset, variants = providers.details(self.client, provider, identifier)
        choice = next((item for item in variants if item["key"] == variant_key), None)
        if not choice:
            raise ValueError("A resolução ou o formato selecionado não está disponível.")
        if choice["size"] > MAX_VARIANT or len(choice["files"]) > 64:
            raise ValueError("A variante excede o limite do pacote.")
        files = []
        paths = set()
        total = 0
        for spec in choice["files"]:
            path = safe_path(spec["path"])
            if path.casefold() in paths:
                raise ValueError("A variante contém nomes de arquivo duplicados.")
            paths.add(path.casefold())
            blob, size = self.fetch_file(provider, spec)
            total += size
            if total > MAX_VARIANT:
                raise ValueError("A variante excede o limite de 2 GiB.")
            files.append(dict(path=path, blob=blob, size=size, source=spec["url"], md5=spec["md5"]))
        record = {**asset, "id": key, "variant": public_variant(choice), "files": files}
        record["variant"]["size"] = total
        self.save_preview(asset, key)
        write_json(self.records / (key + ".json"), record)
        return record

    def enqueue(self, items):
        if not isinstance(items, list) or not 1 <= len(items) <= MAX_BATCH:
            raise ValueError(f"Selecione de 1 a {MAX_BATCH} variantes por lote.")
        requested = {}
        for item in items:
            provider = item["provider"]
            identifier = providers.asset_id(item["identifier"])
            variant = item["variant"]
            if provider not in providers.HOSTS or not isinstance(variant, str) or not 1 <= len(variant) <= 240:
                raise ValueError("Variante inválida.")
            requested[(provider, identifier, variant)] = None
        key = uuid.uuid4().hex
        with self.lock:
            if self.tasks.full():
                raise ValueError("Fila cheia. Aguarde um lote terminar.")
            self.jobs[key] = dict(total=len(requested), done=False, results=[])
            if len(self.jobs) > 50:
                oldest = next((key for key, job in self.jobs.items() if job["done"]), None)
                if oldest:
                    del self.jobs[oldest]
            self.tasks.put_nowait((key, requested))
            if not self.worker:
                self.worker = threading.Thread(target=self.run, daemon=True)
                self.worker.start()
        return key

    def job(self, key):
        with self.lock:
            if key not in self.jobs:
                raise FileNotFoundError("Lote não encontrado.")
            return {**self.jobs[key], "results": self.jobs[key]["results"][:]}

    def run(self):
        while True:
            key, items = self.tasks.get()
            try:
                for provider, identifier, variant in items:
                    result = dict(provider=provider, identifier=identifier, variant=variant)
                    try:
                        record = self.download(provider, identifier, variant)
                        result["id"] = record["id"]
                    except Exception as error:
                        result["error"] = str(error) or type(error).__name__
                    with self.lock:
                        self.jobs[key]["results"].append(result)
                with self.lock:
                    self.jobs[key]["done"] = True
            finally:
                self.tasks.task_done()

    def export(self, path, entries):
        manifest = {"format": "SaryPack", "version": 1, "type": "resource-library",
                    "dependencies": [], "assets": []}
        with zipfile.ZipFile(path, "w") as archive:
            for item in entries:
                prefix = "assets/" + item["id"] + "/"
                record = self.public(item)
                record["thumbnail"] = ""
                for source, file in zip(item["files"], record["files"]):
                    file["path"] = prefix + safe_path(file["path"])
                    file["source"] = source["source"]
                    file["md5"] = source["md5"]
                    archive.write(self.blob(source["blob"]), file["path"])
                thumbnail = self.previews / (item["id"] + ".png")
                if thumbnail.is_file():
                    record["thumbnail"] = "previews/" + thumbnail.name
                    archive.write(thumbnail, record["thumbnail"])
                manifest["assets"].append(record)
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
            archive.writestr("LICENSES.txt", "\n\n".join(
                f"{item['title']} — {providers.PROVIDERS[item['provider']][0]}\n"
                f"{item['license']}: {item['license_url']}\n{item['source']}" for item in entries))

    def backup(self, archive):
        blobs = set()
        for item in self.entries():
            key = item["id"]
            record = self.records / (key + ".json")
            archive.write(record, "resources/catalog/" + record.name)
            preview = self.previews / (key + ".png")
            if preview.is_file():
                archive.write(preview, "resources/previews/" + preview.name)
            for file in item["files"]:
                blobs.add(file["blob"])
        for blob in sorted(blobs):
            archive.write(self.blob(blob), "resources/files/" + blob)
