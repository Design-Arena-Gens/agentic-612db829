from __future__ import annotations

import math
import pathlib
from typing import Dict, Tuple

from PIL import Image
import typer
from rich import print

app = typer.Typer(add_completion=False)


def load_channel_images(texture_dir: pathlib.Path) -> Dict[str, Image.Image]:
    channels = {}
    for name in ("BaseColor", "Metallic", "Roughness", "Normal"):
        path = texture_dir / f"{name}.png"
        if not path.exists():
            raise FileNotFoundError(f"Missing texture channel: {path}")
        channels[name] = Image.open(path).convert("RGBA" if name == "BaseColor" else "RGB")
    return channels


def pack_atlas(textures: Dict[str, Image.Image], tile_count: int) -> Tuple[Image.Image, Dict[str, Tuple[int, int]]]:
    width, height = next(iter(textures.values())).size
    atlas_size = int(math.ceil(math.sqrt(tile_count)))
    atlas = Image.new("RGBA", (width * atlas_size, height * atlas_size))
    coords: Dict[str, Tuple[int, int]] = {}
    idx = 0
    for name, image in textures.items():
        x = (idx % atlas_size) * width
        y = (idx // atlas_size) * height
        atlas.paste(image.resize((width, height)), (x, y))
        coords[name] = (x, y)
        idx += 1
    return atlas, coords


@app.command()
def build(
    input_dir: pathlib.Path = typer.Argument(..., exists=True, file_okay=False, resolve_path=True),
    output: pathlib.Path = typer.Argument(..., exists=False, file_okay=True, resolve_path=True),
) -> None:
    """Combine individual PBR channels into an atlas image."""
    textures = load_channel_images(input_dir)
    atlas, coords = pack_atlas(textures, len(textures))
    output.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(output)

    manifest = {
        "width": atlas.width,
        "height": atlas.height,
        "tiles": {name: {"origin": origin, "size": textures[name].size} for name, origin in coords.items()},
    }
    manifest_path = output.with_suffix(".json")
    import json

    manifest_path.write_text(json.dumps(manifest, indent=2))
    print(f"[green]Atlas saved to {output}[/green]")
    print(f"[cyan]Lookup written to {manifest_path}[/cyan]")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
