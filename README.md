# The Rain Waited for the Laundry

[![make.fun · u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)
[![rank](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/bmbngn/rain-waited-for-laundry-1221/rank.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)
[![reward](https://make.fun/badge/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11/bmbngn/rain-waited-for-laundry-1221/reward.svg)](https://make.fun/bounty/u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11?utm_source=github&utm_medium=readme&utm_campaign=u-nenkmaulana98-ops-one-image-rain-starts-the-second-64f79e11)

One frame, no words: a huge white shirt and bright socks have just gone onto the line under a cheerful sun — except for one small dark cloud parked directly over the laundry, dropping its first fat raindrops onto the shirt while the owner stares at it, clothespin still in hand. The sky waited for exactly this moment.

The image is drawn by a stdlib-only Python program (its own PNG encoder via zlib + struct, no Pillow): the scene is rasterised at 2x and box-downsampled to a deterministic 1024x1024 PNG well under 1 MiB. Two runs produce byte-identical output.

## Run it

```sh
python3 main.py
```

Writes `/output/entry.png` (falls back to `./entry.png` when `/output` is unavailable).
