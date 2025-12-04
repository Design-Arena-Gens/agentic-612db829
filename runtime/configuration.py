from __future__ import annotations

import pathlib
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass
class RuntimeConfig:
    scene_path: pathlib.Path
    hdri_override: Optional[pathlib.Path]
    lod_bias: int
    fullscreen: bool
    window_size: Tuple[int, int]
    show_stats: bool
    exposure: float = 1.1
    bloom_strength: float = 0.85
    ssao_samples: int = 32
