"""Stage local resources and render a still in Blender without executing asset scripts."""
import json
import re
import shutil
import stat
import subprocess
import tempfile
import threading
import zipfile
from pathlib import Path

from .asset_library import MAX_VARIANT, safe_path
from .asset_providers import IMAGE_FORMATS, MODEL_FORMATS

MEDIA_SUFFIXES = set((*IMAGE_FORMATS, *MODEL_FORMATS, "bin", "mtl", "hdr"))
BLENDER_LOCK = threading.Lock()


def unpack(path, root):
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        if len(infos) > 1000 or sum(info.file_size for info in infos) > MAX_VARIANT:
            raise ValueError("O ZIP excede o limite de arquivos ou de tamanho expandido.")
        seen = set()
        files = []
        for info in infos:
            name = safe_path(info.filename.rstrip("/"))
            mode = stat.S_IFMT(info.external_attr >> 16)
            if mode not in (0, stat.S_IFREG, stat.S_IFDIR) or name.casefold() in seen:
                raise ValueError("O ZIP contém arquivos especiais ou nomes duplicados.")
            seen.add(name.casefold())
            target = root / name
            if info.is_dir() or target.suffix.lower()[1:] not in MEDIA_SUFFIXES:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, target.open("xb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
            files.append(target)
    return files


def prepare(library, record, root):
    files = []
    for file in record["files"]:
        path = root / safe_path(file["path"])
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(library.blob(file["blob"]), path)
        if path.suffix.lower() == ".zip":
            files.extend(unpack(path, path.parent / (path.name + "-files")))
        else:
            files.append(path)
    return files


def one_file(paths, formats):
    for extension in formats:
        for path in paths:
            if path.suffix.lower() == "." + extension:
                return str(path)
    return ""


def maps(paths):
    result = {}
    names = {
        "base": r"base.?col(?:or|our)|albedo|diff(?:use)?|colou?r",
        "roughness": r"rough(?:ness)?",
        "metallic": r"metal(?:lic|ness)?",
        "normal": r"normal(?:gl)?|nor(?:_gl)?",
    }
    for path in paths:
        if path.suffix.lower()[1:] not in IMAGE_FORMATS:
            continue
        for channel, pattern in names.items():
            if re.search(r"(?:^|[_ -])(?:" + pattern + r")(?=[_ -]|$)", path.stem, re.I):
                if channel == "normal" and re.search(r"(?:normal|nor)[_ -]?dx", path.stem, re.I):
                    continue
                result.setdefault(channel, str(path))
    return result


def render(store, resources):
    blender = shutil.which("blender")
    if not blender:
        raise ValueError("Instale o Blender para compor uma imagem com os recursos da cena.")
    if not resources:
        raise ValueError("Importe pelo menos um recurso para a cena.")
    if not BLENDER_LOCK.acquire(blocking=False):
        raise ValueError("Já existe uma composição Blender em andamento.")
    try:
        with tempfile.TemporaryDirectory(dir=store.folder, prefix="blender-resources-") as folder:
            root = Path(folder)
            staged = {}
            sources = []
            for slot, key in resources.items():
                item = store.resources.get(key)
                if item["kind"] != slot:
                    raise ValueError("O tipo do recurso não corresponde ao item da cena.")
                staged[slot] = prepare(store.resources, item, root / slot)
                sources.append(item["source"])
            model = one_file(staged.get("model", []), MODEL_FORMATS)
            hdri = one_file(staged.get("hdri", []), ("hdr", "exr"))
            textures = maps(staged.get("texture", []))
            if ("model" in staged and not model) or ("hdri" in staged and not hdri) or ("texture" in staged and not textures):
                raise ValueError("O pacote não contém um modelo, HDRI ou mapa PBR reconhecido.")
            output = root / "composition.png"
            config = root / "scene.json"
            config.write_text(json.dumps(dict(model=model, hdri=hdri, maps=textures, output=str(output))),
                              encoding="utf-8")
            script = Path(__file__).with_name("blender_resources.py")
            try:
                result = subprocess.run([blender, "--background", "--factory-startup", "--disable-autoexec",
                                         "--threads", "4", "--python-exit-code", "1", "--python", str(script),
                                         "--", str(config)], cwd=root, stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, timeout=150, check=False)
            except subprocess.TimeoutExpired as error:
                raise ValueError("O Blender excedeu o tempo de composição.") from error
            if result.returncode or not output.is_file():
                raise ValueError("O Blender não concluiu a composição. " + result.stdout[-750:])
            with output.open("rb") as stream:
                asset = store.import_asset("Composição 3D.png", (output.stat().st_size, stream))
            license_note = "CC0-1.0 · " + " · ".join(sources)
            with store.connect() as db:
                db.execute("UPDATE assets SET license=? WHERE id=?", (license_note, asset["id"]))
            return {**asset, "license": license_note}
    finally:
        BLENDER_LOCK.release()
