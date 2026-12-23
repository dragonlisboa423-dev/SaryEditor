"""FFmpeg adapter with cancellable scene rendering and an atomic delivery path."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from .engine import dimensions, frame, piper_model, subtitles


INPUTS = {"mp4": "mov", "mov": "mov", "mkv": "matroska", "webm": "matroska",
          "wav": "wav", "mp3": "mp3", "ogg": "ogg", "flac": "flac", "m4a": "mov"}


def input_options(path):
    return ["-f", INPUTS[path.suffix[1:]], "-protocol_whitelist", "file"]


class Cancelled(Exception):
    pass


class Render:
    def __init__(self, data, height, fmt, media, output, report, cancelled):
        self.data, self.size = data, dimensions(data["ratio"], height)
        self.fmt, self.media, self.output = fmt, media, output
        self.report, self.cancelled = report, cancelled
        self.process = None

    def check(self):
        if self.cancelled.is_set():
            raise Cancelled()

    def command(self, args, frames=None, executable=None, cwd=None, progress=None):
        self.check()
        with tempfile.TemporaryFile(dir=self.output.parent) as log:
            program = executable or ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                                     "-threads", "2", "-filter_threads", "2", "-filter_complex_threads", "2"]
            self.process = subprocess.Popen(
                [*program, *map(str, args)],
                stdin=subprocess.PIPE if frames is not None else subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=log, cwd=cwd,
            )
            try:
                if frames is not None:
                    try:
                        for image in frames:
                            self.check()
                            self.process.stdin.write(image.tobytes())
                    except BrokenPipeError:
                        pass
                    finally:
                        try:
                            self.process.stdin.close()
                        except BrokenPipeError:
                            pass
                while self.process.poll() is None:
                    if progress:
                        progress()
                    if self.cancelled.wait(.2 if progress else .05):
                        self.process.kill()
                        break
                self.check()
                if self.process.wait():
                    log.seek(max(0, log.seek(0, 2)-2400))
                    raise RuntimeError(log.read().decode(errors="replace").strip() or "Falha no FFmpeg.")
            finally:
                if self.process.poll() is None:
                    self.process.kill()
                self.process.wait()
                self.process = None

    def asset(self, name):
        path = self.media / name
        if not path.is_file():
            raise ValueError(f"Arquivo de mídia ausente: {name}")
        return path.resolve()

    def video_scene(self, scene, destination, count, offset, total):
        fps = self.data["fps"]
        width, height = self.size
        encode = ["-an", "-frames:v", count, "-c:v", "libx264", "-threads", "2",
                  "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", destination]
        if scene["kind"] == "video":
            path = self.asset(scene["media"])
            self.command(["-ss", scene["trim"], *input_options(path), "-i", path,
                          "-vf", f"setpts=PTS/{scene['speed']},scale={width}:{height}:force_original_aspect_ratio=decrease,"
                                 f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps},"
                                 "tpad=stop_mode=clone:stop=-1", *encode])
            return
        image_path = self.asset(scene["media"]) if scene["kind"] == "image" else None

        def frames():
            still = frame(scene, self.size, caption=self.data["captions"], image_path=image_path) if image_path else None
            for index in range(count):
                if index % max(1, fps//4) == 0:
                    self.report(3 + 79 * (offset+index)/total, f"Compondo {scene['title']}")
                yield still if still is not None else frame(scene, self.size, index/fps, self.data["captions"])

        self.command(["-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{width}x{height}",
                      "-framerate", fps, "-i", "pipe:0", *encode], frames())

    def audio_scene(self, scene, folder, index, duration):
        destination = folder / f"audio-{index}.wav"
        narration = scene["narration"]
        if narration:
            text = folder / f"voice-{index}.txt"
            text.write_text(narration, encoding="utf-8")
            voice_speed = scene.get("voice_speed", 1)
            if scene.get("voice", "en") == "pt":
                model = piper_model()
                waveform = folder / f"voice-{index}.wav"
                if model is not None:
                    self.command(["-m", model, "-i", text, "-f", waveform, "--length-scale", 1/voice_speed],
                                 executable=[sys.executable, "-m", "studio.piper_worker"])
                    effects = "apad"
                elif espeak := shutil.which("espeak-ng"):
                    self.command(["-v", "pt-br", "-f", text, "-w", waveform], executable=[espeak])
                    effects = f"atempo={voice_speed},apad"
                else:
                    raise RuntimeError("Voz portuguesa indisponível. Configure o modelo Piper "
                                       "com SARY_PIPER_PT ou instale espeak-ng.")
                inputs = ["-i", waveform.resolve()]
            else:
                inputs = ["-f", "lavfi", "-i", f"flite=textfile={text.name}:voice=slt"]
                effects = f"atempo={voice_speed},apad"
            self.command([*inputs, "-af", effects, "-t", duration, "-ar", 48000, "-ac", 2, destination.resolve()], cwd=folder)
            return destination
        if scene["kind"] == "video":
            source = self.asset(scene["media"])
            probe = subprocess.run(
                ["ffprobe", "-v", "error", *input_options(source), "-select_streams", "a:0",
                 "-show_entries", "stream=index", "-of", "csv=p=0", str(source)],
                capture_output=True, timeout=8, check=True,
            )
            if probe.stdout.strip():
                self.command(["-ss", scene["trim"], *input_options(source), "-i", source,
                              "-vn", "-af", f"atempo={scene['speed']},apad", "-t", duration,
                              "-ar", 48000, "-ac", 2, destination])
                return destination
        self.command(["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", duration, destination])
        return destination

    @staticmethod
    def concat(folder, paths, name):
        path = folder / name
        path.write_text("".join(f"file '{item.name}'\n" for item in paths), encoding="utf-8")
        return path

    def run(self):
        self.check()
        self.output.parent.mkdir(parents=True, exist_ok=True)
        if self.fmt == "sary" and (self.data["audio"] or any(s["media"] for s in self.data["scenes"])):
            raise ValueError("Exporte projetos com mídia usando o backup do workspace. O formato Sary contém apenas referências locais.")
        with tempfile.TemporaryDirectory(prefix="render-", dir=self.output.parent) as tmp:
            folder = Path(tmp)
            result = folder / self.output.name
            if self.fmt == "sary":
                result.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            elif self.fmt == "srt":
                result.write_text(subtitles(self.data), encoding="utf-8")
            else:
                if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
                    raise RuntimeError("Instale FFmpeg e FFprobe e inclua os executáveis no PATH.")
                self.encode(folder, result)
            self.check()
            os.replace(result, self.output)

    def encode(self, folder, result):
        fps = self.data["fps"]
        scenes = self.data["scenes"]
        counts = [max(1, round(scene["duration"]*fps)) for scene in scenes]
        total = sum(counts)
        elapsed = 0
        video, audio = [], []
        for index, (scene, count) in enumerate(zip(scenes, counts)):
            self.report(3 + 79*elapsed/total, f"Cena {index+1} de {len(scenes)}")
            if self.fmt != "wav":
                destination = folder / f"video-{index}.mp4"
                self.video_scene(scene, destination, count, elapsed, total)
                video.append(destination)
            if self.fmt in ("wav", "mp4", "webm"):
                audio.append(self.audio_scene(scene, folder, index, count/fps))
            elapsed += count
        self.report(86, "Finalizando exportação")
        inputs = []
        if video:
            inputs += ["-f", "concat", "-safe", "1", "-i", self.concat(folder, video, "video.txt")]
        if audio:
            inputs += ["-f", "concat", "-safe", "1", "-i", self.concat(folder, audio, "audio.txt")]
        audio_index = int(bool(video))
        audio_map = ["-map", f"{audio_index}:a"]
        if audio and self.data["audio"]:
            soundtrack = self.asset(self.data["audio"])
            inputs += ["-stream_loop", "-1", *input_options(soundtrack), "-i", soundtrack]
            audio_map = ["-filter_complex",
                         f"[{audio_index+1}:a]volume={self.data['volume']}[music];"
                         f"[{audio_index}:a][music]amix=inputs=2:duration=first:normalize=0[a]",
                         "-map", "[a]"]
        if self.fmt == "mp4":
            self.command([*inputs, "-map", "0:v", *audio_map, "-c:v", "copy", "-c:a", "aac",
                          "-movflags", "+faststart", "-t", total/fps, result])
        elif self.fmt == "webm":
            self.command([*inputs, "-map", "0:v", *audio_map, "-c:v", "libvpx-vp9", "-threads", "2",
                          "-deadline", "good", "-cpu-used", "4", "-crf", "30", "-b:v", "0",
                          "-c:a", "libopus", "-t", total/fps, result])
        elif self.fmt == "wav":
            self.command([*inputs, *audio_map, "-c:a", "pcm_s16le", "-t", total/fps, result])
        elif self.fmt == "gif":
            self.command([*inputs, "-vf", "fps=12,scale=640:-2:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse",
                          "-loop", "0", result])
        elif self.fmt == "png":
            frames = folder / "frames"
            frames.mkdir()
            self.command([*inputs, "-threads", "2", frames / "frame-%06d.png"])
            shutil.make_archive(str(result.with_suffix("")), "zip", frames)
