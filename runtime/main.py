from __future__ import annotations

import pathlib
import sys
from typing import Optional

import typer
from rich import print

from .app import FloatingCityApp
from .configuration import RuntimeConfig

cli = typer.Typer(help="FloatingCity-HiRender Panda3D runtime entry point.")


@cli.command()
def run(
    scene: pathlib.Path = typer.Option(pathlib.Path("assets/export/FloatingCity.glb"), help="Path to glTF scene."),
    hdri: Optional[pathlib.Path] = typer.Option(None, "--hdri", help="Override HDRI sky map."),
    lod: int = typer.Option(0, min=0, max=2, help="Preferred LOD index to render (0=highest)."),
    fullscreen: bool = typer.Option(False, "--fullscreen/--windowed", help="Toggle fullscreen mode."),
    size: str = typer.Option("1600x900", "--size", metavar="WIDTHxHEIGHT", help="Window resolution."),
    stats: bool = typer.Option(False, "--stats", help="Show Panda3D performance stats overlay."),
    exposure: float = typer.Option(1.1, help="Tone mapping exposure multiplier."),
    bloom: float = typer.Option(0.85, help="Bloom strength multiplier."),
    ssao_samples: int = typer.Option(32, min=8, max=32, help="Number of SSAO samples (max 32)."),
) -> None:
    """Launch the FloatingCity Panda3D renderer."""
    width, height = (int(part) for part in size.lower().split("x"))
    config = RuntimeConfig(
        scene_path=scene,
        hdri_override=hdri,
        lod_bias=lod,
        fullscreen=fullscreen,
        window_size=(width, height),
        show_stats=stats,
        exposure=exposure,
        bloom_strength=bloom,
        ssao_samples=ssao_samples,
    )
    app = FloatingCityApp(config)
    app.run()


def main() -> None:
    if len(sys.argv) == 1:
        print("[bold yellow]No arguments supplied. Launching with defaults.[/bold yellow]")
    cli()


if __name__ == "__main__":
    main()
