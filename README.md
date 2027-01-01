# Myron Leica Camera Port for HyperOS 4.0 (KernelSU + `nomount`)

[English](#english) | [中文](#中文)

---

<a id="english"></a>
## English

This repository ports [`lolipuru/device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica) to **stock HyperOS 4.0 (Android 17)** on **Poco F8 Ultra (`myron`)** as a **single KernelSU + `nomount` module** (`myron_leica_camera`). No standalone Xposed/Vector camera unlock module or separate property-toggle module is needed.

> **Disclaimer:** No proprietary Xiaomi APKs, OTA images, DEX files, watermark assets, `.so` binaries, or signing keystores are distributed in this repository. Supply your own locally extracted files when building.

### Supported Bases
- **Device:** Poco F8 Ultra (`myron`, EEA `25102PCBEG`)
- **Host ROM:** HyperOS 4.0 (`OS4.0.1.0.XPMEUXM` / Android 17)
- **Root / Mount:** KernelSU (`ksud 3.0.0`) + `nomount` metamodule

| Base Camera APK | Patcher | Status |
| :--- | :--- | :--- |
| **Xiaomi 18 Pro Max (`madrid`) CN `OS4.0.100.5.XEOCNXM` — `MiuiCamera.apk` v6.8.003500.6** (`versionCode=680035006`) | [`hyperos4-ksu/patch_miuicamera_6.8.003500.py`](hyperos4-ksu/patch_miuicamera_6.8.003500.py) | **Recommended (v1.2.3)** — Leica Edition UI (`LCC` + `2:3` ratio), clean hides, color palette (`styleVersion=2`), Street `225` & 200MP fixes, **Pro preset (`C0`/`C1`) crash & dialog UI fixes**, plus SuperMoon (`188`), Cinematic (`227`), ID Card (`182`), OCR, and 11 hidden watermarks |
| **Xiaomi 17 (`pudding`) CN `OS4.0.8.0.XPCCNXM` — `MiuiCamera.apk` v6.7.000710.0** (`versionCode=670007100`) | [`hyperos4-ksu/patch_miuicamera_6.7.000710.py`](hyperos4-ksu/patch_miuicamera_6.7.000710.py) | **Stable (v1.1.0)** — Previous stable base with SuperMoon (`188`), Cinematic (`227`), ID Card (`182`), OCR, and 11 hidden watermarks |

### What's New in `v1.2.3` (`6.8.003500.6` from `madrid`)

| Area | Status | Method |
| :--- | :--- | :--- |
| **Pro preset (`C0`/`C1`) crash & dialog UI fixes** | Verified | `classes3.dex`: guards `U9/j0;.Wu()V` (`0x2c7a34`, `isAdded()` + `V`/`O` null checks) and `U9/j0;.bt(String)V` (`0x2c7d0c`, `isAdded()`) against `IllegalStateException` on rapid exit after saving. `classes.dex`: fixes `E4/v$a;.i` (`0x221f38`, divider `-6 → -9`) and `E4/v$b;.v` (`0x222774`, Palette V2 split `-5 → -8`) so all 8 palette items show icons & divider sits below Metering Mode; swaps `0x7f06038e` (`#3d000000`) → `0x7f060b14` (`style_dialog_text`, `#80000000` day / `#66ffffff` night) in `E4/v$b.{v,x}` |
| :--- | :--- | :--- |
| **11 hidden watermarks (`WmUnlock`)** | Verified | `classes.dex`: adds `com.android.camera.compat.WmUnlock` and guards all 10 `LimitationUtil` predicates (`LGg/{t..C};.invoke`, located by `.class` header for APFS safety) to keep Leica `2, 88–92, 104, 111` + CN tag `9, 10, 11` (15 Leica watermarks visible in Settings incl. cloud-synced ones) |
| **SuperMoon (`188`) & Cinematic (`227`)** | Verified | Unfinals `U3()` & `w1()` in `classes3.dex`; overrides `Myron.U3() → true` (`MoonModuleEntry`) and `Myron.w1() → true` (`Pe.b.O()`) in `classes11.dex` |
| **ID Card (`182`) & OCR gates** | Verified | `classes3.dex`: patches `Pe/b;.b1()Z` (`0x29cc4c`) and `Pe/b;.x1()Z` (`0x29cf58`) to `return true` + `nop` padding (bypasses EEA/global `Pe.b.K()` gate) |
| **Xiaomi 17 Ultra by Leica UI (`LCC`)** | Verified | `hyperos4-ksu/module_scripts/common.sh`: `ro.theme_customize=LCC` — unlocks rounded viewfinder, square zoom bar, Leica Red `#e20612` accents, icon-only top menu, and **`2:3` (`3x2`) aspect ratio** (`2730×4096`) |
| **Clean hiding of unsupported entries** | Verified | `classes3.dex` `A9/n;.a()Z` (`0x1dd158`) `true → false` hides hardware-only **Master Zoom Ring (`大师变焦环`)** (settings + search); `Myron.d3() → false` hides unsupported **Leica Essential (`徕卡一瞬`, `256`)** mode, `徕卡一瞬镜头虚化`, and related copy mentions |
| **Device overrides (`com.mi.device.Myron`)** | Verified | Unfinals `madrid` obfuscated base class + 13 methods in `classes3.dex`; compiles `Myron` / `Myron_gl` into `classes11.dex` (zoom arrays, Master lenses `28/35/50/75/135mm`, `ultra_tele`, shutter speeds, branding, `o3() → false`, `d3() → false`, `U3() → true`, `w1() → true`) |
| **Street mode (`225`) crash fix** | Verified | `classes.dex` `Lv6/e;.m()I`: patches hardcoded `roleId=65 → 60` (SAT camera id `5` on `myron`); all 5 focal lengths capture cleanly |
| **200MP (`175`) FC fix & 50MP** | Verified | `Myron.o3() → false` (removes incompatible `2亿` entry) + `PixelModule.onCaptureStart` null check in `classes.dex`; Photo (`163`) top-menu `50MP` captures cleanly |
| **Color palette (`调色盘`) & toggles** | Verified | `hyperos4-ksu/module_scripts/common.sh`: `camera.feature.styleVersion=2`, `camera.lab.options=true`, `camera.feature.isSupportIdPhoto=true`, `ro.theme_customize=LCC` |

### Quick Start (`6.8.003500.6` — `madrid`)

Expected source APK SHA-256: `119304de7ef2532c6973187594a1fe3f6b8d7f86d1e8df27c27fb7db48736b8d`

```bash
# 1. Generate your own local keystore once (never commit it)
keytool -genkeypair -v -keystore ./local_port.jks -alias leicaport \
  -keyalg RSA -keysize 2048 -validity 10000 -storepass android -keypass android \
  -dname "CN=LocalPort"

# 2. Patch & sign MiuiCamera.apk (requires JDK 11+, apktool, and Android SDK d8/zipalign/apksigner)
python3 ./hyperos4-ksu/patch_miuicamera_6.8.003500.py \
  --input ./inputs/MiuiCamera_6.8.003500.6_madrid.apk \
  --output ./MiuiCamera_6.8.003500.6_myron_signed.apk \
  --keystore ./local_port.jks \
  --ks-pass android --key-alias leicaport
```

For `6.7.000710.0` (`v1.1.0`), replace the script with `./hyperos4-ksu/patch_miuicamera_6.7.000710.py`.

Package the signed APK together with the patched `.so` libraries, `hyperos4-ksu/configs/camera/`, `hyperos4-ksu/sepolicy.rule`, and `hyperos4-ksu/module_scripts/{common.sh,post-fs-data.sh,service.sh}` under the top-level `product/` and `odm/` layout for `nomount`. When upgrading `versionCode` across bases, clear both `/data/dalvik-cache/*/*MiuiCamera*` and stale `/data/system/package_cache/*/MiuiCamera-*` before rebooting (see troubleshooting notes in `hyperos4-ksu/README.md`).

For full `.so` patch offsets, module layout, `nomount` upgrade notes, and the legacy `6.7.000280.0` (`build_ksu_module.sh`) workflow, see **[`hyperos4-ksu/README.md`](hyperos4-ksu/README.md)**.

### Credits
- **Upstream author:** [`lolipuru`](https://github.com/lolipuru) (`Instantnoodlep`) — [`device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica)
- **Pudding vendor blobs:** [`xiaomi-pudding/vendor_xiaomi_pudding`](https://gitlab.com/xiaomi-pudding/vendor_xiaomi_pudding)

---

<a id="中文"></a>
## 中文

本仓库将 [`lolipuru/device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica) 适配到 **Poco F8 Ultra（`myron`）原生澎湃 OS 4.0（Android 17）**，整合为**单一 KernelSU + `nomount` 模块**（`myron_leica_camera`），无需额外的 Vector/Xposed 相机解锁模块或独立的 prop 开关模块。

> **声明：** 本仓库不分发任何小米原厂 APK、官方 OTA 包、DEX 文件、水印素材、专有 `.so` 二进制文件或签名密钥，请在本地提取后自行构建。

### 支持的底包版本
- **设备：** Poco F8 Ultra（`myron`，EEA 版 `25102PCBEG`）
- **宿主系统：** 澎湃 OS 4.0（`OS4.0.1.0.XPMEUXM` / Android 17）
- **Root / 挂载：** KernelSU（`ksud 3.0.0`）+ `nomount` 元模块

| 底包相机 APK | 补丁脚本 | 状态 |
| :--- | :--- | :--- |
| **小米 18 Pro Max（`madrid`）CN `OS4.0.100.5.XEOCNXM` — `MiuiCamera.apk` v6.8.003500.6**（`versionCode=680035006`） | [`hyperos4-ksu/patch_miuicamera_6.8.003500.py`](hyperos4-ksu/patch_miuicamera_6.8.003500.py) | **推荐（v1.2.3）** — 徕卡版 UI（`LCC` + `2:3` 画幅）、洁癖隐藏、调色盘（`styleVersion=2`）、修复街拍 `225` 与 2 亿 `175` 闪退、**修复专业模式参数预设（`C0`/`C1`）闪退与新建弹窗 UI 错位/文字发淡**，并已迁移超级月亮（`188`）、电影模式（`227`）、拍身份证（`182`）、OCR 及 11 款隐藏水印 |
| **小米 17（`pudding`）CN `OS4.0.8.0.XPCCNXM` — `MiuiCamera.apk` v6.7.000710.0**（`versionCode=670007100`） | [`hyperos4-ksu/patch_miuicamera_6.7.000710.py`](hyperos4-ksu/patch_miuicamera_6.7.000710.py) | **稳定版（v1.1.0）** — 上一稳定底包，含超级月亮（`188`）、电影模式（`227`）、拍身份证（`182`）、OCR、11 款隐藏水印 |

### `v1.2.3` 更新内容（`madrid` `6.8.003500.6`）

| 分类 | 状态 | 实现方式 |
| :--- | :--- | :--- |
| **专业模式参数预设（`C0`/`C1`）闪退与弹窗 UI 修复** | 已验证 | `classes3.dex`：在 `U9/j0;.Wu()V`（`0x2c7a34`，`isAdded()` + `V`/`O` 判空）与 `U9/j0;.bt(String)V`（`0x2c7d0c`，`isAdded()`）补充生命周期保护，修复保存后立即退出/重载引发的 `IllegalStateException`。`classes.dex`：修补 `E4/v$a;.i`（`0x221f38`，分隔线 `-6 → -9`）与 `E4/v$b;.v`（`0x222774`，调色盘分段 `-5 → -8`），恢复饱和度/影调/柔光图标并将横线移回「测光模式」下方；`E4/v$b.{v,x}` 文本/图标色从 `0x7f06038e`（`#3d000000`）改为 `0x7f060b14`（`style_dialog_text`，日间 `#80000000` / 夜间 `#66ffffff`） |
| :--- | :--- | :--- |
| **11 款隐藏水印（`WmUnlock`）** | 已验证 | `classes.dex`：注入 `com.android.camera.compat.WmUnlock` 并拦截全部 10 个 `LimitationUtil` 过滤器 `LGg/{t..C};.invoke`（按 `.class` 头匹配，兼容 APFS），放行徕卡 `2, 88–92, 104, 111` 与 CN 标签 `9, 10, 11`（实测设置页显示 15 款徕卡水印含云端项） |
| **超级月亮（`188`）与电影模式（`227`）** | 已验证 | `classes3.dex` 解除 `U3()` 与 `w1()` `final`，在 `classes11.dex` 覆写 `Myron.U3() → true`（`MoonModuleEntry`）与 `Myron.w1() → true`（`Pe.b.O()`） |
| **拍身份证（`182`）与 OCR 门控** | 已验证 | `classes3.dex`：修补 `Pe/b;.b1()Z`（`0x29cc4c`）与 `Pe/b;.x1()Z`（`0x29cf58`）为 `return true` + `nop` 填充（绕过 EEA/global 的 `Pe.b.K()` 限制） |
| **小米 17 Ultra 徕卡版 UI（`LCC`）** | 已验证 | `hyperos4-ksu/module_scripts/common.sh`：`ro.theme_customize=LCC` — 解锁圆角取景框、方正缩放条、徕卡红 `#e20612` 点缀、无文字极简菜单与 **`2:3`（`3x2`）画幅**（实拍 `2730×4096`） |
| **洁癖隐藏无效/硬件专属项** | 已验证 | `classes3.dex` `A9/n;.a()Z`（`0x1dd158`）`true → false` 隐藏 **「大师变焦环」**（含设置搜索）；`Myron.d3() → false` 隐藏 **「徕卡一瞬」（`256`）**、`徕卡一瞬镜头虚化` 及相关文案 |
| **机型覆写（`com.mi.device.Myron`）** | 已验证 | 在 `classes3.dex` 解除混淆基类及 13 个方法 `final` 限制，编译 `Myron` / `Myron_gl` 写入 `classes11.dex`（变焦档位、大师镜头 `28/35/50/75/135mm`、`ultra_tele`、快门范围、机型标识、`o3() → false`、`d3() → false`、`U3() → true`、`w1() → true`） |
| **街拍模式（`225`）闪退修复** | 已验证 | `classes.dex` 修补 `Lv6/e;.m()I`：硬编码 `roleId=65 → 60`（`myron` SAT 相机 ID `5`），5 焦段实拍通过 |
| **2 亿（`175`）闪退修复与 50MP** | 已验证 | `Myron.o3() → false`（移除不兼容 `2亿` 入口）+ `PixelModule.onCaptureStart` 判空；普通拍照（`163`）顶部 `5000万` 实拍正常 |
| **调色盘与隐藏开关** | 已验证 | `hyperos4-ksu/module_scripts/common.sh`：`camera.feature.styleVersion=2`、`camera.lab.options=true`、`camera.feature.isSupportIdPhoto=true`、`ro.theme_customize=LCC` |

### 快速构建（`6.8.003500.6` — `madrid`）

原版 APK 预期 SHA-256：`119304de7ef2532c6973187594a1fe3f6b8d7f86d1e8df27c27fb7db48736b8d`

```bash
# 1. 首次本地生成签名密钥（切勿提交到仓库）
keytool -genkeypair -v -keystore ./local_port.jks -alias leicaport \
  -keyalg RSA -keysize 2048 -validity 10000 -storepass android -keypass android \
  -dname "CN=LocalPort"

# 2. 修补并签名 MiuiCamera.apk（需 JDK 11+、apktool 与 Android SDK 的 d8/zipalign/apksigner）
python3 ./hyperos4-ksu/patch_miuicamera_6.8.003500.py \
  --input ./inputs/MiuiCamera_6.8.003500.6_madrid.apk \
  --output ./MiuiCamera_6.8.003500.6_myron_signed.apk \
  --keystore ./local_port.jks \
  --ks-pass android --key-alias leicaport
```

如需构建 `6.7.000710.0`（`v1.1.0`），改用 `./hyperos4-ksu/patch_miuicamera_6.7.000710.py`。

将签名后的 APK 连同修补后的 `.so`、`hyperos4-ksu/configs/camera/`、`hyperos4-ksu/sepolicy.rule` 以及 `hyperos4-ksu/module_scripts/{common.sh,post-fs-data.sh,service.sh}` 按 `nomount` 顶层 `product/`、`odm/` 目录打包成 KernelSU 模块即可。跨版本升级时请同步清理 `/data/dalvik-cache/*/*MiuiCamera*` 与旧的 `/data/system/package_cache/*/MiuiCamera-*` 后重启（避免顶部 `照片像素：%s` 显示异常）。

完整的 `.so` 补丁偏移、模块目录结构、`nomount` 跨版本升级提示以及旧版 `6.7.000280.0`（`build_ksu_module.sh`）说明，请查看 **[`hyperos4-ksu/README.md`](hyperos4-ksu/README.md)**。

### 致谢
- **上游作者：** [`lolipuru`](https://github.com/lolipuru)（`Instantnoodlep`）— [`device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica)
- **Pudding 徕卡组件来源：** [`xiaomi-pudding/vendor_xiaomi_pudding`](https://gitlab.com/xiaomi-pudding/vendor_xiaomi_pudding)
