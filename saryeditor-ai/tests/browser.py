"""Functional smoke test against an already-running local server."""
import os
import re

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as playwright:
    browser = playwright.chromium.launch(executable_path=os.environ.get("SARY_CHROMIUM", "/usr/bin/chromium"),
                                          args=["--no-sandbox"])
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(os.environ.get("SARY_TEST_URL", "http://127.0.0.1:3000").rstrip("/") + "/#edicao")
    expect(page.get_by_role("img", name="Fotossíntese")).to_be_visible()
    if os.environ.get("SARY_SCREENSHOT"):
        page.screenshot(path=os.environ["SARY_SCREENSHOT"])
    page.get_by_role("button", name="Reproduzir").click()
    expect(page.get_by_role("button", name="Pausar")).to_be_visible()
    expect(page.locator(".clock b")).not_to_have_text("00:00.00")
    page.get_by_role("button", name="Pausar").click()
    page.get_by_role("button", name="Próxima cena").click()
    expect(page.get_by_role("img", name="A energia da luz")).to_be_visible()
    page.get_by_role("button", name="Exportar", exact=True).click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Formato").select_option("srt")
    dialog.get_by_role("button", name="Adicionar à fila").click()
    job = dialog.locator(".job").first
    expect(job.get_by_text("SRT · concluído")).to_be_visible(timeout=15000)
    with page.expect_download() as record:
        job.get_by_role("link", name="Baixar arquivo").click()
    assert record.value.suggested_filename.endswith(".srt")
    expect(dialog.get_by_role("button",name="Fechar")).to_be_visible()
    dialog.get_by_role("button",name="Fechar").click()
    page.get_by_role("button", name="Código", exact=True).click()
    expect(page.get_by_label("Código da composição")).to_have_value(re.compile("export default"))
    page.get_by_label("Código da composição").fill('export default require("fs");')
    page.get_by_role("button", name="Validar e aplicar").click()
    expect(page.locator(".console")).to_contain_text("Expecting value")
    browser.close()
    print("Fluxo Chromium validado: prévia, reprodução, troca de cena, SRT e diagnóstico de código.")
