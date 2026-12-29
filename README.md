# Myron Leica Camera Port for HyperOS 4.0 (KernelSU + `nomount`)

[English](#english) | [中文](#中文)

---

<a id="english"></a>
## English

This repository ports [`lolipuru/device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica) to **stock HyperOS 4.0 (Android 17)** on **Poco F8 Ultra (`myron`)** as a **single KernelSU + `nomount` module** (`myron_leica_camera` **v1.1.0**). No standalone Xposed/Vector camera unlock module or separate property-toggle module is needed.

> **Disclaimer:** No proprietary Xiaomi APKs, OTA images, `.so` binaries, or signing keystores are distributed in this repository. Supply your own locally extracted files when building.

### Current Target (Recommended)
- **Device:** Poco F8 Ultra (`myron`, EEA `25102PCBEG`)
- **Host ROM:** HyperOS 4.0 (`OS4.0.1.0.XPMEUXM` / Android 17)
- **Base Camera APK:** Xiaomi 17 (`pudding`) CN **`OS4.0.8.0.XPCCNXM` — `MiuiCamera.apk` v6.7.000710.0** (`versionCode=670007100`)
- **Root / Mount:** KernelSU (`ksud 3.0.0`) + `nomount` metamodule

### What's Unlocked (`v1.1.0`)

| Area | Features | Method |
| :--- | :--- | :--- |
| **Leica core** | Leica Authentic / Vibrant, filters, Master lenses (`28/35/50/75/135mm`), Dolby Vision video, FastShot, 12.5M RAW, UltraRAW (16-bit lossless DNG) | `Myron` overrides in `classes12.dex` + 3 `.so` binary patches |
| **Street mode fix** | Fixes crash in Street mode (`225`) on `myron` HAL (`roleId=65 → 60` fallback) | `x6.e.o()` patch in `classes.dex` |
| **`FaceColor` pipeline** | Restores `com.xiaomi.plugin.facecolor` on SAT/dual-bokeh snapshot (`persist.vendor.camera.facecolor.enabled=0/1` hot toggle) | `hyperos4-ksu/configs/camera/` |
| **Hidden modes** | SuperMoon (`188`), Cinematic (`227`), ID Card capture (`182`), OCR text extraction | `Myron.{z6,D2}` (`classes12.dex`) + `Te.b.{V0,n1}` (`classes4.dex`) |
| **Hidden watermarks** | Leica (`2, 88–92, 104, 111`) + CN check-in/tag (`9, 10, 11`), auto-extracted from APK on boot | `WmUnlock` + 10 `LRg/{u..D}` guards (`classes5.dex`) + `service.sh` |
| **Hidden toggles** | Lab Options (`camera.lab.options=true`), ID Photo (`camera.feature.isSupportIdPhoto=true`) | `hyperos4-ksu/module_scripts/` via `resetprop` |

**Verified and excluded:** AI Composition (`168`) / Posture Guide (`libHawk.so` mismatch exit + CN cloud `avatar-ai.sec.miui.com`), video watermark (`watermarkV2.so` HAL unsupported), Magic Clone (`185`, missing `libfenshen_snpe.so`), and redundant/debug props (`camera.photo.manually.focus.enabled`, `camera.debug.preview.10bit`, `highDynamicColor.forceEnable`, `ev.adjust.rect.enabled`).

### Quick Start (`6.7.000710.0`)

```bash
python3 ./hyperos4-ksu/patch_miuicamera_6.7.000710.py \
  --input ./inputs/MiuiCamera_6.7.000710.0_cn.apk \
  --output ./MiuiCamera_6.7.000710.0_myron_signed.apk \
  --keystore /path/to/local.jks \
  --ks-pass android --key-alias leicaport
```

Package the signed APK together with the patched `.so` libraries, `hyperos4-ksu/configs/camera/`, `hyperos4-ksu/sepolicy.rule`, and `hyperos4-ksu/module_scripts/{common.sh,post-fs-data.sh,service.sh}` under the top-level `product/` and `odm/` layout for `nomount`.

For full `.so` patch offsets, module layout, `nomount` upgrade notes, and the legacy `6.7.000280.0` (`build_ksu_module.sh`) workflow, see **[`hyperos4-ksu/README.md`](hyperos4-ksu/README.md)**.

### Credits
- **Upstream author:** [`lolipuru`](https://github.com/lolipuru) (`Instantnoodlep`) — [`device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica)
- **Pudding vendor blobs:** [`xiaomi-pudding/vendor_xiaomi_pudding`](https://gitlab.com/xiaomi-pudding/vendor_xiaomi_pudding)

---

<a id="中文"></a>
## 中文

本仓库将 [`lolipuru/device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica) 适配到 **Poco F8 Ultra（`myron`）原生澎湃 OS 4.0（Android 17）**，整合为**单一 KernelSU + `nomount` 模块**（`myron_leica_camera` **v1.1.0**），无需额外的 Vector/Xposed 相机解锁模块或独立的 prop 开关模块。

> **声明：** 本仓库不分发任何小米原厂 APK、官方 OTA 包、专有 `.so` 二进制文件或签名密钥，请在本地提取后自行构建。

### 当前推荐版本
- **设备：** Poco F8 Ultra（`myron`，EEA 版 `25102PCBEG`）
- **宿主系统：** 澎湃 OS 4.0（`OS4.0.1.0.XPMEUXM` / Android 17）
- **底包相机：** 小米 17（`pudding`）CN **`OS4.0.8.0.XPCCNXM` — `MiuiCamera.apk` v6.7.000710.0**（`versionCode=670007100`）
- **Root / 挂载：** KernelSU（`ksud 3.0.0`）+ `nomount` 元模块

### 已解锁功能（`v1.1.0`）

| 分类 | 功能 | 实现方式 |
| :--- | :--- | :--- |
| **徕卡核心** | 徕卡经典/生动、全套滤镜、大师镜头（`28/35/50/75/135mm`）、杜比视界视频、街拍、12.5M RAW、UltraRAW（16-bit 无损 DNG） | `classes12.dex` 覆写 `Myron` + 3 个 `.so` 二进制补丁 |
| **街拍修复** | 修复 `myron` HAL 缺失 `roleId=65` 导致的街拍模式（`225`）闪退（回退至 `roleId=60`） | `classes.dex` 修补 `x6.e.o()` |
| **`FaceColor` 管线** | 恢复 SAT / 双摄虚化抓拍中的 `com.xiaomi.plugin.facecolor`（支持 `persist.vendor.camera.facecolor.enabled=0/1` 热切换） | `hyperos4-ksu/configs/camera/` |
| **隐藏模式** | 超级月亮（`188`）、电影模式（`227`）、拍身份证（`182`）、OCR 提取文字 | `Myron.{z6,D2}`（`classes12.dex`）+ `Te.b.{V0,n1}`（`classes4.dex`） |
| **隐藏水印** | 徕卡水印（`2, 88–92, 104, 111`）+ 打卡水印（`9, 10, 11`），开机自动从 APK 解压 | `WmUnlock` + 10 个 `LRg/{u..D}` 守卫（`classes5.dex`）+ `service.sh` |
| **隐藏开关** | 实验室选项（`camera.lab.options=true`）、证件照（`camera.feature.isSupportIdPhoto=true`） | `hyperos4-ksu/module_scripts/`（`resetprop`） |

**已实测并排除：** AI 帮拍（`168`）/ 姿势引导构图（`libHawk.so` 触发机型/版本不匹配退出且依赖国行云端 `avatar-ai.sec.miui.com`）、视频水印（`watermarkV2.so` HAL 不支持）、魔法分身（`185`，缺 `libfenshen_snpe.so`），以及冗余/纯调试 prop（`camera.photo.manually.focus.enabled`、`camera.debug.preview.10bit`、`highDynamicColor.forceEnable`、`ev.adjust.rect.enabled`）。

### 快速构建（`6.7.000710.0`）

```bash
python3 ./hyperos4-ksu/patch_miuicamera_6.7.000710.py \
  --input ./inputs/MiuiCamera_6.7.000710.0_cn.apk \
  --output ./MiuiCamera_6.7.000710.0_myron_signed.apk \
  --keystore /path/to/local.jks \
  --ks-pass android --key-alias leicaport
```

将签名后的 APK 连同修补后的 `.so`、`hyperos4-ksu/configs/camera/`、`hyperos4-ksu/sepolicy.rule` 以及 `hyperos4-ksu/module_scripts/{common.sh,post-fs-data.sh,service.sh}` 按 `nomount` 顶层 `product/`、`odm/` 目录打包成 KernelSU 模块即可。

完整的 `.so` 补丁偏移、模块目录结构、`nomount` 跨版本升级提示以及旧版 `6.7.000280.0`（`build_ksu_module.sh`）说明，请查看 **[`hyperos4-ksu/README.md`](hyperos4-ksu/README.md)**。

### 致谢
- **上游作者：** [`lolipuru`](https://github.com/lolipuru)（`Instantnoodlep`）— [`device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica)
- **Pudding 徕卡组件来源：** [`xiaomi-pudding/vendor_xiaomi_pudding`](https://gitlab.com/xiaomi-pudding/vendor_xiaomi_pudding)
