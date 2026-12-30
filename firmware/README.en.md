# Orbit Lite Single-Outlet Card Dealer 2.1.80

**Web unlock**  Tap Unlock and check the park angle shown on the page. Keep hands and objects clear, then tap Unlock and park. If prompted, release S3 and check its wiring. Dismissing the prompt leaves the servo off. Locking also requires on-page confirmation before the board restarts.

**Hotspot setup**  Join the Orbit Lite hotspot. In the page that opens, go to Device and tap the network name to scan for 2.4 GHz Wi-Fi. Select a network, enter the password, save and check the network name before tapping Restart and connect. The board will disconnect and restart. If the page does not open, visit http://192.168.4.1/ in your phone browser. You can also connect to or forget saved networks while idle. Confirm each action on the page.

**Presets**  Tap the preset name on Deal or Save preset in Tuning. The board stores up to eight presets, each with player count, cards per player, seat 1 extras, deal mode, seat angles and all S1 and M2 settings, including feed segments and voltage compensation. Check compensation after charging. Device options stay separate.

Save changes the current settings. To replace a named preset, choose Update current preset and confirm. Switching while idle saves the full configuration without unlocking or moving the machine. Manage lets you copy, rename or delete presets. Deleting keeps the current settings. Preset files live outside the two firmware slots and survive OTA.

**S1 drive** · On Device, lock the idle machine and save any pending edits. Leave the switch off for a 180° positional servo with 40/20 gears (default). Turn it on only for a 270° positional servo with 36/24 gears. Confirming saves the choice, clears the last angle estimate and leaves S1 off. Changing hardware requires power off. Check the servo direction and travel with the drive gear removed before engaging the gears. Older builds support only the 180° drive.

The 270° option assumes 500–2500 µs at 50 Hz and the same direction. It is simulated and awaits hardware verification. Align both drives at their mechanical midpoint. Seat directions remain relative to park. S1 tuning values use the original 180° scale. A command x maps to 135° + (x − 90°) × 4/3 on the 270° servo. For four players the nominal shaft angles are 35°, 95°, 155° and 215°. Never use continuous rotation servos.

**Player count and S1 speed** · With 5 or 6 players, S1 uses 80% of the base maximum speed and 1.25 times each ramp duration. The default 90°/s and 300 ms ramps become 72°/s and 375 ms. Sequential returns between rounds use 90% of the saved return speed, so 150°/s becomes 135°/s. Roller settings stay unchanged. Tuning displays the effective values. Select 1–4 players to edit the base values. Saving or restarting never compounds the reduction. Shuffle, single-seat tests and test turns use the same scaling. Unlock parking is independent.

**Hold before return** · Under Tuning → S1, enter 0–1000 ms and save. The default is 250 ms. Zero restores immediate departure. In multiplayer Sequential mode, S1 waits at the last seat after both the feed and the final angle command have finished, including before parking after the final round. M2 can reverse during the hold. Return feed delay still affects the next card independently. This hold does not apply to other modes, tests or unlocking.

**Double-tap or double-click the chart** to insert a point. You can also focus the chart, choose a card with the arrow keys and press Enter. The new row keeps the current base time and ramp setting with full reverse off. Duplicate card numbers are ignored. Rounding each segment to whole milliseconds can shift some intermediate times by 1 ms.

**Reorder feed times** with two or more segments. Drag a six-dot handle up or down, or focus it and press an arrow key (up or down). The time moves into the target row and intervening times shift by one row. Start cards, full reverse and ramp settings stay put. Check the chart and select Save.

**Drag a point** horizontally to change its starting card or vertically to adjust its feed time. The table updates as you drag. The first point stays at card 1 and points cannot cross. Drag elsewhere on the chart to inspect times. Select Save to write changes to the board.

**Voltage compensation** · Under Tuning → M2 roller, set compensation to 0% and calibrate with a fully charged battery. If feeding slows or fails, raise the value in 1% steps up to 30%. Test feed uses the current input. Save after testing. The setting persists across restarts and player counts. After recharging, return to 0% and save.

