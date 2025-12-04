from __future__ import annotations

import pathlib

from runtime.configuration import RuntimeConfig


def test_runtime_config_defaults() -> None:
    config = RuntimeConfig(
        scene_path=pathlib.Path("FloatingCity.glb"),
        hdri_override=None,
        lod_bias=0,
        fullscreen=False,
        window_size=(1600, 900),
        show_stats=False,
    )
    assert config.exposure == 1.1
    assert config.bloom_strength == 0.85
    assert config.ssao_samples == 32


def test_runtime_config_custom_values() -> None:
    config = RuntimeConfig(
        scene_path=pathlib.Path("FloatingCity.glb"),
        hdri_override=pathlib.Path("assets/hdri/custom.hdr"),
        lod_bias=1,
        fullscreen=True,
        window_size=(1920, 1080),
        show_stats=True,
        exposure=0.9,
        bloom_strength=0.5,
        ssao_samples=24,
    )
    assert config.exposure == 0.9
    assert config.bloom_strength == 0.5
    assert config.ssao_samples == 24
