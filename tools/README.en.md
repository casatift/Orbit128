# Build and Verify Firmware

[简体中文](README.md) · **English** · [Project overview](../README.en.md)

Start with the [USB installer](https://casatift.github.io/Orbit128/) on a factory CyberBrick RC board. If the board already runs a public Orbit Lite release, you can upload a firmware package on the **Device** tab.

## Local build

Run these commands from the repository root. The version comes from `firmware/build.txt`. For example, `020142` means 2.1.42.

```sh
node build.mjs
python tests/test_ota.py
```

The first command generates the offline installer at `docs/index.html` and its matching `.dealer` file. The second compares the output of both packaging methods and simulates upgrades, reinstalls, downgrades and damaged files. These tests run without a board.

To build only the application update, run `python firmware/pack_update.py ../custom.dealer`. Use a trusted package, lock the idle device, and keep power connected throughout the update. Check the version on the **Device** tab after restart.
