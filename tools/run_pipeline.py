from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import typer
from rich import print

app = typer.Typer(add_completion=False, help="High level automation for the FloatingCity pipeline.")


def run_command(cmd: list[str], cwd: Path | None = None) -> None:
    print(f"[bold blue]$ {' '.join(cmd)}[/bold blue]")
    subprocess.run(cmd, cwd=cwd, check=True)


@app.command()
def full(
    blender_executable: Path = typer.Option("blender", help="Path to Blender executable."),
    project_root: Path = typer.Option(Path.cwd(), help="Root of the project."),
) -> None:
    """Generate textures, run the Blender procedural build, validate, and launch runtime."""
    textures_dir = project_root / "assets" / "textures"
    hdri_path = project_root / "assets" / "hdri" / "sky_portal.hdr"
    export_path = project_root / "assets" / "export" / "FloatingCity.glb"

    run_command([sys.executable, "tools/generate_pbr_textures.py", str(textures_dir)], cwd=project_root)
    run_command(
        [
            str(blender_executable),
            "--background",
            "--python",
            "blender/procedural_floating_city.py",
            "--",
            "--output",
            str(export_path),
            "--texture-dir",
            str(textures_dir),
            "--hdri",
            str(hdri_path),
        ],
        cwd=project_root,
    )
    run_command([sys.executable, "tools/validate_scene.py", str(export_path)], cwd=project_root)
    run_command([sys.executable, "runtime/main.py", "--scene", str(export_path)], cwd=project_root)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
