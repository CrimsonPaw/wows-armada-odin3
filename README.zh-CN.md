# 在 Linux 掌机上玩 PC 版《战舰世界》（AYN Odin 3 Portal / Armada OS）实战笔记

把 **PC 版《战舰世界》**（Steam `552990`）在这台 ARM Linux 掌机上用手柄玩起来，
记录踩过的三个坑。都是实机量出来的数据，不是猜的。

> 测试环境：**AYN Odin 3 Portal**（骁龙 8 Elite / SM8750）+ **Armada OS 20261229.c8e8a36**
> （testing 分支，内核 7.4.0，Steam 游戏模式 / gamescope）+ **Proton 11.0 ARM64**
> （`proton_11-arm64`）+ FEX，Steam app `552990`，2026-12。你的机器/系统版本可能不同，
> 数字当参考。

English: [README.md](README.md)

---

## 速查表

| 问题 | 原因 | 解法 |
|---|---|---|
| Steam 卡在「正在启动」转圈，进程活着 0% CPU | gamescope 只把带 `STEAM_GAME` X 属性的窗口当焦点，WoWs 的选区启动器没有 | 给窗口打 `STEAM_GAME` —— [§2](#2-steam-卡在正在启动转圈armada--gamescope) / `scripts/armada_steam_window_stamp.py` |
| 开 LSFG 帧生成后黑屏 | lsfg-vk 层在这套栈（DXVK + Gamescope WSI + HDR）上与 WoWs 不兼容 | 关掉 LSFG 层 —— [§3](#3-lsfg-帧生成--黑屏) |
| **任何布局下右扳机 R2 都不开火** | R2 最大只有 **68%** 量程（左扳机 98%），Steam Input 的 `Full Press` 要 >80% | Armada Control 里校准控制器，或把布局 activator 改 `Soft Press` —— [§4](#4-右扳机永不开火68-问题) |
| 电脑版 WoWs 根本不支持手柄 | 设计如此（支持手柄的是《战舰世界：传奇》2964090） | 靠 Steam Input 布局 —— [§1](#1-pc-版战舰世界没有原生手柄支持) |
| 想压在 ~15W | Armada Control 改的是**全局** `balanced` 档 | 数字见 [§5](#5-功耗--电池) |

---

## 1. PC 版《战舰世界》没有原生手柄支持

- 权威判据：Steam 商店 API 里 `552990` 的 `categories` **没有** "Full/Partial Controller Support"。
  支持手柄的是另一款 **World of Warships: Legends**（`2964090`）；Wargaming 官方按键说明也只有键鼠。
- 所以 Deck/SteamOS 和 Armada/Odin 上都是靠 **Steam Input**（手柄模拟键鼠）来玩；
  Steam 商店标的 Deck 兼容，指的是 Steam Input 默认布局，不是原生支持。
- 机器上默认挂的是 workshop 项 **`2749087993`「SteamDeck default」**（Official Configuration for
  Big Picture Mode，`controller_type: controller_neptune`）：

  | 输入 | 动作 |
  |---|---|
  | 左摇杆 | W/S/A/D（油门/舵）；按下 = 滚轮上（放大） |
  | 右摇杆 | 鼠标（`joystick_mouse`）；按下 = 滚轮下（缩小） |
  | LT | `LEFT_SHIFT`（望远镜） |
  | RT | `mouse_button LEFT`（开火） |
  | A / B / X / Y | 键 `3` / `2` / `4` / `1`（弹种） |
  | 十字键 | `R` / `Y` / `T` / `U`（消耗品） |
  | LB / RB | 鼠标右键 / 键 B、X |
  | 背键 | `O` / `P` |
  | escape / menu | ESC / RETURN / H；M / TAB |

  这套**不需要触摸板**也能用（Odin 3 没触摸板，只丢了那些额外触摸板菜单）。
- <https://www.steaminputdb.com/app/552990> 上的社区布局（当时 385 套，100+ 套 Steam Deck 型）
  九成是同一骨架加陀螺仪/背键/模式切换。逐份读过、觉得不错的：
  - `2805909192` **No compromises steamdeck layout** — 加陀螺仪瞄准、摇杆按下=自由光标/选目标、背键 C/P/F、LB/RB 滚轮，最接近官方默认的升级。
  - `3851473387` **WOWS_SteamDeck utilization maxing** — 作者自称快 2000 小时。
  - `3504571474` **WOW Steam Deck 0.6** — 含无线电通讯键。
  - `3578514249` **WoWs DD layout** — 背键做潜艇下潜/上浮。
  - `3576261975` **Minngos' fix Steering** — W/S 油门 + Q/E 锁舵。
  - `3737008969` "Ultimate" 号称全绑，但要在游戏里把消耗品改绑鼠标侧键 M3/M4/M5，不能直接套。
- 自己看布局：`scripts/steam_input_vdf_summary.py <file.vdf>`（把 Default 预设打印成
  「输入→模式→绑定」，并标出 trackpad 来源）。当前加载的配置文件：
  `grep 'Loaded Config.*552990' ~/.local/share/Steam/logs/console_log.txt | tail`，是纯文本 VDF。

## 2. Steam 卡在「正在启动」转圈（Armada / gamescope）

**现象**：点开始后一直转圈，游戏进程在、0% CPU、Steam 画面上没有游戏窗口。

**根因**：Armada 的 gamescope 是 `Virtual connector strategy: SteamControlled`——
只有带 **`STEAM_GAME`** X 属性（或 Steam 自己的）窗口才能拿焦点。WoWs 的 Steam 启动器
（Qt 选区窗，`WM_CLASS=steam_app_552990`，约 408×608，在 Xwayland `:1`）已映射但**没有
`STEAM_GAME`**，gamescope 焦点一直留在 Steam 大屏（appid 769）。

**只读诊断**：

```bash
python3 scripts/armada_steam_window_stamp.py --list --display :1   # :1 上的窗口
journalctl --user -u gamescope-session-plus@steam.service | grep 'focus:'
xprop -id 0x2400001 STEAM_GAME      # "not found" => 就是这个病
```

**解法**：给该窗口补 `STEAM_GAME`(CARDINAL/32)=552990，gamescope 同秒切焦点、
选区窗立刻出现：

```bash
python3 scripts/armada_steam_window_stamp.py
```

第一次选完地区点「开始游戏」后，以后启动会自动进游戏不再弹选区窗，所以通常只需戳一次。
以后 Armada 若给 `steam_app_*` 启动器窗口加焦点规则就不需要了——欢迎给
<https://github.com/armada-os/armada> 提 issue。

## 3. LSFG 帧生成 → 黑屏

- 开 **lsfg-vk 2.1.0** Vulkan 层（全局 `~/.config/lsfg-vk/conf.toml` 里加
  `active_in = [ "552990" ]` 的 profile）看起来一切正常：日志有
  `Loaded lsfg-vk layer version 2.1.0` / `Using profile with name 'World of Warships'
  (identified via Steam App ID)` / `Hooked new Vulkan device creation`。
- 但游戏随后卡死：窗口 1920×1080 已映射且有焦点，整屏**黑**，`profile/python.log` 停在
  `NOTICE: [Moo] Game is running on Adreno (TM) 830`（偶尔跟一行
  `ERROR: [CAT] Monitor crashed or was killed`）。把 WoWs profile 从 `conf.toml` 删掉照样黑
  —— 只要层在就挂。
- **解法**：把层文件改名禁用（`~/.local/share/vulkan/implicit_layer.d/` 下
  `VkLayer_LSFGVK_frame_generation.json` → `….disabled`），同样的 conf 立刻正常进港。
- 没试过的路子（仅记录）：像死亡搁浅那样包一层 `ENABLE_GAMESCOPE_WSI=0` + `DXVK_HDR=0`
  再开层。在有人验证前，WoWs 的帧生成当作不支持。

## 4. 右扳机永不开火：68% 问题

**现象**：所有布局 RT 都绑 `mouse_button LEFT`，但轻按重按 R2 都不开火；换布局没用
（它们都用 `Full Press` 激活）。

**怎么看手柄** —— Armada 的 InputPlumber 把物理手柄暴露成**虚拟 Steam Deck 手柄**
（`deck-uhid`，`Valve Steam Deck Controller`，HID `28de:12f0`），内核节点 `/dev/hidraw0`。
64 字节输入报告是 Steam Deck 报告（`0x01 0x00 0x09`，report 0x09）：

```
偏移 44  u16 LE   l_trigg     0..32767
偏移 46  u16 LE   r_trigg     0..32767
偏移 8   按键位（msb0: a b x y l1 r1 l2 r2 ...）   # l2/r2 = 数字 "click" 位
```

`scripts/check_deck_triggers.py` 读这个设备若干秒，报扳机峰值。Odin 3 Portal 实测：

| 扳机 | 峰值 | 占 32767 |
|---|---|---|
| L2 | 32155 | **98.1%** |
| R2 | 22358（按住 5 秒稳定值） | **68.2%** |

**为什么换布局/软件都没用**：InputPlumber 只有模拟值 **> 0.8** 才置 click 位
（`steam_deck_uhid.rs`: `state.r2 = value > 0.8;`），Steam Input 的 trigger **Full Press**
一样。0.68 永远过不了 0.8 → `mouse_button LEFT` 永远发不出去。左扳机 0.98 正常，所以 LT 能用。

**68% 的来历**：Odin 3 内置手柄走内核模块 **`rsinput`**（参数在
`/sys/module/rsinput/parameters/`：`trigger_left_max`、`trigger_right_max`、`*_deadzone`、
`*_antideadzone`、`axis_*_{min,center,max}` 等），左右扳机默认满量程都是 **1552**。
这台机器左扳机 raw 能到 ~1520，右扳机只到 ~1060 —— 默认满量程大于实际行程，就被缩成了
0.68。不是坏，是没校准。

### 解法 A —— 校准（推荐）

**Armada Control → 控制器 → 「校准控制器」**（Decky 插件 `armada-control`，`calibration.py`）：

1. 点「开始校准」；
2. 两个摇杆各四向推到底，保持到变绿；
3. 两个扳机按到底保持；
4. 「保存校准」。

向导测出各控制的真实最大值、留 3% 余量，写 `/etc/armada/input-calibration.json` 和
`rsinput` 参数并重载 InputPlumber。本机结果：`trigger_right_max: 1047`（左 1476）、
`calibrated: true` —— 之后两扳机 0–100%，Steam 能看到 `Full Press`，原版布局的
`mouse_button LEFT` 就能按设计开火。想退回点「恢复默认校准」。

校准后要重进游戏（或让窗口失焦再恢复），Steam Input 才会重新认手柄。

### 解法 B —— 设备没有校准界面

改布局 VDF：找到绑 `mouse_button LEFT` 的 trigger group（`"mode" "trigger"`），
把激活项 `"Full_Press"` 改成 `"Soft_Press"`。一拉扳机就触发，0.68 也够用；
但扳机变成一碰就走火，只当过渡方案。（备份 VDF；重新进游戏 Steam 才会重载布局。）

## 5. 功耗 / 电池

Armada Control 的功耗设置是**全局**的，不是单游戏：写到
`/etc/armada/power-profiles.conf` 的 `[profile.balanced]`（游戏模式用的档）。
Odin 3（SM8750）默认：

```ini
[profile.balanced]
cpu_governor=conservative
cpu_max=1.0
cpu_underclock=medium      # SM8750.medium = policy0 2227200, policy6 2246400 Hz
gpu_max=1.0
fan_curve=moderate
```

`underclock.SM8750.small/medium/large` = `2745600/3072000`、`2227200/2246400`、
`1785600/1958400` Hz。实测「约 15W」的自定义值：`cpu_governor=ondemand`、
`cpu_max_policy0=2400000`、`cpu_max_policy6=2841600`、`fan_curve=moderate` →
港口画面电池放电（`/sys/class/power_supply/battery/current_now` × `voltage_now`）
**13.6–15.9 W**，游戏正常玩。自己测：

```bash
c=$(cat /sys/class/power_supply/battery/current_now); v=$(cat /sys/class/power_supply/battery/voltage_now)
python3 -c "print(round(abs($c)/1e6*$v/1e6, 2), 'W')"
```

## 6. 其它

- Steam 把虚拟手柄标成 `28de:12f0`（"Generic Steam Controller"），日志里叫 `Controller 15`；
  `controller_neptune` 布局直接能用，不需要 ARM 版。
- Proton 用 `proton_11-arm64`（Proton 11.0 ARM64）+ FEX 默认档即可，安装约 89 GB。
- `…/ubuntu12_64 does not exist` + `LD_PRELOAD … gameoverlayrenderer.so … ignored` 是
  Armada ARM64 上每个游戏都有的常态日志，不是错误。
- 要 `PROTON_LOG=1`：Proton 目录下 `user_settings.py` 写 `user_settings = {"PROTON_LOG": "1"}`；
  日志很大，排完删。

## 文件

- `scripts/armada_steam_window_stamp.py` — 列出 / 补打 Xwayland `:1` 窗口的 `STEAM_GAME`
- `scripts/check_deck_triggers.py` — 量虚拟 Steam Deck 手柄 L2/R2（hidraw 0x09 报告）
- `scripts/steam_input_vdf_summary.py` — 把 Steam Input 布局 VDF 打印成表

MIT 许可，欢迎纠正 / 提 issue。