This is a manual timing adjustment. Each M2 feed and reverse pulse is extended once and rounded to the nearest millisecond, including first and final boosts, round-end and full reverse, shuffle and tests. At 10%, 330 ms becomes 363 ms and 115 ms becomes 127 ms. The chart shows base times with an arrow to the adjusted time. Lead uses the adjusted feed time. The original curve, speeds, brake delays and pauses stay unchanged. Timing examples below assume 0% compensation.

**Feed time** starts with a single segment at card 1. Upgrading keeps your base feed time and removes the old percentage-based reduction and automatic reverse. Under Tuning → M2 roller, add up to 32 segments in any order. Enter an unused start card, such as 22 between 2 and 44. The row moves into place automatically. Press Enter or tap the time field to enter milliseconds. Check both options before saving. You can insert a segment even if the final card is already listed. Times are whole milliseconds starting at 20 ms. The chart shows base time before final card boost. Drag it to inspect individual cards.

**Ramp** interpolates linearly to the next row. Leave it unchecked to hold the current time until the next row starts. All player counts share the same card numbers. A shorter deal ends partway through the curve and retains later points.

**First card boost** is on by default under Tuning → M2. Once the table has aimed, M2 feeds for 150 ms, reverses for 100 ms and stops for 100 ms. Card 1 then uses its usual segment time. This runs once per regular deal before any extras, even when normal reverse time is zero. Pausing preserves the remaining step time. Turn it off and save to start directly. Shuffling and tests skip the sequence.

**Round-end reverse +50%** · In Tuning → M2 roller, enable the switch under Reverse time and save. Scheduled reverses at the end of each round use 1.5 times the base reverse duration, rounded to the nearest millisecond. For example, 95 ms becomes 143 ms. Full reverse takes priority if both apply. Zero reverse time stays off. Sequential, Zigzag and Spread count one card per player per round. By seat counts each complete hand as one round. Seat 1 extras, shuffle and tests are excluded. The switch defaults to off.

**Full reverse** doubles the reverse duration once on the preceding card. For example, selecting it at card 34 means the reverse after card 33 takes 180 ms when the base is 90 ms. With reverse time set to zero, no reverse occurs. Save your changes.

**Connection diagnostics** on the Device tab show up to six Wi-Fi losses since boot and six failed polls since page load. Check before rebooting or refreshing. The page waits 2.5 seconds between idle polls and 1.2 seconds after a reply during a deal, or 2 seconds after a slow reply. Background tabs suspend ordinary polls. Feed and servo tests keep the 700 ms heartbeat.

**Automatic reconnection**　At startup, the board keeps up to three strong, secured access points for each saved Wi-Fi name. It tries the strongest first, then falls back to connecting by network name if that fails. Device diagnostics show the channel, number of candidates and gateway check status.

The board attempts to reconnect after 10 seconds without Wi-Fi. While associated, it can also check the local router via DNS. Once the router has replied twice, three consecutive missed responses and at least 12 seconds without a status request trigger a reconnect attempt. Checks continue beyond 60 seconds. Routers that never reply use radio status alone. The board tries alternative access points on the same network, then the network name, spacing retries up to 60 seconds apart. It does not rescan during a deal. Switching access points does not reboot the board or repeat a card.

**Final card boost** · Enable it below the feed segments and save. Upgrading keeps the segments and removes the four opening and closing adjustments. This option defaults to off. For the last card of a regular deal the turntable completes its move before feeding. M2 runs forward, reverse, forward, reverse, forward. Each forward stroke lasts twice the final card’s segment time. The table then parks. The counter advances once. Shuffle and tests are unchanged.

With the boost off, the final card feeds once for its segment duration. There is no reverse after the last stroke in either mode. Both intermediate reverses in boosted mode use the usual brake delay and reverse duration, including round-end reverse if enabled. Zero reverse skips both reverses. A 50 ms gap precedes the second and third feeds. Pause and Stop let the current card finish. E-stop interrupts immediately. Load exactly the requested number of cards. Extra cards can be ejected by the repeated strokes.

[简体中文](README.md) · **English** · [Project overview](../README.en.md)

