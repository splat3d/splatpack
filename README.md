# splatpack

Packs a trained 3D Gaussian splat, a `.ply` file, into the much smaller
[SOG](https://developer.playcanvas.com/user-manual/gaussian-splatting/formats/sog/) format that web viewers
load. It runs on the CPU, with no GPU, and is written in [Blood](https://blood-lang.org).

```
$ ./splatpack scene.ply scene.sog
514 ms  check
100 ms  read and sort
195 ms  positions, rotations, scales, colours
2237 ms  spherical-harmonic clustering
1418 ms  webp and zip
2000000 splats, 29659364 bytes
```

We wrote it for [Splat3D](https://splat-3d.com), where packing a scene had needed a GPU.

## Numbers

A scene of 2.0 million splats with 3 bands of view-dependent colour, 496 MB as a PLY:

| | |
|---|---|
| SOG size | 29.7 MB, 16.7 times smaller |
| Time on 8 cloud cores (16 threads) | 4.5 s |
| Time on 8 threads of a busy Ryzen 9 9955HX | about 8 s |
| Peak memory | 1.0 GB |

How close it stays to the original: on another scene, of 3.5 million splats, we rendered the PLY and the SOG
from the same 24 cameras. The median view matches at 37.0 dB PSNR, the worst at 34.5 dB.

## Build

You need Clang 16 or newer, libwebp and [Blood](https://github.com/anomalyco/blood#get-started). Blood
changes with every release, so `package.blood` names the version to use, and Blood downloads it if yours
is different.

```bash
sudo apt install clang libwebp-dev        # Ubuntu 24.04

git clone https://github.com/splat3d/splatpack && cd splatpack
blood pkg fetch && blood check
blood build splatpack.main -o splatpack
```

On an Apple Silicon Mac (macOS 15 or newer), run `xcode-select --install` and `brew install webp` instead of the first line.

[CI](.github/workflows/test.yml) builds and tests it on Linux x86-64, Linux arm64 and macOS arm64.

## Use

```bash
./splatpack scene.ply scene.sog
BLOOD_THREADS=4 ./splatpack scene.ply scene.sog    # use fewer threads
```

To look at the result, drop the `.sog` file on [SuperSplat](https://superspl.at/editor).

It exits with 1 and says why when the PLY

- is not binary little-endian, or has a vertex column that is not a 32-bit float
- is cut short, or has another element before `vertex`
- has a number of `f_rest` columns other than 0, 9, 24 or 45 (0 to 3 bands of view-dependent colour)
- has NaN or infinity in a column it packs: one would spoil the table of values all splats share

## How it works

```
 PLY ──> Morton order ──┬──> positions, rotations, scales, colours, opacity ──> 5 images ──┐
                        │                                                                  ├──> zip
                        └──> 64 chunks ──> k-means in each ──> palette + labels ──> 2 images ┘
```

| File | What it does |
|---|---|
| `ply.blood` | reads the PLY header and columns, and refuses bad ones |
| `morton.blood` | sorts splats so neighbours in the file are neighbours in space |
| `cluster.blood` | k-means for the view-dependent colour, eight values at a time |
| `codebook.blood` | the 256 shared values for scales and colours |
| `sog.blood` | the images, `meta.json` and the zip |
| `webp.c` | calls libwebp |

Most of the time goes to k-means. Two things make it fast enough for a CPU:

- **Chunks.** In Morton order, each chunk is one neighbourhood, so it only needs its own 1,024 colours,
  and the chunks run side by side.
- **No distances.** The nearest centre `c` to a row `x` is the one with the largest `x·c - |c|²/2`. That
  is one multiply-add per number, on 64 centres at once.

The same PLY gives the same SOG on every run, with any number of threads.

## Test

```bash
blood test                             # the parts
python3 test/roundtrip.py ./splatpack  # pack, read back with splat-transform, compare every value
```

The second needs Python 3.10 and Node. It reads the files back with PlayCanvas's own
[splat-transform](https://github.com/playcanvas/splat-transform), not with code from here.

## Limits

- Blood is pre-alpha. A new release may not compile this code, so the version is pinned.
- It writes one SOG file. It does no level of detail, cropping or filtering, and reads no other format.

## Thanks

To PlayCanvas for the [SOG format](https://developer.playcanvas.com/user-manual/gaussian-splatting/formats/sog-v2/),
and to [3dgsconverter](https://github.com/francescofugazzi/3dgsconverter), whose method (Morton order, then
k-means in each chunk) this follows.

MIT license.
