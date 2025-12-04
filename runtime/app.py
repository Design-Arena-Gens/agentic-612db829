from __future__ import annotations

import math
import pathlib
from typing import List, Optional

from panda3d.core import (
    AmbientLight,
    AntialiasAttrib,
    DirectionalLight,
    Filename,
    Fog,
    NodePath,
    Shader,
    Texture,
    TransparencyAttrib,
    Vec3,
    Vec4,
    load_prc_file_data,
)
from direct.showbase.ShowBase import ShowBase
from direct.showbase.ShowBaseGlobal import globalClock
from direct.task import Task
from panda3d_gltf import GLTFLoader

from .configuration import RuntimeConfig
from .postprocess import PostProcessPipeline


class FloatingCityApp(ShowBase):
    def __init__(self, config: RuntimeConfig):
        self.config = config
        self._configure_prc()
        super().__init__()

        if not config.show_stats:
            self.setFrameRateMeter(False)
        else:
            self.setFrameRateMeter(True)

        self.forcefield_nodes: List[NodePath] = []
        self.water_nodes: List[NodePath] = []
        self.elapsed = 0.0

        self._load_scene()
        self._setup_environment()
        self._setup_forcefields()
        self._setup_water()
        self._setup_camera()
        self._setup_fog()
        self.postprocess = PostProcessPipeline(self)
        self.taskMgr.add(self._update_shaders, "UpdateShadersTask")
        self.accept("escape", self.userExit)

    # ------------------------------------------------------------------ #
    # Configuration & setup
    # ------------------------------------------------------------------ #

    def _configure_prc(self) -> None:
        width, height = self.config.window_size
        prc = "\n".join(
            [
                "window-title FloatingCity-HiRender",
                f"win-size {width} {height}",
                f"fullscreen {str(self.config.fullscreen).lower()}",
                "framebuffer-srgb true",
                "multisamples 4",
                "sync-video true",
                "textures-power-2 none",
                "default-fov 60",
            ]
        )
        load_prc_file_data("floatingcity", prc)

    def _load_scene(self) -> None:
        loader = GLTFLoader()
        if not self.config.scene_path.exists():
            raise FileNotFoundError(f"Scene not found: {self.config.scene_path}")
        model = loader.load_model(Filename.from_os_specific(str(self.config.scene_path)))
        model.reparent_to(self.render)
        model.set_shader_auto()
        model.set_antialias(AntialiasAttrib.MAuto)
        self.scene_root = model
        self._apply_lod_bias()

    def _apply_lod_bias(self) -> None:
        from collections import defaultdict

        groups = defaultdict(list)
        for node in self.render.find_all_matches("**/+GeomNode"):
            name = node.get_name()
            if "_LOD" in name:
                base, suffix = name.rsplit("_LOD", 1)
                try:
                    level = int(suffix)
                except ValueError:
                    continue
                groups[base].append((level, node))
            else:
                groups[name].append((0, node))

        for _, nodes in groups.items():
            nodes.sort(key=lambda entry: entry[0])
            target_index = min(self.config.lod_bias, nodes[-1][0])
            for level, node in nodes:
                if level == target_index:
                    node.show()
                else:
                    node.hide()

    def _setup_environment(self) -> None:
        self.render.set_shader_auto()
        self.camLens.set_near_far(0.5, 2000.0)
        self.render.set_antialias(AntialiasAttrib.MAuto)
        hdri_path = self.config.hdri_override or pathlib.Path("assets/hdri/sky_portal.hdr")
        if hdri_path.exists():
            sky_tex = self.loader.loadTexture(str(hdri_path))
            sky_tex.set_wrap_u(Texture.WMRepeat)
            sky_tex.set_wrap_v(Texture.WMClamp)
            self.render.set_shader_input("envMap", sky_tex)
        self.render.set_shader_input("sunDirection", Vec3(-0.4, 0.6, -0.7))

        sun = DirectionalLight("sun")
        sun.set_color(Vec4(1.15, 1.08, 0.95, 1.0))
        sun_np = self.render.attach_new_node(sun)
        sun_np.set_hpr(-45, -50, 0)
        self.render.set_light(sun_np)

        ambient = AmbientLight("sky_ambient")
        ambient.set_color(Vec4(0.18, 0.22, 0.26, 1.0))
        ambient_np = self.render.attach_new_node(ambient)
        self.render.set_light(ambient_np)

    def _setup_forcefields(self) -> None:
        shader = Shader.load(
            Shader.SL_GLSL,
            vertex="runtime/shaders/force_field.vert",
            fragment="runtime/shaders/force_field.frag",
        )
        for node in self.render.find_all_matches("**/*ForceField*"):
            node.set_shader(shader, priority=10)
            node.set_transparency(TransparencyAttrib.MDual)
            node.set_shader_input("time", 0.0)
            node.set_shader_input("shieldColor", Vec4(0.1, 0.7, 1.0, 1.0))
            node.set_depth_write(False)
            node.set_bin("transparent", 30)
            self.forcefield_nodes.append(node)

    def _setup_water(self) -> None:
        shader = Shader.load(
            Shader.SL_GLSL,
            vertex="runtime/shaders/water_reflection.vert",
            fragment="runtime/shaders/water_reflection.frag",
        )
        hdri_path = self.config.hdri_override or pathlib.Path("assets/hdri/sky_portal.hdr")
        env_tex = None
        if hdri_path.exists():
            env_tex = self.loader.loadTexture(str(hdri_path))
            env_tex.set_wrap_u(Texture.WMRepeat)
            env_tex.set_wrap_v(Texture.WMClamp)
        for node in self.render.find_all_matches("**/UpperWater*"):
            node.set_shader(shader, priority=8)
            if env_tex:
                node.set_shader_input("envMap", env_tex)
            node.set_shader_input("waterColor", Vec4(0.1, 0.3, 0.4, 1.0))
            node.set_shader_input("time", 0.0)
            node.set_transparency(TransparencyAttrib.MAlpha)
            self.water_nodes.append(node)

    def _setup_camera(self) -> None:
        self.disableMouse()
        self.camera.set_pos(180, -260, 140)
        self.camera.look_at(0, 0, 80)
        self.camLens.set_fov(70)

    def _setup_fog(self) -> None:
        fog = Fog("atmosphere")
        fog.set_color(0.08, 0.12, 0.17)
        fog.set_exp_density(0.002)
        self.render.set_fog(fog)

    # ------------------------------------------------------------------ #
    # Update loop
    # ------------------------------------------------------------------ #

    def _update_shaders(self, task: Task) -> int:
        self.elapsed += globalClock.get_dt()
        for node in self.forcefield_nodes:
            node.set_shader_input("time", self.elapsed)
        for node in self.water_nodes:
            node.set_shader_input("time", self.elapsed)
            node.set_shader_input("cameraPosition", self.camera.get_pos(self.render))
        return Task.cont
