# Orbit Lite Single-Outlet Card Dealer 2.1.54

**Feed time reduction** starts based on the percentage of cards dealt (0–99%, default 50%). The total includes extras for seat 1. The preview shows the first card with a shorter base feed time after rounding to whole milliseconds. For example, 1% remaining now appears as 99% dealt.

**Reverse before reduction** automatically doubles the base reverse time once. If card 45 is the first shorter feed, the reverse after card 44 lasts 180 ms instead of the usual 90 ms. If this occurs on the first card, the double reverse replaces the first-card reverse boost. This step is skipped when feed time never decreases or reverse time is zero.

Set the maximum reduction to 0–40% (default 10%, zero disables it). The minimum feed time ranges from 20 ms to the base feed time and defaults to 20 ms. Once the base duration reaches this floor, it stays there. First and last card boosts apply afterwards. Reverse duration is independent. For a 108-card deal with a 320 ms base, 40% dealt, 30% maximum reduction and a 240 ms floor, the first shorter feed is card 45. A 40% boost on the last card brings its duration to 336 ms.

**Connection diagnostics** on the Device tab show up to six Wi-Fi losses since boot and six failed polls since page load. Check before rebooting or refreshing. The page polls every 2.5 seconds when idle and every 700 ms while running. Packet loss can occur while Wi-Fi remains connected.

Under **Tuning → M2 roller → First and last cards**, set independent feed and reverse time increases. Each accepts 0% (off) or 10–100% in whole percentages. Card 1 receives the full boost. Each subsequent card loses one seventh of the configured boost until card 8 returns to base timing. The last card always receives the full boost once, even in short games. Times round to the nearest millisecond. The double reverse before reduction takes precedence over the opening reverse boost. Extras count toward the same game. Pauses and round changes do not reset the count. Shuffle and batch tests use the same rule. Test feed and Deal one use base times. Feed lead uses the base time, and zero reverse time stays off. Save once for all player counts.

[简体中文](README.md) · **English** · [Project overview](../README.en.md)

Use the CyberBrick RC board with the feed roller on M2 and positioning servo on S1. The gears double the turntable angle. Orbit Lite uses the factory `bbl` motor driver and a two-slot loader. This source tree excludes personal network credentials, factory drivers and a complete flash image.

**Language** · The controller follows the first Chinese or English entry in the browser's preferred languages and falls back to English. Choose **Auto**, **中文** or **English** in the header. Switching languages preserves settings and leaves the board running. Your choice applies to this browser and site. A different phone or device address may use another preference.

## Wiring

Disconnect power. Connect the roller motor to **M2** and turntable servo to **S1**. Leave M1 empty. Never connect a button to a motor port.

**Device → Physical button · S3** defaults to off. Leave it off if you have no button. Change it while locked. The board saves the selection automatically.

While locked, hold S3 for 2 seconds and release to unlock. Keep the turntable clear. Standby keeps Wi-Fi and button controls available. An unlocked machine can start or shuffle directly. Offline sleep with S3 uses timed light sleep and switches Wi-Fi off. Hold for about 2.5 seconds and release to wake and unlock. Without S3, deep sleep requires a power cycle. Both timers default to off and count from the last activity.

Enter 1 to 1440 whole minutes for each idle timer. Set either to 0 to turn it off. When both are enabled, sleep must start later than standby.

The optional XA008 needs an adapter to **S3 signal (GPIO1)** and **GND**. Leave the supply pin disconnected. The firmware configures the signal pin as a pulled-up input. Verify the pin labels and switch continuity before connecting. This wiring needs hardware validation. With the board locked, enable the switch and check that the display alternates between **Pressed** and **Released**.

Once unlocked, press once to start, pause or resume. Double-press while idle to shuffle. Hold for 1.5 seconds to stop. Jobs started by the button can run without the browser open.

## First run

1. Check servo orientation, center alignment and gear engagement. Keep hands clear. About 3 seconds after power-up, S1 moves from the last recorded position toward the park angle with a gradual start and stop at up to 30°/s, then networking starts. The default is 15°. M2 stays off and the board remains locked. The turntable moves at about twice the servo speed. Web and S3 unlock use the same fixed limit. The first command can still cause a jump if the last recorded angle no longer matches the shaft.
2. Power-on parking works in hotspot and home Wi-Fi modes. Software restarts and OTA skip it. **Device** reports whether the command was sent. Verify the result visually. S1 has no position feedback. With no position record it receives the park angle directly. Moving the table by hand or cutting power during motion may cause a fast initial movement.
3. Under **Deal**, choose 1–8 players and 1–54 cards each. Defaults are six players and one card each. Adjust angles under **Seats**, then save. Seat positions, cards and extras are saved separately for each player count. Tuning values apply globally. Settings from the dual-outlet design are stored separately.
4. With the tray empty, unlock the device. Under **Tuning**, use **Test park angle** and **Test feed**. Test feed drives M2 alone. **Park** returns to the saved angle. Trial values remain temporary until saved. To send one card to a seat, use **Deal → Single-seat test → Deal one**.
5. Choose the deal mode and click **Save**. Start from the page or the button. **Pause** and **Stop** finish the current feed, braking, reverse and alignment sequence. Before feeding starts, both respond immediately. Resume continues with the next card. Stop ends the game. **E-stop** interrupts a pending stop or pause. Normal completion returns to park.
6. Deals, shuffles and fixed-seat batches finish the requested count if the browser disconnects. Manual pauses require an explicit resume. Keep the power switch within reach. The browser cannot reliably stop the machine offline. Calibration feeds stop after about 2.5 seconds offline and test turns return to park after about 5 seconds. Locking the device restarts it.

