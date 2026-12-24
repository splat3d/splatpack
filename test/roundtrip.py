#!/usr/bin/env python3
"""Pack a made-up scene, read it back with splat-transform, and compare every value.

    python3 test/roundtrip.py ./splatpack

Needs Python 3.10+ and Node's npx. splat-transform is PlayCanvas's own SOG reader.
Splats sit on a grid, so each one is found again by its position.
"""

import math
import random
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

READER = "@playcanvas/splat-transform@3.13.1"
SIDE = 14  # splats along each edge of the grid
COLOURS = 40  # different sets of view-dependent colour
REST_COUNTS = (0, 9, 24, 45)

BASE = ["x", "y", "z", "f_dc_0", "f_dc_1", "f_dc_2", "opacity"]
BASE += [f"scale_{i}" for i in range(3)] + [f"rot_{i}" for i in range(4)]

# The largest error allowed for each kind of value, after packing and reading back.
LIMITS = {"position": 0.001, "colour": 0.02, "scale": 0.02, "opacity": 1 / 255, "rotation": 0.01, "rest": 0.02}


def make_scene(rest: int) -> tuple[list[str], list[list[float]]]:
    rng = random.Random(rest)
    palette = [[rng.uniform(-0.5, 0.5) for _ in range(rest)] for _ in range(COLOURS)]
    rows = []
    for i in range(SIDE**3):
        place = [i % SIDE, i // SIDE % SIDE, i // SIDE**2]
        dc = [rng.uniform(-1.5, 1.5) for _ in range(3)]
        size = [rng.uniform(-6, -2) for _ in range(3)]
        turn = [rng.gauss(0, 1) for _ in range(4)]
        rows.append([*map(float, place), *dc, rng.uniform(-4, 4), *size, *turn, *palette[i % COLOURS]])
    rng.shuffle(rows)
    return BASE + [f"f_rest_{i}" for i in range(rest)], rows


def write_ply(path: Path, names: list[str], rows: list[list[float]]) -> None:
    header = ["ply", "format binary_little_endian 1.0", f"element vertex {len(rows)}"]
    header += [f"property float {name}" for name in names] + ["end_header", ""]
    body = b"".join(struct.pack(f"<{len(names)}f", *row) for row in rows)
    path.write_bytes("\n".join(header).encode() + body)


def read_ply(path: Path) -> list[dict[str, float]]:
    head, body = path.read_bytes().split(b"end_header\n", 1)
    names = [line.split()[2] for line in head.decode().splitlines() if line.startswith("property float ")]
    step = struct.calcsize(f"<{len(names)}f")
    return [dict(zip(names, struct.unpack_from(f"<{len(names)}f", body, at))) for at in range(0, len(body), step)]


def unit(turn: list[float]) -> list[float]:
    length = math.sqrt(sum(x * x for x in turn))
    return [x / length for x in turn]


def errors(want: dict[str, float], got: dict[str, float], rest: int) -> dict[str, float]:
    def gap(names: list[str]) -> float:
        return max((abs(want[n] - got[n]) for n in names), default=0.0)

    a, b = (unit([splat[f"rot_{i}"] for i in range(4)]) for splat in (want, got))
    # q and -q are the same rotation.
    sign = math.copysign(1, sum(x * y for x, y in zip(a, b)))
    alpha = [1 / (1 + math.exp(-splat["opacity"])) for splat in (want, got)]
    return {
        "position": gap(["x", "y", "z"]),
        "colour": gap([f"f_dc_{i}" for i in range(3)]),
        "scale": gap([f"scale_{i}" for i in range(3)]),
        "opacity": abs(alpha[0] - alpha[1]),
        "rotation": max(abs(x - sign * y) for x, y in zip(a, b)),
        "rest": gap([f"f_rest_{i}" for i in range(rest)]),
    }


def check(packer: str, rest: int, folder: Path) -> bool:
    names, rows = make_scene(rest)
    ply, sog, back = folder / "in.ply", folder / "out.sog", folder / "back.ply"
    write_ply(ply, names, rows)
    subprocess.run([packer, str(ply), str(sog)], check=True, capture_output=True)
    subprocess.run(["npx", "--yes", READER, "-w", str(sog), str(back)], check=True, capture_output=True)

    found = {tuple(round(s[a]) for a in "xyz"): s for s in read_ply(back)}
    if len(found) != len(rows):
        print(f"FAIL {rest:2} f_rest columns: {len(rows)} splats in, {len(found)} places out")
        return False

    worst = dict.fromkeys(LIMITS, 0.0)
    for row in rows:
        want = dict(zip(names, row))
        for kind, error in errors(want, found[tuple(round(want[a]) for a in "xyz")], rest).items():
            worst[kind] = max(worst[kind], error)

    ok = all(worst[kind] <= limit for kind, limit in LIMITS.items())
    print("ok  " if ok else "FAIL", f"{rest:2} f_rest columns:", ", ".join(f"{k} {v:.4f}" for k, v in worst.items()))
    return ok


def main() -> int:
    packer = str(Path(sys.argv[1]).resolve())
    with tempfile.TemporaryDirectory() as folder:
        results = [check(packer, rest, Path(folder)) for rest in REST_COUNTS]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
