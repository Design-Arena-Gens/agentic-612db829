from __future__ import annotations

import pathlib
from typing import List

import pygltflib
import typer
from rich import print
from rich.table import Table

app = typer.Typer(add_completion=False)


def validate_scene(path: pathlib.Path) -> List[str]:
    errors: List[str] = []
    gltf = pygltflib.GLTF2().load(path)

    if not gltf.meshes:
        errors.append("Scene has no meshes.")

    material_channels = {"baseColorTexture", "metallicRoughnessTexture", "normalTexture"}
    for idx, material in enumerate(gltf.materials or []):
        missing = []
        pbr = material.pbrMetallicRoughness
        if pbr is None or pbr.baseColorTexture is None:
            missing.append("baseColor")
        if pbr is None or pbr.metallicRoughnessTexture is None:
            missing.append("metallicRoughness")
        if material.normalTexture is None:
            missing.append("normal")
        if missing:
            errors.append(f"Material {idx} missing channels: {', '.join(missing)}")

    lod_nodes = [node for node in gltf.nodes or [] if node.name and "_LOD" in node.name]
    if not lod_nodes:
        errors.append("Expected LOD nodes with _LOD suffix.")

    forcefield_nodes = [
        node for node in gltf.nodes or [] if node.name and "ForceField" in node.name
    ]
    if not forcefield_nodes:
        errors.append("Force-field geometry missing (no ForceField nodes).")

    return errors


@app.command()
def check(path: pathlib.Path = typer.Argument(..., file_okay=True, resolve_path=True)) -> None:
    """Validate exported FloatingCity glTF for required content."""
    if not path.exists():
        raise typer.BadParameter(f"File not found: {path}")
    errors = validate_scene(path)
    if errors:
        table = Table(title="FloatingCity Validation Report")
        table.add_column("Issue", style="red")
        for err in errors:
            table.add_row(err)
        print(table)
        raise typer.Exit(code=1)
    print(f"[green]Scene {path.name} looks good![/green]")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
