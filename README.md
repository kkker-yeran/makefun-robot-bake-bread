# First Loaf, Nailed It
[![make.fun · u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/kkker-yeran/makefun-robot-bake-bread/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/kkker-yeran/makefun-robot-bake-bread/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

A friendly little kitchen robot, dusted head-to-toe in flour — splat across
one cheek, handprint on the apron, footprints across the rug — proudly
hoisting a tray with its first sourdough: gloriously lopsided, scored with
optimism, still steaming. One fist pumps; the belly dial reads maximum pride.

The image is drawn entirely by code: a tiny software rasterizer (scanline
ellipses, polygons, thick strokes, cubic beziers, alpha blending) paints a
1024×1024 RGB buffer, written out as a PNG with only `zlib` + `struct` from
the Python standard library. No third-party packages, no embedded images,
fully deterministic.

## Run

```sh
python3 main.py                      # writes /output/entry.png
python3 main.py --output entry.png   # writes somewhere else
```

## Licence

MIT — see `LICENSE`.
