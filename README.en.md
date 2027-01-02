# Orbit Lite Automatic Card Dealer

[简体中文](README.md) · **English**

**3D models and print profiles** · [MakerWorld Global](https://makerworld.com/zh/models/3970541-orbit-lite-card-dealer#profileId-4631248) · [MakerWorld China](https://makerworld.com.cn/zh/models/3599546-orbit-litefa-pai-ji#profileId-4306774)

**[USB installer](https://casatift.github.io/Orbit128/)** · [Download 2.1.80 OTA](docs/OrbitLite-v2.1.80.dealer) · [Controls and tuning](firmware/README.en.md)

Orbit Lite uses a CyberBrick RC board and the HS3 single-outlet mechanism to deal cards to 1–6 seats. Use a phone browser to choose Sequential, Zigzag, Spread or By seat. The software is available under the [MIT license](LICENSE) without registration. Print files are distributed separately through MakerWorld.

**Preview** · USB installation has been simulated. Validation on a factory board is still pending. The installer targets CyberBrick RC **01.00.00.13** on ESP32-C3 and depends on the existing factory MicroPython runtime and motor drivers. This repository does not include the factory runtime or a flash image for blank chips.

## H42 build

Read the [print and assembly guide](H42.en.md) before choosing a drive and wall pair. The current build uses a one-piece triple roller, an open deck, a revised arched gate and an upright PC003 battery. The **OD 24 × 2.5 mm** silicone O-rings are available in the Bambu Lab Maker’s Beginner Kit **B-ZC002**. Fit two rings per wheel. If you have five, fit one on the center wheel and two on each outer wheel. The STEP files, illustrated assembly guide and BOM are in the model package.

## Version 2.1.80

Shuffle alternates between **0° and 60°** relative to park. The web control and S3 double-click use the same angles. Regular seat positions, feed lead and saved presets stay unchanged.

## Version 2.1.79

**By seat** · On the Deal tab, select **By seat** and save. With four players and 27 cards each, seat 1 receives all 27 cards before the machine turns to seat 2. It finishes seats 3 and 4 in order, then returns to park. The upgrade keeps your current mode and presets.

Feed segments follow the card count for the whole deal. If **Round-end reverse +50%** is enabled, each hand ends with the longer reverse. The final stroke of the deal has no reverse. **Deal batch** in the single-seat test still deals only to the selected seat.

## Version 2.1.78

**Mesh Wi-Fi** · The board now tries the strongest eligible access point at startup and keeps up to two alternatives on the same network. If the link stalls, it can retry beyond the first minute. The Device tab shows the channel, candidate count and gateway check status.

**Known limitation** · Wi-Fi can still drop during a deal or while idle. Reconnection can take several attempts. A counted deal continues offline, so keep the power switch within reach. If the hotspot login window does not appear on iPhone, open [192.168.4.1](http://192.168.4.1/) in Safari while connected to Orbit Lite.

## Controls and tuning

**Phone and hotspot controls** · Unlock, lock, Wi-Fi, power, servo selection, OTA and preset changes now use on-page confirmation. This also works in the simulated hotspot window with system dialogs blocked. Clear the turntable before choosing **Unlock and park**.

**Up to eight presets** · Save a different combination of player count, cards, seat angles, deal mode and tuning for each game or card type. Open **Tuning → Save preset** and switch on **Deal**. The board stores the presets. Saving the current settings leaves named presets intact.

**Voltage compensation** · Start at 0% with a fully charged battery. If feeding slows, raise compensation in 1% steps up to 30%. Both feed and reverse times increase without changing the base curve. Check this setting after switching presets and reset it to 0% after charging.

Upgrading from 2.1.64 or earlier? Check your [feed segments](firmware/README.en.md) before dealing. The old opening and closing percentage boosts no longer apply. Your saved segment times are unchanged.

**Before the first deal** · Power-up stays locked. Verify the S1 drive before unlocking.

<details>
<summary>Previous releases and migration notes</summary>

## Version 2.1.77 (archive)

Reduced polling during deals, moved memory cleanup into gaps between cards and added automatic Wi-Fi reconnection.

## Version 2.1.76 (archive)

Added on-page confirmation for actions in mobile browsers and hotspot windows.

## Version 2.1.75 (archive)

Added eight named presets on the board and compressed the control page for faster transfers.

## Version 2.1.74 (archive)

Added manual voltage compensation for feed and reverse times.

## Version 2.1.73 (archive)

Seat 1 return offset now accepts −10° to +10°. First card boost replaces the initial reverse. Enabled by default, it feeds for 150 ms, reverses for 100 ms and pauses for 100 ms before card 1. Disable it to start directly.

## Version 2.1.72 (archive)

Add a feed segment anywhere by entering an unused start card. Rows sort automatically, even if the final card already has a segment.

## Version 2.1.71 (archive)

Drag a handle in the feed time table to reorder times. Start cards, full reverse and ramp settings stay in their original rows. Select Save to apply.

## Version 2.1.70 (archive)

The installer and control page now use the four-point star from the Orbit logo. Motor control, saved settings and dealing timing are unchanged.

## Version 2.1.69 (archive)

- The initial reverse now lasts 200 ms, followed by a 50 ms pause. Other reverses keep their existing durations. Setting reverse time to zero also disables initial reverse.

## Version 2.1.68 (archive)

- Before the first card, reverse once and wait 50 ms. The final forward stroke skips reverse. With Final card boost enabled, the two intermediate reverses are retained.

## Version 2.1.67 (archive)

- Manage Wi-Fi while idle without locking first. Joining the device hotspot can open the controls automatically. Tap the network sign-in prompt or visit [192.168.4.1](http://192.168.4.1/) if needed.

## Version 2.1.66 (archive)

- Use feed segments in place of the four opening and closing boosts. Enable **Final card boost** for three double-duration feeds with two reverses on the last card. Load exactly the requested number of cards.

## Version 2.1.65 (archive)

- The optional **Round-end reverse +50%** switch extends reverse after each complete round, including the final round. The longest applicable reverse time wins.

## Version 2.1.64 (archive)

- Feed and reverse boosts now increase gradually over the final eight cards, starting at zero and reaching the selected percentages on the last card. The delay before reverse stays fixed.

## Version 2.1.63 (archive)

- Set feed and reverse boosts separately for the first and last cards under **Tuning → M2 roller**. Both pairs inherit the previous settings. The opening boost fades to zero by card 8.

## Version 2.1.62 (archive)

- With five or six players, sequential returns between rounds use 90% of the saved return speed. A setting of 150°/s gives 135°/s. Select one to four players to edit the base speed. Final parking and shuffle use the normal turn speed.

## Version 2.1.61 (archive)

- Choose up to six players. Upgrading from seven or more switches to the six-player preset when available. Check the counts and extras before starting.
- With 5 or 6 players, S1 uses 80% of the base maximum speed and 1.25 times each ramp duration. The default 90°/s and 300 ms ramps become 72°/s and 375 ms. Sequential return speed and roller settings stay unchanged. Tuning displays the effective values. Select 1–4 players to edit the base values.

## Version 2.1.60 (archive)

- New installations deal 27 cards each to four seats in Sequential mode. One segment feeds for 255 ms with 100% lead, then brakes for 100 ms and reverses for 100 ms. The hold before return is 250 ms. Upgrades keep saved settings and presets.
- Device starts with the S3 button, S1 drive and power settings. S3 defaults to on and respects saved choices. With no button connected, use the browser for normal controls and power cycle to wake from offline sleep. Both timers default to off.

## Version 2.1.59 (archive)

- Both drives use Orbit Lite. Under **Device**, the default is 180° with 40/20 gears. Select 270° only with 36/24 gears and a compatible positional servo. The 270° option awaits hardware testing. Remove the drive gear for the first travel check. Older firmware supports 180° only.
- **Tuning → S1 → Hold before return** adds a 0–1000 ms dwell, initially 150 ms. Sequential rounds and final parking use it. M2 can reverse during the hold.
- Power-up stays locked. Unlock to park. S3 uses analog thresholds. Feed curves replace percentage reduction. The initial segment keeps the saved feed time. Drag a node or double-tap to add one.

## Version 2.1.54 (archive)

**Dealing, shuffling and fixed-count batch tests continue if the browser disconnects.** Keep the power switch within reach. Moving the table by hand while unpowered can cause a sudden turn on startup or unlock. Keep the area clear.

- New installations park at 15°. Upgrades keep saved layouts for 1–8 players. A 9- or 10-player layout switches to the saved 8-player preset or eight evenly spaced seats starting at 15°. Check the player count and total before dealing.
- With fast sequential returns, extras and the first round open at half the seat 1 offset. Later rounds use the full offset and start slowing down earlier.
- The product and default hotspot are now called Orbit Lite. Upgrading keeps saved networks and deal settings.
- Set the percentage dealt and minimum feed time. The preview shows the first shorter feed. The preceding card gets double reverse time once. A maximum reduction of zero disables this feature.
- The first card receives the full configured boost. It tapers to zero by card 8, and the last card receives the full boost.
- Device diagnostics track Wi-Fi losses and browser polling failures separately. The page polls less often while idle and retries after a missed poll.

## Version 2.1.42

Changes since 2.1.36 apply to both the USB installer and OTA package.

- **Power settings** appear above OTA on the Device tab. Enter 1 to 1440 minutes or use the − and + buttons. Zero disables a timer. Both timers start when the machine becomes idle. Standby keeps Wi-Fi available.
- **S3** is optional. With S3 enabled, hold for 2 seconds and release to unlock. During offline sleep, hold for about 2.5 seconds and release to wake and unlock. Without S3, deep sleep requires a power cycle. Both timers default to off.
- **Tuning** adds separate feed and reverse boosts shared by the first and last cards, plus a delay before reverse. Fast sequential returns to seat 1 have their own angle offset and feed delay.

## Languages in 2.1.36

The installer and the controller use the first Chinese or English entry in your browser preferences. Chinese variants display Simplified Chinese. Other languages fall back to English if neither is listed. Choose **Auto**, **中文** or **English** in the header. Each browser remembers the selection separately for each site. The controls also work on the device hotspot without internet access. Choose the installer language before connecting USB. Earlier device firmware needs an update to display bilingual controls.

</details>

## First installation over USB

1. Disconnect the battery, motor and servo. Use only a USB data cable. Close other serial tools. Detection pauses the program on the board.
2. Open the [installer](https://casatift.github.io/Orbit128/) in desktop Chrome or Edge. Leave **v2.1.80** selected. Click **Connect** and select the board in the serial port prompt. To work offline, extract the repository and open `docs/index.html`.
3. After detection, click **Install** and confirm. Wait for **Safe to unplug**, then unplug and reconnect USB. Reconnect even if you only ran detection.
4. Join **Orbit Lite** on your phone with password `88888888` and open [192.168.4.1](http://192.168.4.1/) to check the version. On **Device**, tap **Network name** to scan for a 2.4 GHz Wi-Fi network.
5. Disconnect power before reconnecting S1 and M2. Clear the turntable before powering up. Power-up stays locked. Check the drive type first. S1 parks on unlock. Check the direction before loading cards.

If detection fails, open **Installation log**. The installer checks USB ID `303A:1001`, the chip and SHA-256 hashes of three factory files. It writes and verifies temporary files before changing the boot target. Reconnecting a board installed from this page lets you restore factory startup while keeping dealer settings and Wi-Fi data.

## Wireless updates

Public releases from 2.1.30 onward accept standard `.dealer` packages. Lock the idle board, open **Device**, select a trusted file and choose **Upload & update**. You can reinstall the same version or downgrade to a compatible build. The updater writes the inactive slot and commits the switch after the new application reports ready. If the trial boot hangs, power-cycle the board to return to the previous slot. Check configuration compatibility before downgrading.

**Network safety** · The checksum verifies file integrity only. The controller has no login. Anyone who can reach it may control the motors or upload a program. Use an isolated, trusted network and keep it off the public internet. The hotspot password is public, so connect to a controlled network after setup.

## Earlier releases

- **2.1.35** moved extra cards to seat 1. Check the saved count after upgrading from 2.1.32. All three modes deal 0–54 extras first. With extras enabled, there is a 3-second pause after the last reverse cycle. **Shuffle** alternates between two piles at 0° and 60° and includes the extras in the total. Four players with 13 cards each plus 3 extras produce piles of 28 and 27. Combine the piles by hand. See the [operating guide](firmware/README.en.md) for button controls and limits.
- **2.1.32** added a tapered return to seat 1 between sequential rounds. That version gave the last seat its extras after the regular rounds. For example, three players with 17 cards each plus 3 extras for seat 3 used 54 cards.

## Build and test

- `firmware/` contains the MicroPython application, web controls and packager. `src/` contains the browser installer. GitHub Pages serves the static files in `docs/`.
- Run `node build.mjs` without npm dependencies. Version `020180` in `firmware/build.txt` means 2.1.80. The installer also offers archived packages 2.1.79, 2.1.78, 2.1.77, 2.1.76, 2.1.75, 2.1.74, 2.1.73, 2.1.72, 2.1.71, 2.1.70, 2.1.69, 2.1.68, 2.1.67, 2.1.66, 2.1.65, 2.1.64, 2.1.63, 2.1.62, 2.1.61, 2.1.60, 2.1.59, 2.1.54, 2.1.50, 2.1.42, 2.1.36, 2.1.35, 2.1.32, 2.1.31 and 2.1.30.
- Run `python firmware/pack_update.py custom.dealer` to package only the application. OTA preserves `boot.py`, `loader.py`, `settings.py` and saved Wi-Fi networks.
- Run `python tests/test_network.py` and `python tests/test_portal.py` to simulate Wi-Fi recovery and test hotspot redirects.
- Run `python tests/test_ota.py` to test updates, reinstalls, downgrades and corrupt files. The optional browser tests `python tests/test_language.py` and `python tests/test_mobile.py` require Python Playwright and Chrome. See [Build and verify firmware](tools/README.en.md).
