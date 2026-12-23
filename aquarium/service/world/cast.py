"""Who lives in the tank: aquarium/scene/species.json turned into one row per animal.

Slots count through the whole cast (species order, then animal), so a species' pool is the block
``first .. first + count`` and an animal's instance index in its pool is ``slot - first``.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from aquarium.service.protocol import ROST

SPECIES = Path(__file__).resolve().parents[2] / "scene" / "species.json"


class Cast:
    def __init__(self, seed: int, path: Path = SPECIES):
        self.species = sorted(json.loads(Path(path).read_text())["species"], key=lambda s: s["id"])
        self.by_name = {s["name"]: s for s in self.species}
        rng = np.random.default_rng([seed, 1])
        self.first, sp, group, variant, length = {}, [], [], [], []
        n = groups = 0
        for s in self.species:
            c = s["count"]
            if c > s["capacity"]:
                raise ValueError(f"{s['name']}: count {c} is over its capacity {s['capacity']}")
            self.first[s["id"]] = n
            n += c
            share = np.cumsum(s["shares"]) / np.sum(s["shares"])
            g = np.searchsorted(share, (np.arange(c) + 0.5) / c)
            # the rarer colour forms are spread evenly through the groups: every harem has its males
            v = np.searchsorted(np.cumsum(s["variants"])[:-1], _spread(c), side="right")
            scale = np.asarray(s.get("variant_length", [1.0] * len(s["variants"])))[v]
            sp.append(np.full(c, s["id"]))
            group.append(groups + g)
            variant.append(v)
            length.append(s["length"] * scale * np.clip(rng.normal(1, 0.08, c), 0.8, 1.2))
            groups += len(s["shares"])
        self.n = n
        self.sp, self.group = np.concatenate(sp), np.concatenate(group)
        self.variant, self.length = np.concatenate(variant), np.concatenate(length)
        self.seed = rng.integers(1, 2**32, n, dtype=np.uint32)
        self.tint = _tints(rng, n)

    def slots(self, name: str) -> np.ndarray:
        s = self.by_name[name]
        return np.arange(self.first[s["id"]], self.first[s["id"]] + s["count"])

    def column(self, key: str, default=None) -> np.ndarray:
        """A species setting, one value per animal."""
        return np.array([s.get(key, default) if default is not None else s[key] for s in self.species])[self.sp]

    def roster(self) -> np.ndarray:
        r = np.zeros(self.n, ROST)
        r["slot"], r["species"], r["variant"] = np.arange(self.n), self.sp, self.variant
        r["scale"], r["tint"], r["seed"] = self.length, self.tint, self.seed
        return r

    def control_list(self) -> list[dict]:
        return [{k: s[k] for k in ("id", "name", "mesh", "capacity", "wpo_cm")} for s in self.species]


def _spread(count: int) -> np.ndarray:
    """Even draws in 0..1 whose order is scattered, so one male follows every nine or so females."""
    return np.modf((np.arange(count) + 0.5) * 0.61803398875)[0]


def _tints(rng, n: int) -> np.ndarray:
    """Individuals differ a little in lightness and warmth; a multiplier, 255 = 1."""
    light, warm = rng.uniform(0.86, 1.0, n), rng.normal(0, 0.02, n)
    rgb = np.clip(np.stack([light * (1 + warm), light, light * (1 - warm)], 1), 0, 1)
    return np.c_[np.rint(rgb * 255), np.full(n, 255)].astype(np.uint8)
