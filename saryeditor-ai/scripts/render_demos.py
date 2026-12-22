import argparse
import json
from pathlib import Path
from threading import Event

from studio.engine import project
from studio.render import Render


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--height", type=int, choices=(360, 720, 1080), default=720)
    parser.add_argument("--project", choices=("saryquest", "trilhume", "sinal-de-valor"))
    args = parser.parse_args()
    for manifest in sorted(Path("demos").glob("*/projeto.sary")):
        if args.project and manifest.parent.name != args.project:
            continue
        data = project(json.loads(manifest.read_text(encoding="utf-8")))
        output = manifest.parent / "video.mp4"
        Render(data, args.height, "mp4", Path(".sary/media"), output,
               lambda progress, message: None, Event()).run()
        print(output, flush=True)


if __name__ == "__main__":
    main()
