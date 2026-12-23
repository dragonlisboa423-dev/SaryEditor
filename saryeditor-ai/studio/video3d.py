"""Plan an original procedural clip and render it through the local Blender runtime."""
import hashlib
import json
import re
import shutil
from pathlib import Path

from . import scene_agent
from .asset_providers import tokens
from .resource_preview import one_file, prepare
from .engine import piper_model, string


def plan(prompt, seconds=None):
    prompt = string(prompt, 12000, "Instruções do vídeo 3D")
    words = tokens(prompt)
    spider = {"aranha", "spider", "aracnideo"} & words
    tree = {"arvore", "tronco", "tree", "trunk"} & words
    climb = any(word.startswith(("sub", "escal", "climb")) for word in words)
    if not spider or not tree or not climb:
        raise ValueError("O motor 3D procedural aceita uma aranha subindo em uma árvore, com passarinho opcional. "
                         "Pedidos de outras cenas ainda não têm um motor de vídeo neste editor.")
    bird = bool({"passarinho", "passaro", "ave", "bird"} & words)
    match = re.search(r"(?<!\d)(\d{1,3})\s*(?:s\b|segundos?\b|seconds?\b)", prompt.lower())
    duration = seconds if seconds is not None else (int(match[1]) if match else 5)
    if not 4 <= duration <= 8:
        raise ValueError("Escolha de 4 a 8 segundos para este vídeo 3D.")
    return {"title": "A aranha e o passarinho" if bird else "A aranha na árvore",
            "bird": bird, "seconds": duration, "fps": 12,
            "seed": int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:4], "big")}


def prerequisites():
    missing = [tool for tool in ("blender", "ffmpeg", "ffprobe") if not shutil.which(tool)]
    if missing:
        raise RuntimeError("Instale no ambiente para gerar vídeo 3D: " + ", ".join(missing) + ".")


def request(body):
    prompt = string(body.get("prompt", ""), 12000, "Instruções do vídeo 3D")
    if not prompt:
        raise ValueError("Descreva a cena que você quer gerar.")
    seconds = body.get("seconds")
    if seconds is None:
        match = re.search(r"(?<!\d)(\d{1,3})\s*(?:s\b|segundos?\b|seconds?\b)", prompt.lower())
        seconds = int(match[1]) if match else 5
    if type(seconds) is not int or not 4 <= seconds <= 8:
        raise ValueError("Escolha de 4 a 8 segundos para este vídeo 3D.")
    return {"prompt": prompt, "title": prompt[:90], "seconds": seconds, "fps": 12,
            "model": string(body.get("model", ""), 200, "Modelo Ollama"),
            "sound": body.get("sound", True) is True}


CITY_DECOR = (
    ("kenney-building-small-a", [-3.5, 3.8, 0], 3.8),
    ("kenney-building-small-c", [3.35, 3.65, 0], 3.9),
    ("kenney-pavement-fountain", [0, 3.1, .01], 2.3),
)


def stage_decor(environment, catalog):
    if environment != "city":
        return []
    source = {item["identifier"]: item for item in catalog if item["provider"] == "kenney"}
    return [{"name": source[identifier]["title"], "resource": source[identifier]["id"],
             "position": position, "size": size, "motion": "still", "parts": []}
            for identifier, position, size in CITY_DECOR if identifier in source]


def resolve(settings, library):
    if "prompt" not in settings:
        return settings
    prompt = settings["prompt"]
    try:
        known = plan(prompt, settings["seconds"])
    except ValueError:
        known = None
    if known:
        return {**known, "seconds": settings["seconds"], "sound": settings["sound"]}
    catalog = library.entries()
    scene = scene_agent.create(prompt, catalog, settings["model"])
    return {**scene, "decor": stage_decor(scene["environment"], catalog), "seconds": settings["seconds"], "fps": settings["fps"], "sound": settings["sound"],
            "seed": int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:4], "big")}


def render(renderer, settings, directory, library=None):
    prerequisites()
    actors = settings.get("actors")
    script = Path(__file__).with_name("blender_scene_agent.py" if actors is not None else "blender_video.py")
    config = directory / "scene.json"
    prefix = directory / "frame-"
    scene = {**settings, "frames": str(prefix)}
    if actors is not None:
        for field in ("actors", "decor"):
            scene[field] = []
            for index, actor in enumerate(settings.get(field, [])):
                staged = dict(actor)
                if actor["resource"]:
                    record = library.get(actor["resource"])
                    files = prepare(library, record, directory / f"{field}-{index}")
                    staged["file"] = one_file(files, ("glb", "gltf", "fbx", "obj"))
                    if not staged["file"]:
                        raise ValueError(f"O formato de {record['title']} não está disponível para animação.")
                scene[field].append(staged)
    config.write_text(json.dumps(scene), encoding="utf-8")
    expected = settings["seconds"] * settings["fps"]
    previous = -1

    def progress():
        nonlocal previous
        frames = len(list(directory.glob("frame-*.png")))
        if frames != previous:
            previous = frames
            renderer.report(12 + 73 * frames / expected, f"Renderizando no Blender · {frames}/{expected} quadros")

    renderer.command(["--background", "--factory-startup", "--disable-autoexec", "--threads", "4",
                      "--python-exit-code", "1", "--python", script, "--", config],
                     executable=["blender"], progress=progress)
    if any(not (directory / f"frame-{frame:04}.png").is_file() for frame in range(1, expected + 1)):
        raise RuntimeError("O Blender não concluiu todos os quadros da animação.")
    renderer.report(88, "Montando o MP4")
    inputs = ["-framerate", settings["fps"], "-start_number", 1, "-i", directory / "frame-%04d.png"]
    if actors is None:
        voice = "pt"
        speech = "Uma aranha sobe pelo tronco."
        if settings["bird"]:
            speech += " No galho, um passarinho acompanha a escalada."
    else:
        voice, speech = settings["voice"], settings["narration"]
    if settings.get("sound", True) and speech and (voice == "en" or piper_model() or shutil.which("espeak-ng")):
        narration = {"narration": speech, "voice": voice, "voice_speed": 1.15, "kind": "motion"}
        wav = renderer.audio_scene(narration, directory, 0, settings["seconds"])
        inputs += ["-i", wav, "-c:a", "aac"]
    renderer.command([*inputs, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", 20, "-vf", "hqdn3d=2.5:2:4:3",
                      "-movflags", "+faststart", renderer.output])
    if actors is not None:
        for index, actor in enumerate(actors):
            if not actor["resource"]:
                library.add_generated(actor["name"], directory / f"model-{index}.glb")
