from __future__ import annotations

import pathlib
from typing import Iterable, List

import trimesh
import typer
from rich import print

app = typer.Typer(add_completion=False)


def clean_existing_lods(scene: trimesh.Scene) -> None:
    for node_name, geom_name in list(scene.graph.nodes_geometry):
        if "_LOD" in geom_name:
            try:
                scene.graph.remove_node(node_name)
            except Exception:
                scene.graph.delete_node(node_name)
            scene.geometry.pop(geom_name, None)


def generate_lod_meshes(mesh: trimesh.Trimesh, levels: Iterable[float]) -> List[trimesh.Trimesh]:
    lods: List[trimesh.Trimesh] = []
    for ratio in levels:
        target_faces = max(int(len(mesh.faces) * ratio), 64)
        try:
            simplified = mesh.simplify_quadratic_decimation(target_faces)
        except BaseException as exc:
            print(f"[yellow]Failed to simplify mesh ({exc}). Skipping level {ratio}.[/yellow]")
            continue
        lods.append(simplified)
    return lods


@app.command()
def build(
    input_path: pathlib.Path = typer.Argument(..., exists=True, file_okay=True, resolve_path=True),
    output_path: pathlib.Path = typer.Argument(..., exists=False, file_okay=True, resolve_path=True),
    ratios: str = typer.Option("0.5,0.2", help="Comma separated triangle ratios for LOD1, LOD2..."),
) -> None:
    """Generate new LOD meshes using quadratic decimation and export a glTF/glb."""
    scene = trimesh.load(input_path, force="scene")
    clean_existing_lods(scene)

    levels = [float(r.strip()) for r in ratios.split(",") if r.strip()]
    if not levels:
        raise typer.BadParameter("Provide at least one ratio.")

    processed = 0
    for node_name, geom_name in list(scene.graph.nodes_geometry):
        if geom_name not in scene.geometry:
            continue
        if "_LOD" in geom_name:
            continue
        geometry = scene.geometry[geom_name]
        if not isinstance(geometry, trimesh.Trimesh):
            continue
        lod_meshes = generate_lod_meshes(geometry, levels)
        for idx, lod_mesh in enumerate(lod_meshes, start=1):
            lod_geom_name = f"{geom_name}_LOD{idx}"
            lod_node_name = f"{node_name}_LOD{idx}"
            scene.graph.add_geometry(
                geometry=lod_mesh,
                node_name=lod_node_name,
                geom_name=lod_geom_name,
                transform=None,
                parent=node_name,
            )
        processed += 1

    output_path.parent.mkdir(parents=True, exist_ok=True)
    scene.export(output_path)
    print(f"[green]LOD generation complete for {processed} meshes.[/green]")
    print(f"[cyan]Export saved to {output_path}[/cyan]")


def main() -> None:
    app()


if __name__ == "__main__":
    main()