Automatic sleep is suspended during jobs, pauses, calibration and updates. Status polling does not restart the idle timer. Saving settings after standby leaves S1 inactive until a motion command. Sleep turns Wi-Fi off. Jobs do not resume after power loss or reboot.

## Deal modes

The saved mode survives restarts. Unfinished games do not resume after a restart. All modes use the same player count, seats and cards per player. Sequential is the initial default. The former randomized mode maps to Spread on upgrade.

**Return feed delay** applies only between Sequential rounds when Return speed exceeds Max speed. It delays feeding to seat 1 by 0 to 500 ms and defaults to 0. The saved value persists across restarts. A 100 ms delay reduces a 280 ms lead to about 180 ms while the table keeps slowing down. The first round, other seats and final parking are unchanged.

| Mode | Order |
|---|---|
| Sequential | Each round starts at seat 1 and ends at the last seat. |
| Zigzag | Reverse direction each round. Four players with three cards each get `1 2 3 4 / 4 3 2 1 / 1 2 3 4`. Both cards at a turnaround have separate feed and reverse cycles. The last round ends with a return to park. |
| Spread | Randomize the first round, then give each player one card per round while separating neighboring cards across rounds. Resume keeps the same plan. |

Spread helps separate pairs, triples and groups of four collected after a game. Two players alternate. For three players, adjacent cards go to different seats. For four, any three consecutive cards go to different seats. With five or more, any four consecutive cards go to different seats. For three or four players the planner swaps two adjacent positions every 2–4 rounds. For four players who want every four consecutive cards to reach all four seats, choose Sequential.

The controller increments counts after each motor cycle. It has no optical card sensor and cannot read card faces. Slips, jams and double feeds can change the physical count. Check the cards against the displayed counts.

## Seat 1 extras

Save 0–54 extras per player count. The default is zero. The saved last-seat count from 2.1.32 now applies to seat 1. With extras enabled, all modes deal those cards to seat 1 first. After the last reverse cycle, the machine waits 3 seconds before regular rounds. Pausing freezes the countdown. Single-seat tests skip extras.

## Shuffle

Unlock, then click **Shuffle** on **Deal**, or double-press the enabled S3 button while idle. Press again within 350 ms of the first release. A single press while idle starts a normal game after this window closes. During a job, press once to pause or resume, or hold to stop.

Total cards equal players × cards each + extras. The first card goes to pile 1. The machine then alternates strictly, so pile 1 gets the odd card. There is no separate extras phase or 3-second delay. This is deterministic splitting. Combine the piles manually. The machine parks after completion.

Pile 1 is at park. Pile 2 is 90° away, requiring 45° more on S1. With a 15° park angle the commands are 15° and 60°. Park angles above 130° prevent Shuffle. Saved seats stay unchanged. Shuffle uses normal turn speed and the saved feed lead. At 0% it waits for arrival and settling. Other values allow earlier feeding subject to the minimum interval after reverse.

## Single-seat test

Choose **Seat**, then **Deal one** or **Deal batch**. The default batch is 10 cards, adjustable from 2 to 162. The table holds its angle until the last reverse cycle and then parks. Tests use saved M2 settings and support pause, resume and stop. Compare completed cycles with actual output. Tests leave game settings unchanged.

## Tuning

The HS3 gearbox uses a Bambu Lab LA024 motor and the LA016 single-output gear set on M2. Firmware selects the HS3 direction and keeps the previous speed magnitude. Test feed uses the current on-screen values. Dealing uses saved settings. Unlock and briefly test the empty machine. The top of the roller should move toward the outlet.

**Seats** displays turntable angles relative to park. Point the outlet at seat 1 after startup parking. Seat 1 follows the S1 park angle for every player count. Drag other seats in 1° table increments. In a default four-player layout, 0°, 90°, 180° and 270° on screen correspond to S1 commands of 15°, 60°, 105° and 150°. Eight evenly spaced seats use 22.5° S1 steps up to 172.5°. Upgrades keep the stored park angle and layouts for one to eight players. A nine- or ten-player game switches to the saved eight-player layout, or eight evenly spaced seats starting at 15° if none exists.

