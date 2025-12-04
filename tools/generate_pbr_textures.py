from __future__ import annotations

import math
import pathlib
import random

import numpy as np
from PIL import Image, ImageFilter
import typer
from rich import print

app = typer.Typer(add_completion=False)


def create_base_color(size: int, seed: int) -> Image.Image:
    rng = random.Random(seed)
    gradient = np.zeros((size, size, 3), dtype=np.float32)
    for y in range(size):
        t = y / size
        hue_shift = 0.02 * math.sin(6.0 * t + rng.random())
        gradient[y, :, 0] = 0.22 + 0.4 * t + hue_shift
        gradient[y, :, 1] = 0.25 + 0.3 * (1 - t) + hue_shift * 0.5
        gradient[y, :, 2] = 0.28 + 0.25 * t
    img = Image.fromarray((np.clip(gradient, 0.0, 1.0) * 255).astype(np.uint8))
    bricks = Image.new("RGB", (size, size))
    tile = int(size / 16)
    for y in range(0, size, tile):
        for x in range(0, size, tile):
            shade = int(120 + 30 * rng.random())
            for i in range(tile):
                if x + i < size:
                    bricks.putpixel((x + i, y), (shade, shade, shade))
    blend = Image.blend(img, bricks.filter(ImageFilter.GaussianBlur(radius=3)), 0.15)
    return blend


def create_scalar_map(size: int, base: float, variance: float, seed: int) -> Image.Image:
    rng = random.Random(seed)
    data = np.zeros((size, size), dtype=np.float32)
    for y in range(size):
        for x in range(size):
            noise = rng.random() * variance - variance * 0.5
            data[y, x] = np.clip(base + noise, 0.0, 1.0)
    img = Image.fromarray((data * 255).astype(np.uint8))
    return img


def create_normal_map(size: int, seed: int) -> Image.Image:
    rng = random.Random(seed)
    normal = np.zeros((size, size, 3), dtype=np.float32)
    for y in range(size):
        for x in range(size):
            nx = 0.5 + 0.2 * math.sin((x / size) * math.tau * 6 + rng.random())
            ny = 0.5 + 0.2 * math.sin((y / size) * math.tau * 6 + rng.random())
            normal[y, x] = [nx, ny, 1.0]
    img = Image.fromarray((np.clip(normal, 0.0, 1.0) * 255).astype(np.uint8))
    return img


@app.command()
def generate(
    output: pathlib.Path = typer.Argument(..., exists=False, file_okay=False, resolve_path=True),
    size: int = typer.Option(1024, min=128, max=4096, help="Texture resolution."),
    seed: int = typer.Option(1337, help="Random seed."),
) -> None:
    """Generate procedural PBR texture set (baseColor, metallic, roughness, normal)."""
    output.mkdir(parents=True, exist_ok=True)
    print(f"[bold cyan]Generating PBR textures in {output}[/bold cyan]")

    base_color = create_base_color(size, seed)
    base_color.save(output / "BaseColor.png")

    metallic = create_scalar_map(size, base=0.4, variance=0.2, seed=seed + 1)
    metallic.save(output / "Metallic.png")

    roughness = create_scalar_map(size, base=0.55, variance=0.25, seed=seed + 2)
    roughness.save(output / "Roughness.png")

    normal = create_normal_map(size, seed + 3)
    normal.save(output / "Normal.png")

    print("[green]Done.[/green]")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
