"""Exercise real provider downloads in an isolated library and reopen it offline."""
import argparse
import json
import tempfile
import zipfile
from pathlib import Path

from studio import ai, asset_providers
from studio.__main__ import demo
from studio.asset_library import Library

MAX_BYTES = 16 * 1024**2
CASES = (("polyhaven", "studio"), ("ambientcg", "sky"))


def sample(library, provider, query):
    items, _ = asset_providers.search(library.client, provider, "hdri", query, 0)
    for asset in items[:6]:
        _, variants = asset_providers.details(library.client, provider, asset["identifier"])
        options = [item for item in variants if 0 < item["size"] <= MAX_BYTES]
        if options:
            variant = min(options, key=lambda item: item["size"])
            return library.download(provider, asset["identifier"], variant["key"])
    raise RuntimeError("A busca não retornou um HDRI de até 16 MiB para o teste.")


def disconnected(*args, **kwargs):
    raise AssertionError("A reabertura offline tentou acessar um provedor.")


def validate_offline(folder, records):
    library = Library(folder / "resources")
    library.client.open = disconnected
    for record in records:
        opened = library.download(record["provider"], record["identifier"], record["variant"]["key"])
        if opened != record:
            raise RuntimeError("A variante reaberta difere da variante baixada.")
        for file in opened["files"]:
            if library.blob(file["blob"]).stat().st_size != file["size"]:
                raise RuntimeError("O arquivo cacheado está incompleto.")
    path = folder / "recursos.zip"
    library.export(path, library.entries())
    with zipfile.ZipFile(path) as bundle:
        manifest = json.loads(bundle.read("manifest.json"))
        if bundle.testzip() or {item["id"] for item in manifest["assets"]} != {item["id"] for item in records}:
            raise RuntimeError("ZIP inválido ou catálogo incompleto.")
        for item in manifest["assets"]:
            if item["license"] != "CC0-1.0" or not item["source"] or not item["license_url"]:
                raise RuntimeError("Origem ou licença ausente no manifesto.")
    print(f"Offline e ZIP: {len(records)} recurso(s) reaberto(s) sem acesso aos provedores.")


def validate_ollama(model, records):
    data = demo("sinal-de-valor")
    title = records[0]["title"]
    data["title"] = "Teste de iluminação HDRI"
    data["scenes"] = data["scenes"][:1]
    data["scenes"][0]["title"] = title
    data["scenes"][0]["caption"] = f"Use a iluminação HDRI {title} para compor esta cena."
    result = ai.select_resources(data, model, records)
    expected = {item["id"] for item in records}
    if result["scenes"][0].get("resources", {}).get("hdri") not in expected:
        raise RuntimeError("O modelo não selecionou um HDRI do catálogo baixado.")
    print(f"Ollama: {model} selecionou um HDRI real do catálogo offline.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ollama-model", help="Nome de um modelo já instalado no Ollama local.")
    parser.add_argument("--workdir", type=Path, default=Path.cwd(), help="Diretório para a biblioteca temporária.")
    args = parser.parse_args()
    failures = []
    with tempfile.TemporaryDirectory(prefix="sary-live-", dir=args.workdir) as temporary:
        folder = Path(temporary)
        library = Library(folder / "resources")
        records = []
        for provider, query in CASES:
            try:
                record = sample(library, provider, query)
                records.append(record)
                print(f"{provider}: {record['title']} ({record['variant']['size']} bytes) baixado pela API.")
            except (OSError, RuntimeError, ValueError, KeyError) as error:
                failures.append(f"{provider}: {error}")
        if records:
            validate_offline(folder, records)
        else:
            print("Offline e ZIP: aguardam o primeiro download real.")
        if args.ollama_model and records:
            validate_ollama(args.ollama_model, records)
        elif args.ollama_model:
            print("Ollama: aguardando um recurso baixado para testar a seleção.")
        else:
            print("Ollama: teste real não solicitado. Use --ollama-model para incluí-lo.")
    for failure in failures:
        print(f"Falha: {failure}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
