import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from studio import ai, asset_providers, resource_preview
from studio.__main__ import Store, demo
from studio.asset_library import Library

POLY_API = "https://api.polyhaven.com/"
AMBIENT_API = asset_providers.AMBIENT_API
POLY_CDN = "https://dl.polyhaven.org/"
AMBIENT_CDN = "https://ambientcg.com/get?file="
MODEL = b"gltf data"
DEPENDENCY = b"binary data"
HDR = b"high dynamic range"


def file_info(url, contents):
    return dict(url=url, size=len(contents), md5=hashlib.md5(contents, usedforsecurity=False).hexdigest())


class Response(io.BytesIO):
    def __init__(self, contents):
        super().__init__(contents)
        self.headers = {"Content-Length": str(len(contents))}


class FakeProviders:
    def __init__(self):
        self.transfers = []
        self.urls = []

    def json(self, provider, url):
        self.urls.append(url)
        if url.startswith(AMBIENT_API):
            download = dict(file_info(AMBIENT_CDN + "Sky001_2K.hdr", HDR), extension="hdr", attributes="2K")
            return {"assets": [{"id": "Sky001", "type": "hdri", "title": "Overcast sky", "downloads": [download]}]}
        if url == POLY_API + "assets?t=models":
            return {"rock": {"type": 2, "name": "Mossy rock", "tags": ["forest"]}}
        if url == POLY_API + "info/rock":
            return {"type": 2, "name": "Mossy rock", "tags": ["forest"]}
        if url == POLY_API + "files/rock":
            variant = dict(file_info(POLY_CDN + "rock.gltf", MODEL),
                           include={"textures/rock.bin": file_info(POLY_CDN + "rock.bin", DEPENDENCY)})
            return {"gltf": {key: {"gltf": variant} for key in ("1k", "2k")}}
        raise AssertionError(f"Unexpected metadata request: {provider} {url}")

    def open(self, provider, url):
        data = {
            POLY_CDN + "rock.gltf": MODEL,
            POLY_CDN + "rock.bin": DEPENDENCY,
            AMBIENT_CDN + "Sky001_2K.hdr": HDR,
        }
        if url not in data:
            raise RuntimeError("Miniatura indisponível na fixture.")
        self.transfers.append(url)
        return Response(data[url])


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = Store(self.root)
        self.library = self.store.resources
        self.client = FakeProviders()
        self.library.client = self.client

    def test_batch_deduplicates_files_and_remains_available_after_restart(self):
        assets, more = asset_providers.search(self.client, "polyhaven", "model", "moss forest", 0)
        self.assertEqual([item["identifier"] for item in assets], ["rock"])
        self.assertFalse(more)
        assets, _ = asset_providers.search(self.client, "ambientcg", "hdri", "sky", 0)
        self.assertEqual(assets[0]["identifier"], "Sky001")
        self.assertIn("type=hdri", self.client.urls[-1])
        items = [
            dict(provider="polyhaven", identifier="rock", variant="1k-gltf"),
            dict(provider="polyhaven", identifier="rock", variant="2k-gltf"),
            dict(provider="ambientcg", identifier="Sky001", variant="2k-hdr"),
        ]
        job = self.library.enqueue(items + [items[0]])
        self.library.tasks.join()
        result = self.library.job(job)
        self.assertTrue(result["done"])
        self.assertEqual(result["total"], 3)
        records = [self.library.get(item["id"]) for item in result["results"]]
        self.assertCountEqual(self.client.transfers, [POLY_CDN + "rock.gltf", POLY_CDN + "rock.bin",
                                                     AMBIENT_CDN + "Sky001_2K.hdr"])
        reopened = Library(self.library.folder)
        with patch.object(reopened.client, "open", side_effect=RuntimeError("offline")):
            self.assertEqual(reopened.download("polyhaven", "rock", "1k-gltf"), records[0])
            self.assertEqual(reopened.options("polyhaven", "rock")["options"][0]["cached"], records[0]["id"])
            reopened.export(self.root / "pack.zip", reopened.entries())
        with zipfile.ZipFile(self.root / "pack.zip") as package:
            manifest = json.loads(package.read("manifest.json"))
            self.assertEqual(manifest["version"], 1)
            self.assertEqual(len(manifest["assets"]), 3)
            model = next(item for item in manifest["assets"] if item["kind"] == "model")
            self.assertEqual(package.read(model["files"][1]["path"]), DEPENDENCY)
            self.assertIn(b"CC0-1.0", package.read("LICENSES.txt"))
        project = demo("sinal-de-valor")
        project["scenes"][0]["resources"] = {"model": records[0]["id"], "hdri": records[2]["id"]}
        self.store.save("sinal-de-valor", project)
        self.assertEqual(self.store.read_project("sinal-de-valor")["scenes"][0]["resources"],
                         project["scenes"][0]["resources"])
        with zipfile.ZipFile(self.store.backup(self.root)) as backup:
            self.assertIn("resources/catalog/" + records[0]["id"] + ".json", backup.namelist())
            self.assertEqual(len([name for name in backup.namelist() if name.startswith("resources/files/")]), 3)

    def test_failed_integrity_check_does_not_publish_a_variant(self):
        with patch.object(self.client, "open", return_value=Response(b"!" * len(MODEL))):
            with self.assertRaisesRegex(ValueError, "checksum"):
                self.library.download("polyhaven", "rock", "1k-gltf")
        self.assertEqual(self.library.entries(), [])
        self.assertEqual(list(self.library.blobs.iterdir()), [])

    def test_rejects_invalid_archive_and_external_urls(self):
        path = self.root / "bad.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("../outside.hdr", HDR)
        with self.assertRaises(ValueError):
            resource_preview.unpack(path, self.root / "stage")
        self.assertFalse((self.root / "outside.hdr").exists())
        for url in ("http://ambientcg.com/get", "https://ambientcg.com@localhost/",
                    "https://cdn.polyhaven.com.example.com/test"):
            with self.assertRaises(ValueError):
                asset_providers.valid_url("ambientcg", url)

    def test_ollama_references_must_belong_to_scene_shortlist_and_kind(self):
        model = self.library.download("polyhaven", "rock", "1k-gltf")
        hdri = self.library.download("ambientcg", "Sky001", "2k-hdr")
        answer = {"selections": [{"index": 0, "model": model["id"], "texture": model["id"], "hdri": hdri["id"]},
                                 {"index": 91, "model": model["id"]},
                                 {"index": 1, "hdri": "0" * 32}]}
        with patch.object(ai, "models", return_value=["local"]), patch.object(
            ai, "call", return_value={"message": {"content": json.dumps(answer)}},
        ):
            result = ai.select_resources(demo("sinal-de-valor"), "local", self.library.entries())
        self.assertEqual(result["scenes"][0]["resources"], {"model": model["id"], "hdri": hdri["id"]})
        self.assertNotIn("resources", result["scenes"][1])