Use the CyberBrick RC board with the feed roller on M2 and positioning servo on S1. The gears double the turntable angle. Orbit Lite uses the factory `bbl` motor driver and a two-slot loader. This source tree excludes personal network credentials, factory drivers and a complete flash image.

**Language** · The controller follows the first Chinese or English entry in the browser's preferred languages and falls back to English. Choose **Auto**, **中文** or **English** in the header. Switching languages preserves settings and leaves the board running. Your choice applies to this browser and site. A different phone or device address may use another preference.

## Wiring

Disconnect power. Connect the roller motor to **M2** and turntable servo to **S1**. Leave M1 empty. Never connect a button to a motor port.

**Device** starts with the S3 button, S1 drive and power settings. S3 defaults to on. Change it while locked. The board saves the selection automatically. Upgrades keep explicit preferences and preserve legacy deep sleep when no S3 preference exists.

An empty S3 port should read **Released**. You can unlock and deal from the browser. If an empty port consistently reads **Pressed**, turn S3 off while locked. Without a button, power cycle to wake from offline sleep. Turning S3 off clears the offline sleep timer. Set the timer again to use deep sleep.

While locked, hold S3 for 2 seconds and release to unlock. Keep the turntable clear. Standby keeps Wi-Fi and button controls available. An unlocked machine can start or shuffle directly. Offline sleep with S3 uses timed light sleep and switches Wi-Fi off. Hold for about 2.5 seconds and release to wake and unlock. Without S3, deep sleep requires a power cycle. Both timers default to off and count from the last activity.

Enter 1 to 1440 whole minutes for each idle timer. Set either to 0 to turn it off. When both are enabled, sleep must start later than standby.

The optional XA008 needs an adapter to **S3 signal (GPIO1)** and **GND**. Leave the supply pin disconnected. The ADC reads the pulled-up S3 signal. Below 0.4 V means pressed, above 0.9 V means released, and readings in between retain the previous state. Verify the pin labels and switch continuity before connecting. With the board locked, enable the switch and check that the display alternates between **Pressed** and **Released**.

Once unlocked, press once to start, pause or resume. Double-press while idle to shuffle. Hold for 1.5 seconds to stop. Jobs started by the button can run without the browser open.

## First run

1. Power-up and ordinary restarts leave the board locked without sending a park command to S1. Check gear alignment and keep the turntable clear. Unlocking via the browser or S3 commands S1 to park from the recorded position at up to 30°/s. The default park angle is 15°. The 40/20 drive doubles the servo angle. The 36/24 drive multiplies it by 1.5. Without position feedback, the first command can still cause a jump if the recorded position is missing or inaccurate.
2. Check the S1 drive on the Device tab before unlocking. Keep the output gear off for the first test of a new servo.
3. Under **Deal**, choose 1–6 players and 1–54 cards each. The default is four players with 27 cards each. A six-player preset deals one card each. Adjust angles under **Seats**, then save. Seat positions, cards and extras are saved separately for each player count. Tuning values apply globally. Settings from the dual-outlet design are stored separately.
4. With the tray empty, unlock the device. Under **Tuning**, use **Test park angle** and **Test feed**. Test feed drives M2 alone. **Park** returns to the saved angle. Trial values remain temporary until saved. To send one card to a seat, use **Deal → Single-seat test → Deal one**.
5. Choose the deal mode and click **Save**. Start from the page or the button. **Pause** and **Stop** finish the current feed, braking, reverse and alignment sequence. Before feeding starts, both respond immediately. Resume continues with the next card. Stop ends the game. **E-stop** interrupts a pending stop or pause. Normal completion returns to park.
6. Deals, shuffles and fixed-seat batches finish the requested count if the browser disconnects. Manual pauses require an explicit resume. Keep the power switch within reach. The browser cannot reliably stop the machine offline. Calibration feeds stop after about 2.5 seconds offline and test turns return to park after about 5 seconds. Locking the device restarts it.

