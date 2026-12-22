"""Plan an original procedural clip and render it through the local Blender runtime."""
import hashlib
import json
import re
import shutil
from pathlib import Path

from .asset_providers import tokens
from .engine import piper_model, string


def plan(prompt):
    prompt = string(prompt, 12000, "Instruções do vídeo 3D")
    words = tokens(prompt)
    spider = {"aranha", "spider", "aracnideo"} & words
    tree = {"arvore", "tronco", "tree", "trunk"} & words
    climb = any(word.startswith(("sub", "escal", "climb")) for word in words)
    if not spider or not tree or not climb:
        raise ValueError("O motor 3D procedural aceita uma aranha subindo em uma árvore, com passarinho opcional. "
                         "Pedidos de outras cenas ainda não têm um motor de vídeo neste editor.")
    bird = bool({"passarinho", "passaro", "ave", "bird"} & words)
    seconds = re.search(r"(?<!\d)(\d{1,3})\s*(?:s\b|segundos?\b|seconds?\b)", prompt.lower())
    duration = int(seconds[1]) if seconds else 5
    if not 4 <= duration <= 8:
        raise ValueError("Escolha de 4 a 8 segundos para este vídeo 3D.")
    return {"title": "A aranha e o passarinho" if bird else "A aranha na árvore",
            "bird": bird, "seconds": duration, "fps": 12,
            "seed": int.from_bytes(hashlib.sha256(prompt.encode()).digest()[:4], "big")}


def prerequisites():
    missing = [tool for tool in ("blender", "ffmpeg", "ffprobe") if not shutil.which(tool)]
    if missing:
        raise RuntimeError("Instale no ambiente para gerar vídeo 3D: " + ", ".join(missing) + ".")


def render(renderer, settings, directory):
    prerequisites()
    script = Path(__file__).with_name("blender_video.py")
    config = directory / "scene.json"
    prefix = directory / "frame-"
    config.write_text(json.dumps({**settings, "frames": str(prefix)}), encoding="utf-8")
    renderer.report(5, "Renderizando quadros 3D no Blender")
    renderer.command(["--background", "--factory-startup", "--disable-autoexec", "--threads", "4",
                      "--python-exit-code", "1", "--python", script, "--", config], executable=["blender"])
    expected = settings["seconds"] * settings["fps"]
    if any(not (directory / f"frame-{frame:04}.png").is_file() for frame in range(1, expected + 1)):
        raise RuntimeError("O Blender não concluiu todos os quadros da animação.")
    renderer.report(88, "Montando o MP4")
    inputs = ["-framerate", settings["fps"], "-start_number", 1, "-i", directory / "frame-%04d.png"]
    if piper_model() or shutil.which("espeak-ng"):
        speech = "Uma aranha sobe pelo tronco."
        if settings["bird"]:
            speech += " No galho, um passarinho acompanha a escalada."
        scene = {"narration": speech, "voice": "pt", "voice_speed": 1.15, "kind": "motion"}
        wav = renderer.audio_scene(scene, directory, 0, settings["seconds"])
        inputs += ["-i", wav, "-c:a", "aac"]
    renderer.command([*inputs, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", 20, "-vf", "hqdn3d=2.5:2:4:3",
                      "-movflags", "+faststart", renderer.output])
