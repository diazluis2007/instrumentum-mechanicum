"""Invariants of the converter (rule 21, protected oracle): properties over seeded inputs, not single examples."""

from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import convert  # noqa: E402

SEED = 20261207
CASES = 200


def invariant_round_trip() -> list[str]:
    """Celsius → Fahrenheit → Celsius gives back the input, for any temperature."""
    # req: 3d4db5, 9680ee
    rng = random.Random(SEED)
    for _ in range(CASES):
        c = rng.uniform(-273.15, 1e4)
        back = convert.fahrenheit_to_celsius(convert.celsius_to_fahrenheit(c))
        if abs(back - c) > 1e-9 * max(1.0, abs(c)):
            return [f"round trip of {c!r} gave {back!r}"]
    return []


def invariant_kelvin_is_celsius_shifted() -> list[str]:
    """Kelvin is Celsius plus 273.15 and never below zero above absolute zero."""
    # req: ba46cb
    rng = random.Random(SEED + 1)
    for _ in range(CASES):
        f = rng.uniform(-459.67, 1e4)
        k = convert.fahrenheit_to_kelvin(f)
        if abs(k - (convert.fahrenheit_to_celsius(f) + 273.15)) > 1e-9 or k < -1e-9:
            return [f"kelvin of {f!r} °F gave {k!r}"]
    return []