Automatic sleep is suspended during jobs, pauses, calibration and updates. Status polling does not restart the idle timer. Saving settings after standby leaves S1 inactive until a motion command. Sleep turns Wi-Fi off. Jobs do not resume after power loss or reboot.

## Deal modes

The saved mode survives restarts. Unfinished games do not resume after a restart. All modes use the same player count, seats and cards per player. Sequential is the initial default. The former randomized mode maps to Spread on upgrade.

**Return feed delay** applies only between Sequential rounds when Return speed exceeds Max speed. It delays feeding to seat 1 by 0 to 500 ms and defaults to 50 ms. The saved value persists across restarts. A 100 ms delay reduces a 280 ms lead to about 180 ms while the table keeps slowing down. The first round, other seats and final parking are unchanged.

| Mode | Order |
|---|---|
| By seat | Finish each hand before moving on. Three players with two cards each get `1 1 / 2 2 / 3 3`. Feed segments follow the overall card count. Round-end reverse +50% applies at the end of each hand. The final stroke has no reverse. |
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

Pile 1 is at park. Pile 2 is 60° away, requiring 30° more on the S1 tuning scale. With a 15° park angle the commands are 15° and 45°. Park angles above 145° prevent Shuffle. Saved seats stay unchanged. Shuffle uses normal turn speed and the saved feed lead. At 0% it waits for arrival and settling. Other values allow earlier feeding subject to the minimum interval after reverse.

## Single-seat test

Choose **Seat**, then **Deal one** or **Deal batch**. The default batch is 10 cards, adjustable from 2 to 162. The table holds its angle until the last reverse cycle and then parks. Tests use saved M2 settings and support pause, resume and stop. Compare completed cycles with actual output. Tests leave game settings unchanged.

## Tuning

The HS3 gearbox uses a Bambu Lab LA024 motor and the LA016 single-output gear set on M2. Firmware selects the HS3 direction and keeps the previous speed magnitude. Test feed uses the current on-screen values. Dealing uses saved settings. Unlock and briefly test the empty machine. The top of the roller should move toward the outlet.

**Seats** displays turntable angles relative to park. Point the outlet at seat 1 after unlocking and parking. Seat 1 follows the S1 park angle for every player count. Drag other seats in 1° table increments. In a default four-player layout, 0°, 90°, 180° and 270° on screen correspond to S1 commands of 15°, 60°, 105° and 150°. Six evenly spaced seats use 30° S1 steps. Upgrades keep layouts for one to six players. A layout with seven or more seats switches to the saved six-player preset. Without one, the board keeps the counts and spaces six seats evenly from the saved park angle, using 15° if necessary. Check the seat positions and total before starting.

| Control | Default | Range |
|---|---:|---|
| Feed speed | 100% | 1–100% |
| Voltage compensation | 0% | 0–30% in 1% steps |
| Feed time | 255 ms | At least 20 ms |
| Feed lead | 100% | 0–200%, whole numbers |
| Reverse speed | 100% | 1–100% |
| Delay before reverse | 100 ms | 60 to 500 ms, whole milliseconds |
| Reverse time | 100 ms | 0–1000 ms, independent of First card boost |
| First card boost | On | Feed 150 ms, reverse 100 ms, wait 100 ms |
| Park angle | 15° | 5–175° in 0.5° steps |
| Max speed | 90°/s | 10–360°/s |
| Return speed | 150°/s | 10–360°/s, initially inherits max speed on upgrade |
| Seat 1 return offset | 0° | −10° to +10° in 0.5° steps |
| Acceleration | 300 ms | 0–3000 ms |
| Deceleration | 300 ms | 0–3000 ms |
| Hold before return | 250 ms | 0–1000 ms |
| Return feed delay | 50 ms | 0–500 ms |
| Settle time | 0 ms | 0–3000 ms |

**Timing.** In normal rounds the table starts moving toward the next seat when forward feed ends. It parks after the last forward stroke of the final card. M2 brakes for the selected delay before reversing. Turning can overlap both braking and reverse. Zero reverse time skips the delay. Test feed uses the current on-screen delay. Save to apply it to all player counts. At least 50 ms must pass after reverse before the next feed. Travel and settling count toward this interval. With reverse disabled, turning still starts at the end of forward feed. The motor driver uses 20 speed levels. S1 speeds refer to interpolated servo commands. Actual table rotation is approximately double the servo angle change.

