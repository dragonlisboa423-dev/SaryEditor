"""Official provider adapters. URLs and file layouts are never accepted from the browser."""
import hashlib
import json
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from .engine import string

PROVIDERS = {
    "polyhaven": ("Poly Haven", "https://polyhaven.com/license"),
    "ambientcg": ("ambientCG", "https://docs.ambientcg.com/license/"),
    "quaternius": ("Quaternius", "https://creativecommons.org/publicdomain/zero/1.0/"),
    "saryeditor": ("SaryEditor", ""),
    "kenney": ("Kenney", "https://creativecommons.org/publicdomain/zero/1.0/"),
}
KINDS = ("model", "texture", "hdri")
POLY_TYPES = {"model": "models", "texture": "textures", "hdri": "hdris"}
AMBIENT_TYPES = {"model": "3d-model", "texture": "material", "hdri": "hdri"}
HOSTS = {
    "polyhaven": {"api.polyhaven.com", "cdn.polyhaven.com", "dl.polyhaven.org", "dl.polyhaven.com"},
    "ambientcg": {"ambientcg.com", "www.ambientcg.com", "cdn.ambientcg.com", "media.ambientcg.com",
                  "download.ambientcg.com", "downloads.ambientcg.com",
                  "acg-media.struffelproductions.com", "acg-download.struffelproductions.com",
                  "acg-downloads.struffelproductions.com"},
}
CC0 = "CC0-1.0"
USER_AGENT = "SaryEditor/1.0 (+https://github.com/dragonlisboa423-dev/SaryEditor)"
AMBIENT_API = "https://ambientcg.com/api/v3/assets"
MODEL_FORMATS = ("gltf", "glb", "fbx", "obj", "blend")
IMAGE_FORMATS = ("jpg", "jpeg", "png", "webp", "exr", "tif", "tiff")
SLUG = re.compile(r"[A-Za-z0-9_-]{1,100}")
RESOLUTION = re.compile(r"(?:[1-9][0-9]*K|[1-9][0-9]{2,4}px)", re.I)
MAX_FILE = 1024**3


def tokens(value):
    normalized = unicodedata.normalize("NFKD", value.casefold())
    return set(re.findall(r"[^\W_]+", "".join(x for x in normalized if not unicodedata.combining(x))))


def asset_id(value):
    if not isinstance(value, str) or not SLUG.fullmatch(value):
        raise ValueError("Identificador de recurso inválido.")
    return value


def valid_url(provider, value):
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme != "https" or parsed.hostname not in HOSTS[provider]
            or parsed.username is not None or parsed.password is not None or parsed.port not in (None, 443)):
        raise ValueError("Endereço fora dos servidores autorizados do provedor.")
    return value


class ProviderRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, provider):
        self.provider = provider

    def redirect_request(self, request, fp, code, msg, headers, newurl):
        valid_url(self.provider, newurl)
        return super().redirect_request(request, fp, code, msg, headers, newurl)


def retry_delay(header):
    if header:
        try:
            return max(1, int(header))
        except ValueError:
            try:
                return max(1, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds())
            except (TypeError, ValueError):
                pass
    return 60


