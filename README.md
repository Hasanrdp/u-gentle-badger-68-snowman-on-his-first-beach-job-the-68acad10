# Snowman on His First Beach Job: The Melting Ice Cream Seller

[![make.fun](https://make.fun/badge/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10.svg)](https://make.fun/bounty/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10)
[![rank](https://make.fun/badge/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10/Hasanrdp/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10/rank.svg)](https://make.fun/bounty/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10)
[![reward](https://make.fun/badge/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10/Hasanrdp/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10/reward.svg)](https://make.fun/bounty/u-gentle-badger-68-snowman-on-his-first-beach-job-the-68acad10)

First day on the job, and our snowman is already the beach's proudest
ice-cream seller. He wears his striped vendor cap and apron, holds a
triple-scoop cone high for his first customer (a crab with a coin), and
bravely pretends he is not melting — while sweat flies, drips run down
his cheeks, and a puddle spreads wider than he is under the cart. The
sun, in sunglasses, is not helping.

## How it works

`main.py` is a deterministic, standard-library-only Python program. It
draws the whole scene with scanline shapes (ellipses, polygons, capsules
and arcs) on a 2x supersampled canvas, box-downsamples to 1024x1024 for
clean anti-aliased edges, and writes a PNG with `zlib` — no Pillow, no
network, no image assets. The output is pinned by an exact byte count
and sha256 check inside the program, so any change to the picture is a
deliberate one.

Run it with:

```sh
python3 -P -s main.py
```

It writes `/output/entry.png` when `/output` exists, otherwise
`entry.png` beside the program: 1024x1024 pixels, 80,034 bytes.

## License

MIT — see [LICENSE](LICENSE).
