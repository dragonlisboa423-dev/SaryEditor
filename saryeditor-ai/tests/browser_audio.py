"""Test actual scene narration playback and an audible MP4 in Chromium."""
import json
import os
import re
import subprocess

from playwright.sync_api import expect, sync_playwright

target = os.environ.get("SARY_TEST_URL", "http://127.0.0.1:3000").rstrip("/")
voice = os.environ.get("SARY_TEST_VOICE", "en")
text = "A prévia do editor tem narração." if voice == "pt" else "The editor preview plays narration."
project = {"title": f"Teste de áudio {voice}", "scenes": [{"title": "A narração", "duration": 4, "voice": voice}]}

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ.get("SARY_CHROMIUM", "/usr/bin/chromium"),
                                         args=["--no-sandbox"])
    page = browser.new_page()
    response = page.request.post(target + "/api/projects/new", data={"data": project})
    assert response.ok, response.text()
    project_id = response.json()["id"]
    page.goto(target + "/#edicao")
    page.get_by_label("Projeto aberto").select_option(project_id)
    expect(page.get_by_role("img", name="A narração")).to_be_visible()
    page.get_by_role("button", name="Voz", exact=True).click()
    page.get_by_label("Narração da cena").fill(text)
    expect(page.get_by_role("button", name="Ouvir narração")).to_be_enabled(timeout=30000)
    page.get_by_role("button", name="Ouvir narração").click()
    page.wait_for_function("""() => {
      const audio = document.querySelector('audio[aria-label="Narração da prévia"]')
      return audio && !audio.paused && audio.currentTime > .15
    }""", timeout=10000)
    page.get_by_role("button", name="Pausar").click()
    page.wait_for_function("""() => document.querySelector('audio[aria-label="Narração da prévia"]').paused""")
    page.get_by_role("button", name="Exportar", exact=True).click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Resolução").select_option("360")
    dialog.get_by_role("button", name="Adicionar à fila").click()
    job = dialog.locator(".job").filter(has_text=project["title"]).first
    expect(job.get_by_text("MP4 · concluído")).to_be_visible(timeout=30000)
    with page.expect_download() as record:
        job.get_by_role("link", name="Baixar arquivo").click()
    path = record.value.path()
    streams = subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(path),
    ])
    assert {"codec_type": "audio", "codec_name": "aac"} in json.loads(streams)["streams"]
    volume = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-vn", "-af", "volumedetect",
                             "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    max_volume = re.search(r"max_volume:\s*(-?[0-9.]+) dB", volume)
    assert max_volume and float(max_volume[1]) > -50, volume
    print(f"Narração {voice}: reproduziu, pausou e exportou MP4 com áudio AAC audível.")
    browser.close()