class ProviderClient:
    def __init__(self, folder):
        self.folder = folder
        self.folder.mkdir(parents=True, exist_ok=True)
        self.metadata_lock = threading.Lock()
        self.locks = {provider: threading.Lock() for provider in PROVIDERS}
        self.next_request = dict.fromkeys(PROVIDERS, 0)
        self.blocked_until = dict.fromkeys(PROVIDERS, 0)
        self.openers = {provider: urllib.request.build_opener(ProviderRedirect(provider)) for provider in PROVIDERS}

    def open(self, provider, url):
        valid_url(provider, url)
        with self.locks[provider]:
            now = time.monotonic()
            if self.blocked_until[provider] > now:
                raise RuntimeError(f"{PROVIDERS[provider][0]} pediu uma pausa. Tente novamente mais tarde.")
            time.sleep(max(0, self.next_request[provider] - now))
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            try:
                return self.openers[provider].open(request, timeout=20)
            except urllib.error.HTTPError as error:
                if error.code == 429 or error.headers.get("Retry-After"):
                    self.blocked_until[provider] = time.monotonic() + retry_delay(error.headers.get("Retry-After"))
                error.close()
                raise RuntimeError(f"{PROVIDERS[provider][0]} retornou HTTP {error.code}.") from error
            except OSError as error:
                raise RuntimeError(f"Conexão com {PROVIDERS[provider][0]} indisponível.") from error
            finally:
                self.next_request[provider] = time.monotonic() + 1

    def json(self, provider, url):
        path = self.folder / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        with self.metadata_lock:
            if path.is_file() and time.time() - path.stat().st_mtime < 43200:
                return json.loads(path.read_bytes())
            try:
                with self.open(provider, url) as response:
                    data = response.read(32 * 1024**2 + 1)
                if len(data) > 32 * 1024**2:
                    raise ValueError("Resposta de catálogo muito grande.")
                value = json.loads(data)
            except (OSError, RuntimeError, ValueError):
                if path.is_file():
                    return json.loads(path.read_bytes())
                raise
            staging = path.with_suffix(".part")
            staging.write_bytes(data)
            staging.replace(path)
            return value


def metadata(provider, identifier, kind, title, tags, thumbnail):
    if not isinstance(tags, (list, tuple, set)):
        tags = []
    if thumbnail:
        try:
            valid_url(provider, thumbnail)
        except ValueError:
            thumbnail = ""
    source = f"https://polyhaven.com/a/{identifier}" if provider == "polyhaven" else f"https://ambientcg.com/view?id={identifier}"
    return dict(provider=provider, identifier=identifier, kind=kind, title=str(title or identifier)[:150],
                tags=[tag[:100] for tag in tags if isinstance(tag, str)][:40], thumbnail=thumbnail,
                source=source, license=CC0, license_url=PROVIDERS[provider][1])


def ambient_assets(client, **params):
    url = AMBIENT_API + "?" + urllib.parse.urlencode(params)
    return client.json("ambientcg", url)["assets"]


def ambient_metadata(item):
    kind = next((kind for kind, value in AMBIENT_TYPES.items() if item.get("type") == value), None)
    if kind is None:
        return None
    thumbnails = item.get("thumbnails") or {}
    return metadata("ambientcg", asset_id(item["id"]), kind, item.get("title"), item.get("tags"),
                    thumbnails.get("256-PNG") or thumbnails.get("512-PNG") or "")


def poly_metadata(identifier, item, kind):
    return metadata("polyhaven", asset_id(identifier), kind, item.get("name"),
                    [*(item.get("tags") or []), *(item.get("categories") or [])],
                    item.get("thumbnail_url") or
                    f"https://cdn.polyhaven.com/asset_img/thumbs/{identifier}.png?width=256&height=256")


def search(client, provider, kind, query, offset):
    if provider not in HOSTS or kind not in KINDS:
        raise ValueError("Selecione uma origem e um tipo de recurso.")
    query = string(query, 100, "Busca").casefold()
    if provider == "ambientcg":
        params = dict(type=AMBIENT_TYPES[kind], limit=20, offset=offset,
                      include="type,title,tags,thumbnails")
        if query:
            params["q"] = query
        items = ambient_assets(client, **params)
        return [asset for item in items if (asset := ambient_metadata(item))], len(items) == 20
    data = client.json(provider, "https://api.polyhaven.com/assets?t=" + POLY_TYPES[kind])
    words = tokens(query)
    assets = [poly_metadata(key, item, kind) for key, item in data.items()]
    matches = []
    for asset in assets:
        terms = tokens(" ".join([asset["title"], asset["identifier"], *asset["tags"]]))
        if all(any(term.startswith(word) for term in terms) for word in words):
            matches.append(asset)
    matches.sort(key=lambda asset: (asset["title"].casefold() != query, asset["title"].casefold()))
    return matches[offset:offset+20], len(matches) > offset + 20