**Feed lead.** Multiply feed time by the lead percentage and round down to whole milliseconds. At 280 ms and 50%, feeding may start up to 140 ms before predicted arrival. Forward motor time stays at 280 ms. Short turns or the minimum interval can reduce the lead. When upgrading settings without this field, the default is 50%.

Turns with feed lead skip settling. Set 0% to wait until arrival and settling. Repeated feeds to the same seat, fixed-seat tests and parking keep their usual timing. If cards land toward the previous seat, lower the percentage and save. A normal stop during a test feed still completes the current card.

Above 100%, cards can leave the roller before arrival. At 200% and 280 ms, the lead can reach 560 ms. Braking and reverse still follow forward feed. The table finishes the current turn before heading for the next seat. Test with a small stack first.

**Return speed.** This applies only between Sequential rounds. When faster than Max speed, the servo slows linearly to Max speed before decelerating to zero. Short trips reduce the peak. Early feed is allowed only after the fast segment ends. With deceleration at zero the fast return still uses 200 ms for its final slowdown.

**Seat 1 return offset** applies in multiplayer Sequential games when Return speed exceeds Max speed. The setting uses S1 degrees from −10° to +10° in 0.5° steps, defaults to 0°, and persists after power loss. The opening uses half the offset and waits for the move and settling delay to finish before feeding. Extras and seat 1 in the first round share this angle. Later returns use the full offset. With park at 15° and offset at −10°, the opening targets 10°, later returns target 5°, and the final park remains 15°. Other modes and tests are unaffected. The target must stay within 0° to 180° and cannot reach or cross another seat.

For example, with a normal speed of 90°/s, return at 180°/s and deceleration at 400 ms, a long enough trip takes 200 ms to slow from 180°/s to 90°/s and 400 ms more to stop. Final parking, Zigzag, Spread, By seat and single-seat tests use normal speed.

## Device and Wi-Fi

Scan, connect or forget Wi-Fi networks while the board is idle, whether locked or unlocked. OTA still requires a locked board. The web controller uses HTTP without a login. Use an isolated, trusted network. Never expose it to the public internet.

- Tap **Network name** or its arrow to scan for 2.4 GHz networks. Close and reopen to rescan. Up to 32 names appear, with the strongest signal shown for duplicates. Choose a secured network or enter a hidden SSID manually, enter the password, then select **Save & restart**.
- The board retains up to 10 networks across upgrades. Names take 1–32 bytes and passwords 8–63 bytes. After reboot it tries a new connection for about 20 seconds. Only successful changes are saved. On failure the previous settings remain.
- **Connect** and **Forget** remain available for saved networks. Finish the deal or test first. Confirming a network change restarts the board in its locked state. Scanning keeps the current lock state. Unsaved edits are lost. Requests cannot be submitted offline or during an update.
- With one saved network the board connects directly. With several, it tries visible networks from strongest to weakest, then hidden or undetected networks. If all fail it starts its hotspot. It does not switch networks while dealing. Try [dealer.local](http://dealer.local/) or check the router for the new address.
- The default hotspot is **Orbit Lite** with password `88888888`. Join it and follow the network sign-in prompt if one appears. In hotspot mode the board directs network checks to the controls. If your phone does not open them automatically, stay connected and visit [192.168.4.1](http://192.168.4.1/). A previously forced hotspot returns to automatic selection after you connect to a saved network or successfully add one.

## OTA updates

Public firmware from 2.1.30 accepts custom `.dealer` packages, same-version reinstalls and compatible downgrades. Select **Choose file**, then **Upload & update**. Keep power connected. SHA-256 checks file integrity only. Install packages from trusted sources.

Run `python firmware/pack_update.py custom.dealer` from the repository root to package the version in `firmware/build.txt`. Use the [USB installer](https://casatift.github.io/Orbit128/) for a factory board.
