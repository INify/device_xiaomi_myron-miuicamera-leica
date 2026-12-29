# Myron Leica Camera Port for HyperOS 4.0 (KernelSU + `nomount`)

[English](#english) | [中文](#中文)

---

<a id="english"></a>
## English

Reproducible patches, CamX configs, SELinux rules, and boot scripts for running Xiaomi 17 (`pudding`) Leica `MiuiCamera` on **Poco F8 Ultra (`myron`)** running **stock HyperOS 4.0 (Android 17)** as a **single KernelSU + `nomount` module** (`myron_leica_camera` **v1.1.0**).

> **Note:** No proprietary Xiaomi APKs, OTA images, `.so` binaries, or signing keystores are distributed in this repository. Supply your own locally extracted files when building.

### Verified Environment & Current Base
- **Device:** Poco F8 Ultra (`myron`, EEA `25102PCBEG`)
- **Host ROM:** HyperOS 4.0 (`OS4.0.1.0.XPMEUXM` / Android 17)
- **Recommended Base APK:** Xiaomi 17 (`pudding`) CN **`OS4.0.8.0.XPCCNXM` — `MiuiCamera.apk` v6.7.000710.0** (`versionCode=670007100`)
- **Root / Mount:** KernelSU (`ksud 3.0.0`) + `nomount` metamodule

### Repository Contents

```text
hyperos4-ksu/
├── patch_miuicamera_6.7.000710.py   # Current v1.1.0 APK patcher (6.7.000710.0)
├── module_scripts/                  # Merged boot toggles & watermark extractor
│   ├── common.sh                    # resetprop helpers + ensure_extra_watermarks()
│   ├── post-fs-data.sh              # Early prop apply
│   └── service.sh                   # Re-apply props + wait for FBE unlock (60s) + unpack watermarks
├── configs/camera/                  # Plain-text CamX configs with FaceColor enabled
├── sepolicy.rule                    # SELinux grants for re-signed MiuiCamera
├── build_ksu_module.sh              # Legacy 6.7.000280.0 full ZIP builder (now also bundles module_scripts/)
└── patches/                         # Legacy 6.7.000280.0 smali patches (0002, 0012, 0014, 0016, 0017)
```

### Feature Matrix (`v1.1.0` on `6.7.000710.0`)

| Feature | Status | Implementation |
| :--- | :--- | :--- |
| **Leica Authentic / Vibrant, filters, Master lenses (`28/35/50/75/135mm`)** | Verified | 12 overrides on `com.mi.device.Myron`, split into `classes12.dex` (avoids `classes4.dex` 65,535 method ceiling) |
| **Dolby Vision, FastShot, 12.5M RAW, UltraRAW (16-bit lossless DNG)** | Verified | Base APK + 3 `.so` binary patches |
| **Street mode (`225`) crash fix** | Verified | `classes.dex` `x6.e.o()`: falls back from missing `roleId=65` to SAT `roleId=60` (`x6.e.w()`) |
| **`FaceColor` pipeline** | Verified | `configs/camera/`: `enableFaceColor=1` + `FaceColorInstance0` in `satsnapshot.json` (`PortId 0`, GainMap `PortId 1` untouched) and `dualbokehsnapshot.json` |
| **SuperMoon (`188`)** | Verified | `classes12.dex`: `Myron.z6()` → `true` |
| **Cinematic mode (`227`)** | Verified | `classes12.dex`: `Myron.D2()` → `true` |
| **ID Card capture (`182`)** | Verified | `classes4.dex`: `Te.b.V0()` → `true` in-place (bypasses global/EEA `Te.b.G()` gate, 0 new methods) |
| **OCR text extraction** | Verified | `classes4.dex`: `Te.b.n1()` → `true` in-place (`Myron.J5()` is already `true`) |
| **Hidden Leica (`2, 88–92, 104, 111`) & CN check-in/tag (`9, 10, 11`) watermarks** | Verified | `classes5.dex`: adds `com.android.camera.compat.WmUnlock` + guards all 10 `LRg/{u..D};` `LimitationUtil` predicates (matched by `.class` header, safe on case-insensitive APFS) |
| **Watermark asset unpacking** | Verified | `service.sh` extracts missing `leica/{2,88..92,104,111}` and `tag/*` directly from installed `MiuiCamera.apk` after FBE unlock (`UID:GID` matched, `700`/`600`, `privapp_data_file`) |
| **Lab Options & ID Photo** | Verified | `common.sh`: `camera.lab.options=true`, `camera.feature.isSupportIdPhoto=true` |
| AI Composition (`168`) / Posture Guide | Excluded | `libHawk.so` triggers version/device mismatch exit + requires CN `avatar-ai.sec.miui.com` |
| Video watermark | Excluded | `com.xiaomi.plugin.watermarkV2.so` HAL lacks support; recordings never stamp |
| Magic Clone (`185`) | Excluded | `libfenshen_snpe.so` missing |
| `camera.photo.manually.focus.enabled` / `camera.debug.preview.10bit` / `highDynamicColor.forceEnable` / `ev.adjust.rect.enabled` | Excluded | Redundant (`isEvFocusSeparated()` and 10-bit preview already `true` on `myron`) or UI-less debug flags |

### Quick Start (`6.7.000710.0` — Recommended)

1. **Patch and sign `MiuiCamera.apk`:**
   ```bash
   python3 ./patch_miuicamera_6.7.000710.py \
     --input ./inputs/MiuiCamera_6.7.000710.0_cn.apk \
     --output ./MiuiCamera_6.7.000710.0_myron_signed.apk \
     --keystore /path/to/local.jks \
     --ks-pass android --key-alias leicaport
   ```
   The script preserves original `STORED`/`DEFLATED` layouts, page-aligns with `zipalign -p 4`, and signs with v1+v2+v3 (`--v4-signing-enabled false`). Reuse the same keystore when updating in place to avoid signature mismatches.

2. **Apply the 3 `.so` binary patches:**
   - `libmialgoengine_custom.so` (from `myron` `/odm/lib64/`, offset `0x2f218`): `21020254` → `1f2003d5` (`nop`) — unlocks UltraRAW.
   - `libmicamera_adapter.so` (from `myron` `/odm/lib64/`, offset `0x96754`): force `getStylizationType()` to return `0` (`bti c; mov w0, #0; ret`) — fixes high-ISO night color cast.
   - `com.xiaomi.plugin.mileicafilter.so` (from `pudding`, offsets `0xfbf8`, `0x1017c`, `0x101f4`): adjust `VideoFilterInterface` vtable offsets in `candyProcess` (`Reset +0x68→+0x78`, `setFilterScript +0x50→+0x58`, `Process +0x60→+0x68`) for Android 17 `libMiPhotoFilter.so` ABI.

3. **Assemble the KernelSU + `nomount` module layout:**
   Place files at the **top level** of the module directory (not under `system/`):
   - `product/priv-app/MiuiCamera/MiuiCamera.apk` → `u:object_r:system_file:s0`
   - `odm/lib64/` (patched `.so` + pudding `libFaceColor.so`, `libmipurecolor.so`, `com.xiaomi.plugin.{extendbuffer,facecolor}.so`) → `u:object_r:vendor_file:s0`
   - `odm/etc/camera/` (`configs/camera/*` + pudding `leica_filter_param.bin`, `aipurecolor_sim.dlc`, `mage_facecolor_cl.bin`) → `u:object_r:vendor_configs_file:s0`
   - `sepolicy.rule` — grants `priv_app_36` / `priv_app` access to `hal_misys_vendor_service`, bidirectional binder/fd with `hal_misys_vendor_default`, and `unix_stream_socket connectto` to `cameramind_app`.
   - `common.sh`, `post-fs-data.sh`, `service.sh` from `./module_scripts/` (`chmod 0755`).

4. **Hot-toggle `FaceColor` (no reboot):**
   ```bash
   setprop persist.vendor.camera.facecolor.enabled 0   # or 1
   ```

### Upgrade & Troubleshooting Notes
- **`nomount` + `package_cache` on `versionCode` bumps:** Deleting `/data/system/package_cache/*/*MiuiCamera*` while `nomount` redirects `/product/priv-app/MiuiCamera/MiuiCamera.apk` can trigger `Split name null defined more than once`. For a major version bump, bind-mount the APK for one boot via `post-fs-data.sh` to refresh `package_cache`, then move it back under `product/priv-app/MiuiCamera/` for `nomount` (immune to KernelSU app-UID `umount`).
- **Same-version APK updates (`6.7.000710.0 → 6.7.000710.0`):** Overwrite the APK file in place (`cp`, keeping its inode for `nomount`), remove `/data/dalvik-cache/arm64/product@priv-app@MiuiCamera@MiuiCamera.apk@*`, and restart Camera.
- **Cold-boot watermark extraction:** `service.sh` waits up to 60s after `sys.boot_completed=1` for `/data/data/com.android.camera` (FBE unlock) before unpacking missing watermark assets. Check `$MODDIR/last.log` if anything is skipped.
- **OCR icon visibility:** The first-use bubble only shows once (`pref_need_ocr_first_use_bubble`). The viewfinder pauses OCR detection while popups or top menus are open (`MCAM_OCRMutex`).

### Legacy `6.7.000280.0` (`OS4.0.2.0.XPCCNXM`) Build Script

`./build_ksu_module.sh` automates building a full ZIP against **`pudding OS4.0.2.0.XPCCNXM` (`MiuiCamera.apk` v6.7.000280.0)** using the 5 curated smali patches (`0002`, `0012` stripped of hunk 1, `0014`, `0016`, `0017`) and now also bundles `./module_scripts/`. It auto-creates a case-sensitive APFS sparseimage on macOS to prevent obfuscated class collisions.

- **Important:** Patches `0015` / `0018` (`RawDngCompat`) are intentionally skipped on HyperOS 4.0 because stock `libandroid_runtime.so` already implements `DngCreator_nativeWriteLossLessJpeg`; applying `0018` produces **0-byte UltraRAW `.dng` files**.

```bash
chmod +x ./build_ksu_module.sh
./build_ksu_module.sh \
  --apk ./inputs/MiuiCamera_6.7.000280.0_pudding.apk \
  --libmialgoengine ./inputs/libmialgoengine_custom.so \
  --libmicamera-adapter ./inputs/libmicamera_adapter.so \
  --mileicafilter ./inputs/com.xiaomi.plugin.mileicafilter.so \
  --pudding-odm-dir ./inputs/pudding_odm \
  --out ./myron-leica-camera-hyperos4-ksu.zip
```

### Credits
- **Upstream author:** [`lolipuru`](https://github.com/lolipuru) (`Instantnoodlep`) — [`device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica)
- **Pudding vendor blobs:** [`xiaomi-pudding/vendor_xiaomi_pudding`](https://gitlab.com/xiaomi-pudding/vendor_xiaomi_pudding)

---

<a id="中文"></a>
## 中文

本目录包含将小米 17（`pudding`）徕卡 `MiuiCamera` 移植到 **Poco F8 Ultra（`myron`）原生澎湃 OS 4.0（Android 17）** 的全部纯文本补丁、CamX 配置、SELinux 规则与启动脚本，最终打包为**单一 KernelSU + `nomount` 模块**（`myron_leica_camera` **v1.1.0**）。

> **声明：** 本仓库不分发任何小米原厂 APK、官方 OTA 包、专有 `.so` 二进制文件或签名密钥，请在本地提取所需文件后构建。

### 验证环境与当前底包
- **设备：** Poco F8 Ultra（`myron`，EEA 版 `25102PCBEG`）
- **宿主系统：** 澎湃 OS 4.0（`OS4.0.1.0.XPMEUXM` / Android 17）
- **推荐底包：** 小米 17（`pudding`）CN **`OS4.0.8.0.XPCCNXM` — `MiuiCamera.apk` v6.7.000710.0**（`versionCode=670007100`）
- **Root / 挂载：** KernelSU（`ksud 3.0.0`）+ `nomount` 元模块

### 目录结构

```text
hyperos4-ksu/
├── patch_miuicamera_6.7.000710.py   # 当前 v1.1.0 一键 APK 补丁脚本（6.7.000710.0）
├── module_scripts/                  # 合并后的启动开关与水印自动解压脚本
│   ├── common.sh                    # resetprop 封装 + ensure_extra_watermarks()
│   ├── post-fs-data.sh              # 启动早期写入 prop
│   └── service.sh                   # 开机重申 prop + 等待 FBE 解锁（最长 60s）+ 解压水印
├── configs/camera/                  # 已开启 FaceColor 的 CamX 明文配置
├── sepolicy.rule                    # 重签名 MiuiCamera 所需 SELinux 放行规则
├── build_ksu_module.sh              # 旧版 6.7.000280.0 全量 ZIP 构建脚本（已同步打包 module_scripts/）
└── patches/                         # 旧版 6.7.000280.0 的 5 个 smali 补丁（0002/0012/0014/0016/0017）
```

### 功能清单（`v1.1.0` / `6.7.000710.0`）

| 功能 | 状态 | 实现方式 |
| :--- | :--- | :--- |
| **徕卡经典/生动、全套滤镜、大师镜头（`28/35/50/75/135mm`）** | 已验证 | 在 `com.mi.device.Myron` 覆写 12 处方法，并拆分至 `classes12.dex`（避开 `classes4.dex` 65,535 方法数上限） |
| **杜比视界、街拍、12.5M RAW、UltraRAW（16-bit 无损 DNG）** | 已验证 | 底包 + 3 个 `.so` 二进制偏移补丁 |
| **街拍模式（`225`）闪退修复** | 已验证 | `classes.dex` 修补 `x6.e.o()`：缺失 `roleId=65` 时自动回退至 SAT `roleId=60`（`x6.e.w()`） |
| **`FaceColor` 管线** | 已验证 | `configs/camera/`：开启 `enableFaceColor=1`，在 `satsnapshot.json`（仅 `PortId 0`，保持 UltraHDR GainMap `PortId 1` 不变）与 `dualbokehsnapshot.json` 接入 `FaceColorInstance0` |
| **超级月亮（`188`）** | 已验证 | `classes12.dex`：`Myron.z6()` → `true` |
| **电影模式（`227`）** | 已验证 | `classes12.dex`：`Myron.D2()` → `true` |
| **拍身份证（`182`）** | 已验证 | `classes4.dex`：原地修补 `Te.b.V0()` → `true`（绕过非国行 `Te.b.G()`，不增加方法数） |
| **OCR 提取文字** | 已验证 | `classes4.dex`：原地修补 `Te.b.n1()` → `true`（`Myron.J5()` 原生已为 `true`） |
| **隐藏徕卡水印（`2, 88–92, 104, 111`）+ 打卡水印（`9, 10, 11`）** | 已验证 | `classes5.dex`：新增 `com.android.camera.compat.WmUnlock` 并保护 `LRg/{u..D};` 共 10 个过滤器（按 `.class` 头匹配，兼容 macOS 不区分大小写文件系统） |
| **水印资源自动释放** | 已验证 | `service.sh` 在 FBE 解锁后自动从已安装的 `MiuiCamera.apk` 解压缺失的 `leica`/`tag` 资源（自动匹配 UID/GID、`700`/`600`、`privapp_data_file`） |
| **实验室选项、证件照** | 已验证 | `common.sh`：`camera.lab.options=true`、`camera.feature.isSupportIdPhoto=true` |
| AI 帮拍（`168`）/ 姿势引导构图 | 已排除 | `libHawk.so` 触发版本与机型不匹配 3s 退出，且依赖国行云端 `avatar-ai.sec.miui.com` |
| 视频水印 | 已排除 | `com.xiaomi.plugin.watermarkV2.so` HAL 不支持，成片无水印 |
| 魔法分身（`185`） | 已排除 | 缺少 `libfenshen_snpe.so` |
| `camera.photo.manually.focus.enabled` / `camera.debug.preview.10bit` / `highDynamicColor.forceEnable` / `ev.adjust.rect.enabled` | 已排除 | 冗余（`myron` 原生 `isEvFocusSeparated()` 与 10bit 预览已为 `true`）或无 UI 的纯调试开关 |

### 快速构建（`6.7.000710.0` — 推荐）

1. **修补并签名 `MiuiCamera.apk`：**
   ```bash
   python3 ./patch_miuicamera_6.7.000710.py \
     --input ./inputs/MiuiCamera_6.7.000710.0_cn.apk \
     --output ./MiuiCamera_6.7.000710.0_myron_signed.apk \
     --keystore /path/to/local.jks \
     --ks-pass android --key-alias leicaport
   ```
   脚本保留原包 `STORED`/`DEFLATED` 布局，执行 `zipalign -p 4` 页对齐并用 v1+v2+v3 签名（禁用 v4）。原地更新时请复用同一份 keystore。

2. **应用 3 个 `.so` 二进制偏移补丁：**
   - `libmialgoengine_custom.so`（来自 `myron` `/odm/lib64/`，偏移 `0x2f218`）：`21020254` → `1f2003d5`（`nop`），解锁 UltraRAW。
   - `libmicamera_adapter.so`（来自 `myron` `/odm/lib64/`，偏移 `0x96754`）：强制 `getStylizationType()` 返回 `0`（`bti c; mov w0, #0; ret`），修复高 ISO 夜景偏色。
   - `com.xiaomi.plugin.mileicafilter.so`（来自 `pudding`，偏移 `0xfbf8`、`0x1017c`、`0x101f4`）：适配 Android 17 `libMiPhotoFilter.so` 虚表 ABI（`Reset +0x68→+0x78`、`setFilterScript +0x50→+0x58`、`Process +0x60→+0x68`）。

3. **按 `nomount` 顶层分区目录组装模块（不要套在 `system/` 下）：**
   - `product/priv-app/MiuiCamera/MiuiCamera.apk` → `u:object_r:system_file:s0`
   - `odm/lib64/`（修补后的 `.so` + `pudding` 的 `libFaceColor.so`、`libmipurecolor.so`、`com.xiaomi.plugin.{extendbuffer,facecolor}.so`）→ `u:object_r:vendor_file:s0`
   - `odm/etc/camera/`（`configs/camera/*` + `pudding` 的 `leica_filter_param.bin`、`aipurecolor_sim.dlc`、`mage_facecolor_cl.bin`）→ `u:object_r:vendor_configs_file:s0`
   - `sepolicy.rule`：为重签名后的 `priv_app_36` / `priv_app` 放行 `hal_misys_vendor_service`、与 `hal_misys_vendor_default` 的双向 binder/fd 及 `cameramind_app` socket。
   - `./module_scripts/` 下的 `common.sh`、`post-fs-data.sh`、`service.sh`（`chmod 0755`）。

4. **免重启热切换 `FaceColor`：**
   ```bash
   setprop persist.vendor.camera.facecolor.enabled 0   # 或 1
   ```

### 升级与排障提示
- **跨 `versionCode` 升级（`nomount` + `package_cache`）：** 在 `nomount` 接管路径时直接删除 `/data/system/package_cache/*/*MiuiCamera*` 可能触发 `Split name null defined more than once`。大版本升级可先通过 `post-fs-data.sh` 单次 `mount --bind` 刷新 `package_cache`，再移回 `product/priv-app/MiuiCamera/` 由 `nomount` 接管（不受 KernelSU 应用 UID `umount` 影响）。
- **同版本原地更新（`6.7.000710.0 → 6.7.000710.0`）：** 用 `cp` 原地覆盖 APK（保持 inode 兼容 `nomount`），删除 `/data/dalvik-cache/arm64/product@priv-app@MiuiCamera@MiuiCamera.apk@*` 后重启相机。
- **冷启动水印解压：** `service.sh` 在 `sys.boot_completed=1` 后最多等待 60s 直到 `/data/data/com.android.camera` 就绪（FBE 解锁），再解压缺失水印；可查看 `$MODDIR/last.log` 确认结果。
- **OCR 图标提示：** 首次提示气泡只弹一次（`pref_need_ocr_first_use_bubble`）；打开菜单/更多模式弹窗时 `MCAM_OCRMutex` 会暂停检测，关闭后对准清晰文字即可恢复。

### 旧版 `6.7.000280.0`（`OS4.0.2.0.XPCCNXM`）构建脚本

`./build_ksu_module.sh` 用于基于 **`pudding OS4.0.2.0.XPCCNXM`（`MiuiCamera.apk` v6.7.000280.0）** 和 5 个精选 smali 补丁（`0002`、剔除 hunk 1 的 `0012`、`0014`、`0016`、`0017`）自动打包 ZIP，现已同步内置 `./module_scripts/`。在 macOS 上会自动创建并清理区分大小写的 APFS 镜像。

- **注意：** 澎湃 OS 4.0 原生 `libandroid_runtime.so` 已内置 `DngCreator_nativeWriteLossLessJpeg`，必须跳过 AOSP 补丁 `0015` / `0018`（`RawDngCompat`），否则 UltraRAW 会写入 **0 字节 `.dng`**。

```bash
chmod +x ./build_ksu_module.sh
./build_ksu_module.sh \
  --apk ./inputs/MiuiCamera_6.7.000280.0_pudding.apk \
  --libmialgoengine ./inputs/libmialgoengine_custom.so \
  --libmicamera-adapter ./inputs/libmicamera_adapter.so \
  --mileicafilter ./inputs/com.xiaomi.plugin.mileicafilter.so \
  --pudding-odm-dir ./inputs/pudding_odm \
  --out ./myron-leica-camera-hyperos4-ksu.zip
```

### 致谢
- **上游作者：** [`lolipuru`](https://github.com/lolipuru)（`Instantnoodlep`）— [`device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica)
- **Pudding 徕卡组件来源：** [`xiaomi-pudding/vendor_xiaomi_pudding`](https://gitlab.com/xiaomi-pudding/vendor_xiaomi_pudding)
