from __future__ import annotations

import math
import random
from direct.filter.FilterManager import FilterManager
from panda3d.core import (
    LVecBase3f,
    PNMImage,
    PTA_LVecBase3f,
    SamplerState,
    Shader,
    Texture,
)


class PostProcessPipeline:
    """Single pass composite shader that adds SSAO, bloom, and tone mapping."""

    def __init__(self, app) -> None:
        self.base = app
        self.manager = FilterManager(app.win, app.cam)
        self.color_tex = Texture("SceneColor")
        self.depth_tex = Texture("SceneDepth")
        self.scene_quad = self.manager.render_scene_into(
            colortex=self.color_tex,
            depthtex=self.depth_tex,
        )
        self.noise_tex = self._generate_noise_texture()
        self.ssao_kernel = self._generate_ssao_kernel(app.config.ssao_samples)

        self.shader = Shader.load(
            Shader.SL_GLSL,
            vertex="runtime/shaders/fullscreen.vert",
            fragment="runtime/shaders/postprocess_composite.frag",
        )

        self.output_quad = self.manager.render_quad_into(colortex=None, shader=self.shader)
        lens = app.camLens
        self.output_quad.set_shader_input("sceneTex", self.color_tex)
        self.output_quad.set_shader_input("depthTex", self.depth_tex)
        self.output_quad.set_shader_input("noiseTex", self.noise_tex)
        self.output_quad.set_shader_input("projectionMatrix", lens.get_projection_mat())
        self.output_quad.set_shader_input("invProjectionMatrix", lens.get_projection_mat_inv())
        self.output_quad.set_shader_input("cameraNearFar", (lens.get_near(), lens.get_far()))
        self.output_quad.set_shader_input("bloomStrength", app.config.bloom_strength)
        self.output_quad.set_shader_input("exposure", app.config.exposure)
        self.output_quad.set_shader_input("ssaoKernel", self.ssao_kernel)
        self.output_quad.set_shader_input("ssaoKernelSize", app.config.ssao_samples)

    def _generate_noise_texture(self) -> Texture:
        size = 4
        image = PNMImage(size, size, 3)
        for i in range(size * size):
            angle = random.uniform(0, math.tau)
            x = i % size
            y = i // size
            image.set_xel(
                x,
                y,
                0.5 * math.cos(angle) + 0.5,
                0.5 * math.sin(angle) + 0.5,
                random.random(),
            )
        noise_tex = Texture("SSAONoise")
        noise_tex.load(image)
        noise_tex.set_wrap_u(SamplerState.WMRepeat)
        noise_tex.set_wrap_v(SamplerState.WMRepeat)
        noise_tex.set_minfilter(SamplerState.FT_nearest)
        noise_tex.set_magfilter(SamplerState.FT_nearest)
        return noise_tex

    def _generate_ssao_kernel(self, sample_count: int) -> PTA_LVecBase3f:
        sample_count = max(8, min(sample_count, 32))
        kernel = PTA_LVecBase3f()
        for i in range(sample_count):
            sample = LVecBase3f(
                random.uniform(-1.0, 1.0),
                random.uniform(-1.0, 1.0),
                random.uniform(0.0, 1.0),
            )
            sample.normalize()
            scale = i / 32.0
            scale = 0.1 + 0.9 * (scale * scale)
            sample *= scale
            kernel.push_back(sample)
        return kernel