def file_spec(value, path=None):
    parsed = urllib.parse.urlsplit(value["url"])
    filename = urllib.parse.parse_qs(parsed.query).get("file", [""])[0]
    filename = value.get("fileName") or value.get("filename") or filename
    filename = filename or urllib.parse.unquote(parsed.path.rsplit("/", 1)[-1])
    return dict(url=value["url"], path=path or filename, size=int(value.get("size") or 0),
                md5=value.get("md5") or "")


def variant(resolution, format_name, files):
    return dict(key=f"{resolution.lower()}-{format_name}", resolution=resolution.upper(),
                format=format_name, files=files, size=sum(file["size"] for file in files))


def poly_variants(kind, tree):
    results = []
    if kind == "texture":
        maps = {name: values for name, values in tree.items()
                if name not in {"blend", "gltf", "mtlx", "usd"} and isinstance(values, dict)}
        sizes = {size for values in maps.values() for size in values if RESOLUTION.fullmatch(size)}
        for size in sizes:
            files = []
            for values in maps.values():
                encodings = values.get(size) or {}
                for fmt in IMAGE_FORMATS:
                    if fmt in encodings:
                        files.append(file_spec(encodings[fmt]))
                        break
            if files:
                results.append(variant(size, "pbr", files))
    else:
        groups = ("hdri",) if kind == "hdri" else MODEL_FORMATS
        for group in groups:
            for size, encodings in (tree.get(group) or {}).items():
                if not RESOLUTION.fullmatch(size):
                    continue
                for fmt, value in encodings.items():
                    if fmt not in (*MODEL_FORMATS, "hdr", "exr"):
                        continue
                    files = [file_spec(value)]
                    files.extend(file_spec(dep, path) for path, dep in (value.get("include") or {}).items())
                    results.append(variant(size, fmt, files))
    return results


def ambient_variants(kind, downloads):
    results = []
    for item in downloads:
        if not item.get("url"):
            continue
        spec = file_spec(item)
        fmt = str(item.get("extension") or spec["path"].rsplit(".", 1)[-1]).lower().lstrip(".")
        if "." not in spec["path"] and re.fullmatch(r"[a-z0-9]{1,8}", fmt):
            spec["path"] = (spec["path"] or "recurso") + "." + fmt
        attributes = str(item.get("attributes") or "")
        if kind == "texture" and fmt != "zip":
            continue
        if kind == "hdri" and fmt not in ("hdr", "exr"):
            continue
        if kind == "model" and fmt not in (*MODEL_FORMATS, "zip"):
            continue
        label = re.search(r"(?<!\d)([1-9][0-9]*K|[1-9][0-9]{2,4}px)", attributes + " " + spec["path"], re.I)
        resolution = label[0] if label else "Original"
        flavor = re.sub(r"[^a-z0-9]+", "-", attributes.lower()).strip("-")
        if fmt == "zip":
            fmt = "-".join(filter(None, (fmt, flavor or spec["path"].lower().rsplit(".", 1)[0])))
        results.append(variant(resolution, fmt, [spec]))
    return results


def details(client, provider, identifier):
    asset_id(identifier)
    if provider == "ambientcg":
        items = ambient_assets(client, id=identifier, limit=1, include="type,title,tags,downloads,thumbnails")
        match = next((item for item in items if item.get("id") == identifier), None)
        asset = ambient_metadata(match) if match else None
        if not asset:
            raise FileNotFoundError("Recurso ambientCG indisponível.")
        variants = ambient_variants(asset["kind"], match.get("downloads") or [])
    elif provider == "polyhaven":
        base = "https://api.polyhaven.com/"
        item = client.json(provider, base + "info/" + identifier)
        kind = {0: "hdri", 1: "texture", 2: "model"}.get(item.get("type"))
        if not kind:
            raise ValueError("Tipo de recurso Poly Haven desconhecido.")
        asset = poly_metadata(identifier, item, kind)
        variants = poly_variants(kind, client.json(provider, base + "files/" + identifier))
    else:
        raise ValueError("Origem de recurso desconhecida.")
    return asset, sorted({item["key"]: item for item in variants}.values(),
                         key=lambda item: (int(re.match(r"\d+", item["resolution"])[0])
                                           if item["resolution"][0].isdigit() else 0, item["format"]))
