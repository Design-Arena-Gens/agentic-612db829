from __future__ import annotations

import math
import pathlib

import imageio.v2 as imageio
import numpy as np
import typer
from rich import print

app = typer.Typer(add_completion=False)


@app.command()
def generate(
    output: pathlib.Path = typer.Argument(..., file_okay=True, resolve_path=True),
    width: int = typer.Option(1024, min=128, max=4096),
    height: int = typer.Option(512, min=64, max=2048),
) -> None:
    """Generate an analytic HDRI sky dome."""
    data = np.zeros((height, width, 3), dtype=np.float32)
    for y in range(height):
        v = y / height
        for x in range(width):
            u = x / width
            sun = max(0.0, 1.0 - 40.0 * math.dist((u, v), (0.55, 0.2)))
            horizon = math.exp(-4.0 * abs(v - 0.5))
            blue = 0.15 + 0.6 * (1.0 - v) + 0.1 * math.sin(u * math.tau * 2.0)
            data[y, x, :] = [
                0.12 + 0.6 * (1.0 - v) + sun * 16.0,
                0.20 + 0.45 * (1.0 - v) + sun * 12.0,
                blue + sun * 8.0 + 0.2 * horizon,
            ]
    output.parent.mkdir(parents=True, exist_ok=True)
    imageio.imwrite(output, data, format="HDR")
    print(f"[green]HDRI written to {output}[/green]")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
