# World of Warships on a Linux handheld (AYN Odin 3 Portal / Armada OS) — field notes

Getting the **PC version of World of Warships** (Steam app `552990`) playable with a
gamepad on an ARM Linux handheld, plus the three traps that cost us an evening.
Everything below was measured on real hardware, not guessed.

> Tested on: **AYN Odin 3 Portal** (Snapdragon 8 Elite, SM8750) running
> **Armada OS 20261229.c8e8a36** (testing branch, kernel 7.4.0, Steam Game Mode /
> gamescope), **Proton 11.0 ARM64** (`proton_11-arm64`) + FEX, Steam app `552990`,
> Dec 2026. Your unit / OS build may differ — treat numbers as "what one working
> setup looked like".

Chinese version: [README.zh-CN.md](README.zh-CN.md)

---

## TL;DR

| Problem | Cause | Fix |
|---|---|---|
| Steam stuck on the "launching" spinner, game process alive at 0 % CPU | gamescope only focuses windows carrying the `STEAM_GAME` X property; WoWs' region-picker launcher window has none | stamp `STEAM_GAME` on it — [§2](#2-stuck-on-the-steam-launching-spinner-armada-gamescope) / `scripts/armada_steam_window_stamp.py` |
| Black screen after enabling LSFG frame generation | lsfg-vk layer is incompatible with WoWs (DXVK + Gamescope WSI + HDR) on this stack | disable the LSFG layer — [§3](#3-lsfg-frame-generation--black-screen) |
| **Right trigger (R2/RT) never fires, on every layout** | R2 only reaches **68 %** of its range (left is 98 %); Steam Input `Full Press` needs > 80 % | calibrate the controller in Armada Control, or use `Soft Press` — [§4](#4-right-trigger-never-fires-the-68-bug) |
| PC WoWs has no controller support at all | by design (only WoWs: Legends does) | Steam Input layouts — [§1](#1-pc-world-of-warships-has-no-native-controller-support) |
| ~15 W battery target | Armada Control writes the **global** `balanced` profile | numbers in [§5](#5-power--battery-notes) |

---

## 1. PC World of Warships has no native controller support

- Authoritative check: Steam store API `categories` for `552990` contain **no**
  "Full/Partial Controller Support". The game that supports pads is the separate
  **World of Warships: Legends** (`2964090`). Wargaming's own key bindings page
  lists mouse/keyboard only.
- So on Deck/SteamOS and on Armada/Odin you play it through **Steam Input**
  (gamepad → keyboard/mouse translation). The Steam Deck "Verified/Playable" badge
  for WoWs refers to Steam Input's default layout, not native support.
- What's on the machine by default: workshop item **`2749087993` "SteamDeck default"**
  (Official Configuration for Big Picture Mode, `controller_type: controller_neptune`):

  | Input | Action |
  |---|---|
  | left stick | W/S/A/D (throttle + rudder); stick click = mouse wheel up (zoom) |
  | right stick | mouse (`joystick_mouse`); stick click = mouse wheel down |
  | LT | `LEFT_SHIFT` (binoculars) |
  | RT | `mouse_button LEFT` (fire) |
  | A / B / X / Y | keys `3` / `2` / `4` / `1` (shell types) |
  | D-pad | `R` / `Y` / `T` / `U` (consumables) |
  | LB / RB | right mouse / keys B, X |
  | back paddles | `O` / `P` |
  | escape / menu | ESC / RETURN / H; M / TAB |

  It is a perfectly fine baseline and **does not need trackpads** (Odin 3 has none;
  only the extra trackpad menus are lost).
- Community layouts on <https://www.steaminputdb.com/app/552990> (385 entries at
  the time of writing, 100+ Steam Deck type) are mostly the same skeleton with
  gyro / paddles / mode-shift tweaks. Ones we read and liked:
  - `2805909192` **No compromises steamdeck layout** — gyro aim, stick clicks for
    free cursor / target select, paddles C/P/F, LB/RB scroll. Closest upgrade to
    the official template.
  - `3851473387` **WOWS_SteamDeck utilization maxing** — author claims ~2000 h.
  - `3504571474` **WOW Steam Deck 0.6** — includes radio/communication binds.
  - `3578514249` **WoWs DD layout** — back paddles = submarine dive/surface.
  - `3576261975` **Minngos' fix Steering** — W/S throttle + Q/E rudder lock.
  - `3737008969` "Ultimate" claims "everything bound" but expects you to rebind
    consumables to mouse buttons M3/M4/M5 in-game — not a drop-in.
- Inspect any layout file yourself: `scripts/steam_input_vdf_summary.py <file.vdf>`
  (prints the Default preset as input → mode → bindings and flags trackpad sources).
  Current loaded file:
  `grep 'Loaded Config.*552990' ~/.local/share/Steam/logs/console_log.txt | tail`.
  It is a plain VDF (`"controller_mappings"`, repeated `group`/`preset` keys).

## 2. Stuck on the Steam "launching" spinner (Armada / gamescope)

**Symptom**: pressing Play shows Steam's spinning "launching" screen forever; the
game process exists, uses 0 % CPU, no window on the Steam display.

**Root cause**: Armada's gamescope runs `Virtual connector strategy:
SteamControlled` — only windows carrying the **`STEAM_GAME`** X property (or Steam's
own windows) are eligible for focus. WoWs' Steam launcher (a Qt region picker,
`WM_CLASS=steam_app_552990`, ~408×608, on Xwayland `:1`) is mapped but **has no
`STEAM_GAME`**, so gamescope keeps focus on Steam Big Picture (appid 769).

**Diagnose** (all read-only, no screenshots needed):

```bash
# windows on the game Xwayland display
python3 scripts/armada_steam_window_stamp.py --list --display :1
# gamescope focus changes
journalctl --user -u gamescope-session-plus@steam.service | grep 'focus:'
# the property on a specific window
xprop -id 0x2400001 STEAM_GAME      # "not found" => this bug
```

**Fix**: set `STEAM_GAME` (CARDINAL/32) = `552990` on that window — gamescope
switches focus in the same second and the region picker appears:

```bash
python3 scripts/armada_steam_window_stamp.py          # tags every mapped steam_app_* window lacking STEAM_GAME
```

After the first run (region chosen + "Play"), later launches go straight into the
game without showing the picker, so you usually only need this once. If Armada
later ships a focus rule for `steam_app_*` launcher windows this becomes
unnecessary — worth reporting upstream at <https://github.com/armada-os/armada>.

## 3. LSFG frame generation → black screen

- Enabling the **lsfg-vk 2.1.0** Vulkan implicit layer (global `~/.config/lsfg-vk/conf.toml`
  profile with `active_in = [ "552990" ]`) *looks* healthy: the log says
  `Loaded lsfg-vk layer version 2.1.0` / `Using profile with name 'World of Warships'
  (identified via Steam App ID)` / `Hooked new Vulkan device creation`.
- But the game then hangs: window mapped at 1920×1080, focused, screen **black**,
  `.../World of Warships/profile/python.log` stops at
  `NOTICE: [Moo] Game is running on Adreno (TM) 830` (sometimes followed by
  `ERROR: [CAT] Monitor crashed or was killed`). Removing the WoWs profile from
  `conf.toml` does **not** help — the layer's mere presence breaks the launch.
- **Fix**: disable the layer (`mv VkLayer_LSFGVK_frame_generation.json ...json.disabled`
  under `~/.local/share/vulkan/implicit_layer.d/`). Same `conf.toml` numbers then
  boot to the port fine.
- Not tried (so untested, reported for completeness): wrapping the launch like
  Death Stranding does with `ENABLE_GAMESCOPE_WSI=0` + `DXVK_HDR=0` before enabling
  the layer. Treat frame generation for WoWs as unsupported on this stack until
  someone verifies that.

## 4. Right trigger never fires (the 68 % bug)

**Symptom**: every layout binds RT to `mouse_button LEFT`, yet tapping or squeezing
R2 does nothing in battle. Switching layouts doesn't help (all of them use the same
`Full Press` activator for triggers).

**How to look at the controller** — Armada's InputPlumber exposes the physical pad
as a **virtual Steam Deck controller** (`deck-uhid`, `Valve Steam Deck Controller`,
HID `28de:12f0`), and the kernel exposes it as `/dev/hidraw0`. Its 64-byte input
report is a Steam Deck report (`0x01 0x00 0x09`, report 0x09):

```
offset 44  u16 LE   l_trigg     0..32767
offset 46  u16 LE   r_trigg     0..32767
offset 8   buttons (msb0: a b x y l1 r1 l2 r2 ...)   # l2/r2 = binary "click" bits
```

`scripts/check_deck_triggers.py` reads that device for N seconds and reports the
peak of each trigger. Measured on the Odin 3 Portal:

| Trigger | peak raw | % of 32767 |
|---|---|---|
| L2 (LT) | 32155 | **98.1 %** |
| R2 (RT) | 22358 (steady while held for 5 s) | **68.2 %** |

**Why that means "neither software nor a new layout will ever fix it"**:
InputPlumber sets the binary click bit only when the analog value exceeds **0.8**
(`steam_deck_uhid.rs`: `state.r2 = value > 0.8;`), and Steam Input's trigger
**Full Press** activator behaves the same way. 0.68 can never cross 0.8, so the
`mouse_button LEFT` binding is never emitted. Left trigger (0.98) is fine — which is
why LT→Shift / binoculars works.

**Where 68 % comes from**: the Odin 3's built-in gamepad is driven by the kernel
module **`rsinput`** (parameters in `/sys/module/rsinput/parameters/`:
`trigger_left_max`, `trigger_right_max`, `*_deadzone`, `*_antideadzone`,
`axis_*_min/center/max/...`). Its default full scale is **1552** for both triggers.
On this unit the left trigger really reaches ~1520 counts but the right one only
~1060 — the default calibration is simply larger than the trigger's actual travel,
so the driver scales it to 0.68. Nothing is broken; it is uncalibrated.

### Fix A — calibrate (recommended)

**Armada Control → Controller → "Calibrate controller"** (Decky plugin
`armada-control`, `calibration.py`):

1. press *Start Calibration*;
2. push each stick to all four directions, hold until the marker turns green;
3. pull both triggers fully and hold;
4. *Save Calibration*.

The wizard measures each control's real maximum, leaves a 3 % margin, writes
`/etc/armada/input-calibration.json` and the `rsinput` parameters, and reloads
InputPlumber. On our unit it produced `trigger_right_max: 1047` (left 1476),
`calibrated: true` — after that both triggers read 0–100 %, Steam sees `Full Press`
normally, and the stock layouts' `mouse_button LEFT` fires as designed. Use the
wizard's *Reset to Defaults* to undo.

Restart the game (or at least unfocus/refocus it) after calibrating so Steam
Input picks up the re-created controller.

### Fix B — no calibration UI on your device

Patch the layout VDF: find the trigger group holding `mouse_button LEFT`
(`"mode" "trigger"`), change its activator `"Full_Press"` → `"Soft_Press"`.
That fires as soon as the trigger moves, so 0.68 is enough. Works, but the trigger
becomes hair-trigger — treat it as a stopgap. (Back up the VDF; Steam reloads a
layout when it loads the game again.)

## 5. Power / battery notes

Armada Control's power settings are **global**, not per-game: they are written to
`/etc/armada/power-profiles.conf` under `[profile.balanced]` (the profile Game Mode
uses). Defaults on Odin 3 (SM8750):

```ini
[profile.balanced]
cpu_governor=conservative
cpu_max=1.0
cpu_underclock=medium      # SM8750.medium = policy0 2227200, policy6 2246400 Hz
gpu_max=1.0
fan_curve=moderate
```

`underclock.SM8750.small/medium/large` = `2745600/3072000`, `2227200/2246400`,
`1785600/1958400` Hz. A custom "about 15 W" set we measured: `cpu_governor=ondemand`,
`cpu_max_policy0=2400000`, `cpu_max_policy6=2841600`, `fan_curve=moderate` →
battery draw in port (`/sys/class/power_supply/battery/current_now` × `voltage_now`)
**13.6–15.9 W**, game playable. Measure your own:

```bash
c=$(cat /sys/class/power_supply/battery/current_now); v=$(cat /sys/class/power_supply/battery/voltage_now)
python3 -c "print(round(abs($c)/1e6*$v/1e6, 2), 'W')"
```

## 6. Misc observations

- Steam Input / Steam reports the virtual pad as controller type `28de:12f0`
  ("Generic Steam Controller") and labels it `Controller 15` in
  `~/.local/share/Steam/logs/controller.txt`. `controller_neptune` layouts work
  as-is; no ARM-specific layout needed.
- Proton: `proton_11-arm64` (Proton 11.0 ARM64) runs the game on FEX default
  profile. Install is ~89 GB.
- A harmless but noisy log line: `…/ubuntu12_64 does not exist` +
  `LD_PRELOAD … gameoverlayrenderer.so … ignored` appears on Armada ARM64 for
  every game — not an error.
- `PROTON_LOG=1` via Proton's `user_settings.py` (`user_settings = {"PROTON_LOG": "1"}`)
  works if you need it; the log is huge, delete it after.

## Files

- `scripts/armada_steam_window_stamp.py` — list/stamp `STEAM_GAME` on Xwayland `:1`
- `scripts/check_deck_triggers.py` — measure L2/R2 of the virtual Steam Deck pad (hidraw 0x09 report)
- `scripts/steam_input_vdf_summary.py` — dump a Steam Input layout VDF as a table

MIT licensed. Issues / corrections welcome.
