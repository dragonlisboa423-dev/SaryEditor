import json
import shutil
import subprocess
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from threading import Event

from studio.__main__ import Store, demo
from studio.engine import dimensions, parse_source, piper_model, project, subtitles
from studio.render import Cancelled, Render

FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def probe(path):
    result = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                            capture_output=True, check=True, timeout=15)
    return json.loads(result.stdout)


class StudioTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def test_rejeita_codigo_com_acesso_a_arquivos(self):
        secret = self.path / "segredo.txt"
        secret.write_text("local")
        invalid = {
            "py": f"PROJECT = open({str(secret)!r}).read()",
            "js": f'export default require("node:fs").readFileSync({json.dumps(str(secret))});',
            "ts": 'import fs from "node:fs"; export default {};',
        }
        for language, source in invalid.items():
            with self.subTest(language=language), self.assertRaises(ValueError):
                parse_source(source, language)
        self.assertEqual(secret.read_text(), "local")

    def test_validacao_e_legendas(self):
        data = demo("saryquest")
        self.assertIn("00:00:06,000 --> 00:00:12,000", subtitles(data))
        self.assertEqual(dimensions("9:16", 720), (720, 1280))
        data["scenes"][0]["duration"] = -1
        with self.assertRaises(ValueError):
            project(data)

    def test_salvar_reabrir_e_recuperar_revisao(self):
        store = Store(self.path)
        data = store.read_project("saryquest")
        data["title"] = "Versão editada"
        store.save("saryquest", data)
        reopened = Store(self.path)
        self.assertEqual(reopened.read_project("saryquest")["title"], "Versão editada")
        with reopened.connect() as db:
            previous = db.execute("SELECT data FROM revisions WHERE project='saryquest'").fetchone()
        self.assertEqual(json.loads(previous["data"])["title"], "Fotossíntese")

    def test_diagnostico_sem_executaveis(self):
        from unittest.mock import patch
        from studio.engine import dependencies
        with patch("studio.engine.shutil.which", return_value=None):
            self.assertFalse(dependencies()["ffmpeg"])

    @unittest.skipUnless(FFMPEG, "requer FFmpeg e FFprobe")
    def test_publicidade_por_codigo_com_narracao_e_mp4(self):
        flite = subprocess.run(["ffmpeg", "-filters"], capture_output=True, text=True, check=True)
        if " flite " not in flite.stdout:
            self.skipTest("requer FFmpeg com libflite")
        source = Path("demos/sinal-de-valor/animacao.py").read_text(encoding="utf-8")
        data = parse_source(source, "py")
        data["scenes"] = data["scenes"][:1]
        data["scenes"][0]["duration"] = 2
        result = self.path / "ad.mp4"
        Render(data, 360, "mp4", self.path, result, lambda *_:None, Event()).run()
        info = probe(result)
        self.assertEqual({stream["codec_type"] for stream in info["streams"]}, {"video", "audio"})
        self.assertAlmostEqual(float(info["format"]["duration"]), 2, places=1)
        audio = subprocess.run(["ffmpeg","-v","error","-i",str(result),"-vn","-f","s16le","-"],
                               capture_output=True,check=True,timeout=10).stdout
        self.assertTrue(any(audio), "a faixa precisa conter fala")

    @unittest.skipUnless(FFMPEG, "requer FFmpeg e FFprobe")
    def test_importacao_corte_de_video_e_exportacao(self):
        store = Store(self.path)
        original = self.path / "entrada.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=red:s=160x90:r=24",
                        "-f","lavfi","-i","sine=frequency=440","-t","2","-threads","2",
                        "-c:v","libx264","-c:a","aac",str(original)],check=True,timeout=12)
        with original.open("rb") as source:
            asset = store.import_asset(original.name,(original.stat().st_size,source))
        data = demo("saryquest")
        data["scenes"] = [dict(data["scenes"][0],kind="video",media=asset["id"],trim=.75,duration=.5,speed=1.5)]
        output = self.path / "corte.mp4"
        Render(data,360,"mp4",store.media,output,lambda *_:None,Event()).run()
        self.assertAlmostEqual(float(probe(output)["format"]["duration"]),.5,places=1)

    @unittest.skipUnless(FFMPEG, "requer FFmpeg e FFprobe")
    def test_grafico_matematico_e_fila_com_cancelamento(self):
        store = Store(self.path)
        data = demo("trilhume")
        data["scenes"] = [dict(data["scenes"][0],duration=1)]
        first = store.submit(data,"mp4",360)
        second = store.submit(data,"srt",360)
        third = store.submit(data,"mp4",2160)
        store.cancel(third)
        deadline = time.monotonic()+20
        while store.job(second)["status"] in ("na fila","renderizando") and time.monotonic()<deadline:
            time.sleep(.05)
        self.assertEqual(store.job(first)["status"],"concluído",store.job(first)["message"])
        self.assertEqual(store.job(second)["status"],"concluído")
        self.assertEqual(store.job(third)["status"],"cancelado")
        output = store.output / store.job(first)["filename"]
        self.assertEqual(probe(output)["streams"][0]["height"],360)
        self.assertFalse((store.output/store.job(third)["filename"]).exists())

    @unittest.skipUnless(FFMPEG, "requer FFmpeg e FFprobe")
    def test_cancelamento_ativo_nao_publica_arquivo_parcial(self):
        cancel = Event()
        data = demo("trilhume")
        output = self.path / "abortado.mp4"

        def progress(value, message):
            if value > 3:
                cancel.set()

        with self.assertRaises(Cancelled):
            Render(data,360,"mp4",self.path,output,progress,cancel).run()
        self.assertFalse(output.exists())

    def test_recuperacao_de_job_interrompido(self):
        store = Store(self.path)
        with store.connect() as db:
            db.execute("INSERT INTO jobs(id,status) VALUES ('abrupto','renderizando')")
        reopened = Store(self.path)
        self.assertEqual(reopened.job("abrupto")["status"],"interrompido")


    def test_backup_abre_banco_em_workspace_separado(self):
        workspace = self.path / "original"
        store = Store(workspace)
        data = demo("trilhume")
        data["title"] = "Cópia de segurança"
        store.save("trilhume", data)
        archive = store.backup(self.path)
        restored = self.path / "restaurado"
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(restored)
        self.assertEqual(Store(restored).read_project("trilhume")["title"], data["title"])

    @unittest.skipUnless(FFMPEG and piper_model(), "requer Piper e uma voz PT configurada")
    def test_narracao_portuguesa(self):
        data = demo("saryquest")
        data["scenes"] = [dict(data["scenes"][0],duration=2)]
        output = self.path / "voz.wav"
        Render(data,360,"wav",self.path,output,lambda *_:None,Event()).run()
        import wave
        with wave.open(str(output)) as audio:
            self.assertEqual(audio.getframerate(),48000)
            self.assertTrue(any(audio.readframes(48000)))

    @unittest.skipUnless(FFMPEG, "requer FFmpeg e FFprobe")
    def test_formatos_complementares(self):
        data = demo("trilhume")
        data["scenes"] = [dict(data["scenes"][0],duration=.25)]
        for fmt, extension in (("webm","webm"),("gif","gif"),("png","zip"),("sary","sary")):
            with self.subTest(fmt=fmt):
                output = self.path / f"saida.{extension}"
                Render(data,360,fmt,self.path,output,lambda *_:None,Event()).run()
                if fmt == "png":
                    with zipfile.ZipFile(output) as bundle:
                        self.assertEqual(len(bundle.namelist()),6)
                elif fmt == "sary":
                    self.assertEqual(project(json.loads(output.read_text(encoding="utf-8"))),data)
                else:
                    self.assertEqual(probe(output)["streams"][0]["codec_type"],"video")


if __name__ == "__main__":
    unittest.main()