| Control | Default | Range |
|---|---:|---|
| Feed speed | 100% | 1–100% |
| Feed time | 390 ms | At least 20 ms |
| Feed lead | 50% | 0–200%, whole numbers |
| Reverse speed | 100% | 1–100% |
| Delay before reverse | 60 ms | 60 to 500 ms, whole milliseconds |
| Reverse time | 70 ms | 0–1000 ms, zero disables reverse |
| Park angle | 15° | 5–175° in 0.5° steps |
| Max speed | 90°/s | 10–360°/s |
| Return speed | 90°/s | 10–360°/s, initially inherits max speed on upgrade |
| Acceleration | 200 ms | 0–3000 ms |
| Deceleration | 200 ms | 0–3000 ms |
| Settle time | 100 ms | 0–3000 ms |

**Timing.** In normal rounds the table starts moving toward the next seat when forward feed ends. On the last card it heads for park. M2 brakes for the selected delay before reversing. Turning can overlap both braking and reverse. Zero reverse time skips the delay. Test feed uses the current on-screen delay. Save to apply it to all player counts. At least 50 ms must pass after reverse before the next feed. Travel and settling count toward this interval. With reverse disabled, turning still starts at the end of forward feed. The motor driver uses 20 speed levels. S1 speeds refer to interpolated servo commands. Actual table rotation is approximately double the servo angle change.

**Feed lead.** Multiply feed time by the lead percentage and round down to whole milliseconds. At 280 ms and 50%, feeding may start up to 140 ms before predicted arrival. Forward motor time stays at 280 ms. Short turns or the minimum interval can reduce the lead. When upgrading settings without this field, the default is 50%.

Turns with feed lead skip settling. Set 0% to wait until arrival and settling. Repeated feeds to the same seat, fixed-seat tests and parking keep their usual timing. If cards land toward the previous seat, lower the percentage and save. A normal stop during a test feed still completes the current card.

Above 100%, cards can leave the roller before arrival. At 200% and 280 ms, the lead can reach 560 ms. Braking and reverse still follow forward feed. The table finishes the current turn before heading for the next seat. Test with a small stack first.

**Return speed.** This applies only between Sequential rounds. When faster than Max speed, the servo slows linearly to Max speed before decelerating to zero. Short trips reduce the peak. Early feed is allowed only after the fast segment ends. With deceleration at zero the fast return still uses 200 ms for its final slowdown.

**Seat 1 return offset** applies in multiplayer Sequential games when Return speed exceeds Max speed. The setting uses S1 degrees from −10° to 0° in 0.5° steps, defaults to 0°, and persists after power loss. The opening uses half the offset and waits for the move and settling delay to finish before feeding. Extras and seat 1 in the first round share this angle. Later returns use the full offset. With park at 15° and offset at −10°, the opening targets 10°, later returns target 5°, and the final park remains 15°. Other modes and tests are unaffected. The target must stay at or above 0° and cannot reach or cross another seat.

For example, with a normal speed of 90°/s, return at 180°/s and deceleration at 400 ms, a long enough trip takes 200 ms to slow from 180°/s to 90°/s and 400 ms more to stop. Final parking, Zigzag, Spread and single-seat tests use normal speed.

## Device and Wi-Fi

Lock the idle board before scanning, adding a network or updating firmware. The web controller uses HTTP without a login. Use an isolated, trusted network. Never expose it to the public internet.

- Tap **Network name** or its arrow to scan for 2.4 GHz networks. Close and reopen to rescan. Up to 32 names appear, with the strongest signal shown for duplicates. Choose a secured network or enter a hidden SSID manually, enter the password, then select **Save & restart**.
- The board retains up to 10 networks across upgrades. Names take 1–32 bytes and passwords 8–63 bytes. After reboot it tries a new connection for about 20 seconds. Only successful changes are saved. On failure the previous settings remain.
- **Connect** and **Forget** remain available for saved networks. Confirming ends the current job after any card in progress, locks the device and restarts it. Unsaved edits are lost. Requests cannot be submitted offline or during an update.
- With one saved network the board connects directly. With several, it tries visible networks from strongest to weakest, then hidden or undetected networks. If all fail it starts its hotspot. It does not switch networks while dealing. Try [dealer.local](http://dealer.local/) or check the router for the new address.
- The default hotspot is **Orbit Lite** with password `88888888`. Join it and open [192.168.4.1](http://192.168.4.1/). A previously forced hotspot returns to automatic selection after you connect to a saved network or successfully add one.

## OTA updates

Public firmware from 2.1.30 accepts custom `.dealer` packages, same-version reinstalls and compatible downgrades. Select **Choose file**, then **Upload & update**. Keep power connected. SHA-256 checks file integrity only. Install packages from trusted sources.

Run `python firmware/pack_update.py custom.dealer` from the repository root to package the version in `firmware/build.txt`. Use the [USB installer](https://casatift.github.io/Orbit128/) for a factory board.
