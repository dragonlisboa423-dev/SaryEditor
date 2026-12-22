"""Validated scene data and replaceable procedural renderers."""
import ast
import io
import importlib.util
import json
import math
import os
import re
import shutil
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

KINDS = ("leaf", "graph", "motion", "image", "video")
FORMATS = ("mp4", "webm", "gif", "png", "wav", "sary", "srt")
MEDIA_ID = re.compile(r"[a-f0-9]{32}\.[a-z0-9]+")
COLOR = re.compile(r"#[a-fA-F0-9]{6}")


def number(value, minimum, maximum, label):
    if type(value) not in (int, float) or not minimum <= value <= maximum:
        raise ValueError(f"{label}: use um número entre {minimum} e {maximum}.")
    return value


def string(value, maximum, label):
    if not isinstance(value, str) or len(value) > maximum:
        raise ValueError(f"{label}: use até {maximum} caracteres.")
    return value.strip()


def project(raw):
    if not isinstance(raw, dict):
        raise ValueError("Projeto inválido.")
    scenes = raw.get("scenes")
    if not isinstance(scenes, list) or not 1 <= len(scenes) <= 80:
        raise ValueError("O projeto precisa de 1 a 80 cenas.")
    clean = []
    for index, scene in enumerate(scenes, 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Cena {index} inválida.")
        kind = scene.get("kind", "motion")
        if kind not in KINDS:
            raise ValueError(f"Cena {index}: composição desconhecida.")
        accent = scene.get("accent", "#ab80ff")
        if not isinstance(accent, str) or not COLOR.fullmatch(accent):
            raise ValueError(f"Cena {index}: use uma cor hexadecimal de seis dígitos.")
        media = scene.get("media", "")
        if kind in ("image", "video") and (not isinstance(media, str) or not MEDIA_ID.fullmatch(media)):
            raise ValueError(f"Cena {index}: importe um arquivo de mídia.")
        voice = scene.get("voice", "en")
        if voice not in ("en", "pt"):
            raise ValueError(f"Cena {index}: idioma de narração inválido.")
        resources = scene.get("resources", {})
        if not isinstance(resources, dict) or any(
            slot not in ("model", "texture", "hdri") or not isinstance(key, str)
            or not re.fullmatch(r"[a-f0-9]{32}", key) for slot, key in resources.items()
        ):
            raise ValueError(f"Cena {index}: referência de recurso inválida.")
        clean.append({
            "title": string(scene.get("title", f"Cena {index}"), 90, "Título"),
            "subtitle": string(scene.get("subtitle", ""), 180, "Subtítulo"),
            "eyebrow": string(scene.get("eyebrow", ""), 45, "Identificação visual"),
            "caption": string(scene.get("caption", ""), 500, "Legenda"),
            "narration": string(scene.get("narration", ""), 1000, "Narração"),
            "voice": voice,
            "voice_speed": number(scene.get("voice_speed", 1), .5, 2, "Velocidade da fala"),
            "kind": kind, "accent": accent,
            "duration": number(scene.get("duration", 4), .25, 300, "Duração"),
            "trim": number(scene.get("trim", 0), 0, 86400, "Início da mídia"),
            "speed": number(scene.get("speed", 1), .25, 4, "Velocidade"),
            "media": media if kind in ("image", "video") else "",
            **({"resources": resources} if resources else {}),
        })
    ratio = raw.get("ratio", "16:9")
    if ratio not in ("16:9", "9:16", "1:1"):
        raise ValueError("Proporção inválida.")
    audio = raw.get("audio", "")
    if not isinstance(audio, str) or (audio and not MEDIA_ID.fullmatch(audio)):
        raise ValueError("Trilha inválida.")
    return {
        "title": string(raw.get("title", "Projeto sem título"), 90, "Projeto") or "Projeto sem título",
        "ratio": ratio, "fps": int(number(raw.get("fps", 24), 12, 60, "FPS")),
        "audio": audio, "volume": number(raw.get("volume", .4), 0, 1, "Volume"),
        "captions": raw.get("captions", True) is True, "scenes": clean,
    }


def parse_source(source, language):
    if not isinstance(source, str) or len(source) > 150_000:
        raise ValueError("O código deve ter até 150.000 caracteres.")
    try:
        if language == "py":
            tree = ast.parse(source)
            if len(tree.body) != 1 or not isinstance(tree.body[0], ast.Assign):
                raise ValueError("Declare somente PROJECT = {...}.")
            assignment = tree.body[0]
            if len(assignment.targets) != 1 or not isinstance(assignment.targets[0], ast.Name) or assignment.targets[0].id != "PROJECT":
                raise ValueError("Declare somente PROJECT = {...}.")
            allowed = (ast.Dict, ast.List, ast.Constant, ast.Load)
            if any(not isinstance(node, allowed) for node in ast.walk(assignment.value)):
                raise ValueError("Use apenas listas, objetos e valores literais.")
            raw = ast.literal_eval(assignment.value)
        elif language in ("js", "ts"):
            declaration = re.fullmatch(r"\s*export\s+default\s+(.*?)\s*;?\s*", source, re.S)
            if not declaration:
                raise ValueError("Declare o projeto com export default e um objeto JSON.")
            raw = json.loads(declaration.group(1))
        else:
            raw = json.loads(source)
        return project(raw)
    except SyntaxError as error:
        raise ValueError(f"Linha {error.lineno}: {error.msg}") from error
    except (RecursionError, MemoryError) as error:
        raise ValueError("O documento contém níveis demais de aninhamento.") from error


def dimensions(ratio, height):
    if ratio == "9:16":
        return height, round(height * 16 / 9 / 2) * 2
    if ratio == "1:1":
        return height, height
    return round(height * 16 / 9 / 2) * 2, height


@lru_cache(maxsize=128)
def font(size, bold=False):
    filename = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    windows = "arialbd.ttf" if bold else "arial.ttf"
    for candidate in (filename, Path("/usr/share/fonts/truetype/dejavu") / filename,
                      Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / windows):
        try:
            return ImageFont.truetype(str(candidate), size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


@lru_cache(maxsize=12)
def backdrop(size):
    width, height = size
    small = Image.new("RGB", (128, 72))
    small.putdata([
        tuple(int(base + intensity * light) for base, intensity in zip((10, 8, 22), (28, 16, 49)))
        for y in range(72) for x in range(128)
        for light in [math.exp(-((x / 128 - .64) ** 2 * 8 + (y / 72 - .46) ** 2 * 6))]
    ])
    image = small.resize(size, Image.Resampling.BICUBIC)
    draw = ImageDraw.Draw(image)
    for x in range(0, width, max(16, width // 24)):
        for y in range(0, height, max(16, width // 24)):
            draw.point((x, y), fill="#46385b")
    return image


def wrapped(draw, text, face, limit):
    lines = []
    line = ""
    for word in text.split():
        for index in range(0, len(word), 18) if draw.textlength(word, font=face) > limit else [0]:
            chunk = word[index:index + 18] if draw.textlength(word, font=face) > limit else word
            combined = f"{line} {chunk}".strip()
            if line and draw.textlength(combined, font=face) > limit:
                lines.append(line)
                line = chunk
            else:
                line = combined
    if line:
        lines.append(line)
    return lines


def leaf(draw, x, y, r, phase, accent):
    for i in range(1, 5):
        a = r * (0.84 + i * .22)
        draw.ellipse((x-a, y-a, x+a, y+a), outline=("#594589" if i == 2 else "#3b2b62"), width=max(1, round(r / 135)))
    for i in range(20):
        t = i * 2.39996 + phase * (.15 + i * .005)
        a = r * (1.05 + (i % 5) * .095)
        px, py = x + math.cos(t) * a, y + math.sin(t) * a
        dot = r * (.014 + (i % 3) * .008)
        draw.ellipse((px-dot, py-dot, px+dot, py+dot), fill=(accent if i % 3 == 0 else "#6854a1"))
    tilt = -.58 + math.sin(phase * 1.3) * .08
    def point(u, v):
        return (x + r * (u * math.cos(tilt) - v * math.sin(tilt)),
                y + r * (u * math.sin(tilt) + v * math.cos(tilt)))
    for i in range(70, 0, -1):
        t = i * .013
        green = (int(25 + (1-t)*83), int(101 + (1-t)*109), int(84 + (1-t)*28))
        shape = [point(u/24, side * .47 * t * math.sin(math.pi*(u/24+.88)/1.8)**.8)
                 for side, sequence in ((-1, range(-21, 23)), (1, range(22, -22, -1))) for u in sequence]
        draw.polygon(shape, fill=green)
    draw.line([point(-1.13, .08), point(.87, 0)], fill="#bbf68f", width=max(1, int(r*.027)))
    for i in range(7):
        u = -.65 + i * .19
        extent = .35 * math.sin(math.pi*(u+.88)/1.8)
        for side in (-1, 1):
            draw.line([point(u, 0), point(u+.22, extent*side)], fill="#97e9a2", width=max(1, int(r*.012)))


def graph(draw, x, y, r, phase, accent):
    for i in range(-4, 5):
        offset = i * r / 4
        color = "#57456e" if i else "#b7a9cd"
        draw.line((x-r, y+offset, x+r, y+offset), fill=color)
        draw.line((x+offset, y-r, x+offset, y+r), fill=color)
    points = [(x+r*i/100, y+.48*r-r*(i/100)**2*1.23) for i in range(-100, 101)]
    draw.line(points, fill=accent, width=max(2, round(r*.034)))
    p = points[round(100 + 92*math.sin(phase*.8))]
    dot = r*.055
    draw.ellipse((p[0]-dot,p[1]-dot,p[0]+dot,p[1]+dot), fill="#f5e2ff")


def motion(draw, x, y, r, phase, accent):
    for i in range(10, 0, -1):
        size = r * (.4+i*.07)
        angle = phase*.4 + i*.19
        points = [(x+math.cos(angle+j*math.tau/4)*size, y+math.sin(angle+j*math.tau/4)*size) for j in range(4)]
        draw.line(points+points[:1], fill=accent if i%3==0 else "#6548a5", width=max(1, round(r*.021)))
    draw.ellipse((x-r*.09,y-r*.09,x+r*.09,y+r*.09), fill="#f6e9ff")


RENDERERS = {"leaf": leaf, "graph": graph, "motion": motion}


def frame(scene, size, time=0, caption=False, image_path=None):
    width, height = size
    if scene["kind"] == "image" and image_path:
        with Image.open(image_path) as source:
            image = ImageOps.contain(ImageOps.exif_transpose(source).convert("RGB"), size)
        canvas = Image.new("RGB", size, "#0f0d17")
        canvas.paste(image, ((width-image.width)//2, (height-image.height)//2))
    else:
        canvas = backdrop(size).copy()
    draw = ImageDraw.Draw(canvas)
    if scene["kind"] in RENDERERS:
        tall = width < height * 1.25
        accent = scene["accent"]
        r = min(width * (.26 if tall else .14), height * .24)
        RENDERERS[scene["kind"]](draw, width * (.5 if tall else .745), height * (.33 if tall else .51), r, time, accent)
        x, y = round(width*.09), round(height*(.59 if tall else .32))
        scale = min(width, height)
        face = font(max(14, round(scale*.092)), True)
        small = font(max(10, round(scale*.035)))
        label = scene.get("eyebrow", "")
        draw.rounded_rectangle((x, y-4, x+round(scale*.065), y-1), radius=2, fill=accent)
        y += round(scale*.035)
        if label:
            draw.text((x,y), label, font=small, fill=accent)
            y += round(scale*.082)
        limit = width * (.82 if tall else .43)
        for line in wrapped(draw, scene["title"], face, limit)[:4]:
            draw.text((x,y), line, font=face, fill="#f4f0fb")
            y += round(scale*.105)
        for line in wrapped(draw, scene["subtitle"], small, limit)[:3]:
            draw.text((x,y+scale*.027), line, font=small, fill="#bab1d0")
            y += round(scale*.047)
    if caption and scene["caption"]:
        face = font(max(12, round(min(size)*.041)))
        lines = wrapped(draw, scene["caption"], face, width*.86)
        for index, line in enumerate(lines):
            bounds = draw.textbbox((0, 0), line, font=face)
            x = (width-bounds[2])//2
            y = int(height*.94) - (len(lines)-index)*(face.size+4)
            draw.rounded_rectangle((x-8,y-2,x+bounds[2]+8,y+face.size+3), radius=4, fill="#100d17")
            draw.text((x,y), line, font=face, fill="white")
    return canvas


def png(image):
    output = io.BytesIO()
    image.save(output, "PNG")
    return output.getvalue()


def timestamps(seconds):
    ms = round(seconds * 1000)
    return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"


def subtitles(data):
    elapsed = 0
    entries = []
    for scene in data["scenes"]:
        end = elapsed + scene["duration"]
        if scene["caption"]:
            entries.append(f"{len(entries)+1}\n{timestamps(elapsed)} --> {timestamps(end)}\n{scene['caption']}\n")
        elapsed = end
    return "\n".join(entries)


def dependencies():
    return {name: bool(shutil.which(name)) for name in ("ffmpeg", "ffprobe", "ollama", "piper", "espeak-ng", "blender", "manim", "whisper-cli")}


def piper_model():
    configured = os.environ.get("SARY_PIPER_PT") or "~/.local/share/saryeditor/voices/pt_BR-faber-medium.onnx"
    if importlib.util.find_spec("piper"):
        model = Path(configured).expanduser().resolve()
        if model.suffix == ".onnx" and model.is_file() and model.with_suffix(".onnx.json").is_file():
            return model
    return None
