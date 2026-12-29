# Myron Leica Camera Port for HyperOS 4.0 (KernelSU + `nomount`)

[English](#english) | [中文](#中文)

---

<a id="english"></a>
## English

This directory contains the reproducible patches, SELinux rules, plain-text camera configs, and build script to port [`lolipuru/device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica) to **stock HyperOS 4.0 (Android 17)** on **Poco F8 Ultra (`myron`)** as a **KernelSU** module.

> **Note:** No proprietary Xiaomi APKs, OTA images, `.so` binaries, or signing keystores are distributed in this repository. Users supply their own locally extracted files to `./build_ksu_module.sh`.

### Verified Test Environment
- **Device:** Poco F8 Ultra (`myron`, EEA `25102PCBEG`)
- **ROM:** HyperOS 4.0 (`OS4.0.1.0.XPMEUXM` / Android 17)
- **Root / Mount:** KernelSU (`ksud 3.0.0`) + `nomount` metamodule
- **Verified Features:** Basic photo/video, Leica Authentic & Leica Vibrant (verified via EXIF `889f` and LUT/vignette pixel metrics), Leica filters & watermarks, Dolby Vision video, FastShot, 12.5M RAW, and **UltraRAW (URAW)** 16-bit lossless compressed CFA DNG output.

### Key HyperOS 4.0 Adaptation Findings

1. **Base APK must be `pudding OS4.0.2.0.XPCCNXM` (`MiuiCamera.apk` v6.7.000280.0)**
   - Upstream smali patches are generated against `pudding OS4.0.2.0.XPCCNXM` (`versionCode=670002800`, no `sharedUserId`), which matches `myron`'s stock camera version while keeping smali context aligned.
   - Use `apktool d -r` (skip resource decoding) because all curated HyperOS patches touch only smali files; preserving original `resources.arsc` avoids `aapt2` resource rebuild issues.
   - On macOS, `apktool d` **must** run on a case-sensitive filesystem (e.g. a temporary Case-sensitive APFS sparseimage) to avoid obfuscated smali class name collisions (such as `tq` vs `tq.1` or `D.smali` vs `d.smali`). `build_ksu_module.sh` handles this automatically.

2. **Curated 5 Smali Patches & Why `0015` / `0018` Must Be Skipped**
   - Applied: `0002`, `0012` (with hunk 1 of `smali_classes11/tq/f.smali` pre-stripped so it applies cleanly without AOSP patch `0004`), `0014`, `0016`, `0017`.
   - **Skipped AOSP-only patches:** `0001`, `0003`–`0011`, `0013`, and crucially **`0015` / `0018`**.
   - On stock HyperOS 4.0, native `libandroid_runtime.so` already implements `DngCreator.writeLossLessJpeg` (`DngCreator_nativeWriteLossLessJpeg`). Applying AOSP's `0018` `RawDngCompat` layer causes `origStripOffset=-1` and produces **0-byte UltraRAW `.dng` files** on HyperOS 4.0. Skipping `0015` and `0018` restores native `DngCreator` and produces valid 16-bit lossless CFA UltraRAW DNGs (~12.4 MB, 4096×3072).

3. **Binary Offset Patches (3 Shared Libraries)**
   - `libmialgoengine_custom.so` (branch at `0x2f218` following the `0x2f214` check, upstream commit `74bb8c9`): `21020254` → `1f2003d5` (`nop`) to unlock UltraRAW.
   - `libmicamera_adapter.so` (`0x96754`, upstream `android_device_xiaomi_myron` commit `bc660c2d`): force `getStylizationType()` to return `0` (`bti c; mov w0, #0; ret`), fixing high-ISO night color cast.
   - `com.xiaomi.plugin.mileicafilter.so` (`0xfbf8`, `0x1017c`, `0x101f4`): adjust `VideoFilterInterface` vtable offsets in `candyProcess` (`Reset` `+0x68→+0x78`, `setFilterScript` `+0x50→+0x58`, `Process` `+0x60→+0x68`) to match Android 17's `libMiPhotoFilter.so` ABI.

4. **SELinux Policy (`sepolicy.rule`) for Re-signed `MiuiCamera.apk`**
   - Because the re-signed APK runs in `priv_app_36` / `priv_app` rather than platform-signed domain, stock HyperOS blocks access to `hal_misys_vendor_service` and `cameramind_app`, triggering permission popups and LUT write failures (`MIVILutSaver: Failed to write test data`).
   - `sepolicy.rule` (verified with `ksud sepolicy check`) grants `priv_app_36` and `priv_app` `service_manager find` on `hal_misys_vendor_service`, bidirectional `binder { call transfer }` / `fd use` with `hal_misys_vendor_default`, and `unix_stream_socket connectto` to `cameramind_app`.

5. **KernelSU + `nomount` Top-Level Partition Layout & Contexts**
   - `nomount` (`nm module load`) mounts top-level partition directories (`product/`, `odm/`) directly rather than `system/product/` or `system/odm/`.
   - File SELinux contexts set in `customize.sh`:
     - `product/` → `u:object_r:system_file:s0`
     - `odm/lib64/` → `u:object_r:vendor_file:s0`
     - `odm/etc/` → `u:object_r:vendor_configs_file:s0`

### Quick Start

```bash
chmod +x ./build_ksu_module.sh

./build_ksu_module.sh \
  --apk ./inputs/MiuiCamera.apk \
  --libmialgoengine ./inputs/libmialgoengine_custom.so \
  --libmicamera-adapter ./inputs/libmicamera_adapter.so \
  --mileicafilter ./inputs/com.xiaomi.plugin.mileicafilter.so \
  --pudding-odm-dir ./inputs/pudding_odm \
  --out ./myron-leica-camera-hyperos4-ksu.zip
```

Install the generated ZIP in KernelSU Manager (or `ksud module install`) and reboot.

### Upgrading to Xiaomi 17 CN `MiuiCamera 6.7.000710.0` (`OS4.0.8.0.XPCCNXM`) & `FaceColor` Restoration

- **`FaceColor` ODM Pipeline (included in `configs/camera/`)**:
  - Added `enableFaceColor=1` to `camxoverridesettings.txt` and wired `FaceColorInstance0` (`com.xiaomi.plugin.facecolor`) into `satsnapshot.json` (`PortraitRepairInstance0 -> FaceColorInstance0 -> LDCInstance0` on `PortId 0`, leaving UltraHDR GainMap `PortId 1` intact) and `dualbokehsnapshot.json` (`PortraitRepairInstance0 -> FaceColorInstance0 -> CapbeautyInstance0`).
  - Hot A/B toggle without reboot: `setprop persist.vendor.camera.facecolor.enabled 0` (or `1`).
- **Automated `6.7.000710.0` Patcher (`patch_miuicamera_6.7.000710.py`)**:
  - Maps all 12 Leica / Master-lens (`28/35/50/75/135mm`) overrides onto `com.mi.device.Myron`, splitting patched `Myron` into `classes12.dex` so `classes4.dex` stays under the 65,535 `method_id` ceiling.
  - Patches `x6.e.o()` in `classes.dex` so Street mode (`mode=225`) automatically falls back from `roleId=65` (absent on `myron` HAL) to SAT `roleId=60` (`x6.e.w()`), fixing the Street mode crash.
  - Preserves original `STORED` DEX/SO entries, page-aligns with `zipalign -p 4`, and signs with v1+v2+v3 (`--v4-signing-enabled false`).
  - **Upgrade note (`nomount` + `package_cache`)**: When bumping `versionCode` under `nomount`, deleting `/data/system/package_cache/*/*MiuiCamera*` while `nomount` redirects `/product/priv-app/MiuiCamera/MiuiCamera.apk` can trigger a duplicate-dentry parse failure (`Split name null defined more than once`). Temporarily bind-mount the upgraded APK for one boot via `post-fs-data.sh` to regenerate `package_cache`, then move the APK back under `product/priv-app/MiuiCamera/` for `nomount` (which is immune to KernelSU app-UID `umount`).

```bash
python3 ./patch_miuicamera_6.7.000710.py \
  --input ./inputs/MiuiCamera_6.7.000710.0_cn.apk \
  --output ./MiuiCamera_6.7.000710.0_myron_signed.apk \
  --keystore /path/to/local.jks \
  --ks-pass android --key-alias leicaport
```

### Merged Hidden Feature Unlocks & Boot Toggles (v1.1.0)

Both the standalone Vector unlock hooks and `poco_camera_hidden_toggles` are now merged into this single KernelSU module (no separate camera unlock module required):

- **In `patch_miuicamera_6.7.000710.py` (smali patches)**:
  - **SuperMoon (`188`)**: overrides `Myron.z6()` → `true` (`classes12.dex`).
  - **Cinematic mode (`227`)**: overrides `Myron.D2()` → `true` (`classes12.dex`).
  - **ID Card capture (`182`)**: patches `Te.b.V0()` → `true` in-place (`classes4.dex`, bypasses global/EEA `Te.b.G()` gate).
  - **OCR text extraction**: patches `Te.b.n1()` → `true` in-place (`classes4.dex`; `Myron.J5()` is already `true`).
  - **Hidden Leica & CN check-in/tag watermarks**: adds `com.android.camera.compat.WmUnlock` and guards all 10 `LRg/{u..D};` `LimitationUtil` predicates in `classes5.dex` to keep IDs `2, 88–92, 104, 111` (Leica) and `9, 10, 11` (tag / 打卡水印). Matched by `.class` header, safe on case-insensitive APFS.
- **In `module_scripts/{common.sh,post-fs-data.sh,service.sh}`** (bundled by `build_ksu_module.sh`):
  - Sets `camera.lab.options=true` (Lab Options / 实验室选项) and `camera.feature.isSupportIdPhoto=true` (ID Photo / 证件照) via `resetprop` at `post-fs-data` and `boot_completed`.
  - Unpacks missing `assets/watermarks/leica/{2,88..92,104,111}/*` and `assets/watermarks/tag/*` directly from the installed `MiuiCamera.apk` into `/data/data/com.android.camera/files/watermarks/` on boot (with proper UID/GID, `700`/`600` modes, and `privapp_data_file` SELinux context — zero proprietary assets stored in the repo).
- **Explicitly excluded (verified broken or redundant on `myron`)**:
  - AI Composition (`168`) / Posture Guide (`libHawk.so` triggers version/device mismatch exit + CN cloud `avatar-ai.sec.miui.com`).
  - Video watermark (`com.xiaomi.plugin.watermarkV2.so` HAL lacks support; recordings never stamp).
  - Magic Clone (`185`) (`libfenshen_snpe.so` missing).
  - `camera.photo.manually.focus.enabled` (`Te.b.n0()` / `isEvFocusSeparated()` is already `true` on `myron`), `camera.debug.preview.10bit` (already `true`), `highDynamicColor.forceEnable`, and `ev.adjust.rect.enabled` (UI-less debug flags).

### Credits
- **Upstream author:** [`lolipuru`](https://github.com/lolipuru) (`Instantnoodlep`) — [`device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica)
- **Pudding vendor blobs:** [`xiaomi-pudding/vendor_xiaomi_pudding`](https://gitlab.com/xiaomi-pudding/vendor_xiaomi_pudding)

---

<a id="中文"></a>
## 中文

本目录整理了将 [`lolipuru/device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica) 适配到 **Poco F8 Ultra（`myron`）原生澎湃 OS 4.0（Android 17）** 的 **KernelSU** 模块方案，仅包含纯文本补丁、SELinux 规则、相机配置文件与自动化构建脚本。

> **声明：** 本仓库不分发任何小米原厂 APK、官方 OTA 包、专有 `.so` 二进制文件或签名密钥。请按下方说明在本地提取所需文件后运行 `./build_ksu_module.sh` 构建模块。

### 测试环境
- **设备：** Poco F8 Ultra（`myron`，EEA 版 `25102PCBEG`）
- **系统：** 澎湃 OS 4.0（`OS4.0.1.0.XPMEUXM` / Android 17）
- **Root / 挂载：** KernelSU（`ksud 3.0.0`）+ `nomount` 元模块
- **已验证功能：** 基础拍照/录像、徕卡经典与徕卡生动（经 EXIF `889f` 及像素亮度/对比度/暗角量化验证）、全套徕卡滤镜与水印、杜比视界视频、街拍（FastShot）、12.5M RAW 以及 **UltraRAW（URAW）** 16-bit 无损压缩 CFA DNG 全链路输出。

### 核心适配发现

1. **APK 必须基于 `pudding OS4.0.2.0.XPCCNXM`（`MiuiCamera.apk` v6.7.000280.0）**
   - 上游 smali 补丁基于 `pudding OS4.0.2.0.XPCCNXM`（`versionCode=670002800`，无 `sharedUserId`）生成，与 `myron` 原厂相机版本一致且可精准命中补丁上下文。
   - 反编译需使用 `apktool d -r`（不解包资源），筛选出的 5 个补丁仅修改 smali，保留原版 `resources.arsc` 可避免 `aapt2` 重编资源失败。
   - 在 macOS 上，由于默认 APFS 不区分大小写会导致混淆类名碰撞（如 `tq` 与 `tq.1`、`D.smali` 与 `d.smali`），必须在区分大小写的 APFS 镜像中执行 `apktool d` / 打补丁 / `apktool b`；`build_ksu_module.sh` 已自动处理创建、挂载与退出清理。

2. **筛选 5 个补丁，且必须跳过 `0015` 与 `0018`（修复 UltraRAW 0 字节问题）**
   - 保留补丁：`0002`、`0012`（已提前剔除 `smali_classes11/tq/f.smali` 第 1 个依赖 `0004` 的 hunk，可直接 `git apply` 零冲突应用）、`0014`、`0016`、`0017`。
   - **跳过 AOSP 专用补丁：** `0001`、`0003`–`0011`、`0013`，以及关键的 **`0015` / `0018`**。
   - 澎湃 OS 4.0 原生 `libandroid_runtime.so` 已内置 `DngCreator_nativeWriteLossLessJpeg`。若打入面向 AOSP 的 `0018`（`RawDngCompat`），会因 DNG 头布局差异触发 `origStripOffset=-1`，导致 UltraRAW 写入 **0 字节**。跳过 `0015`/`0018` 恢复原生 `DngCreator` 后，专业模式 URAW 可正常生成约 12.4 MB 的 `4096×3072` 16-bit 无损压缩 CFA DNG。

3. **3 个动态库的精确二进制偏移补丁**
   - `libmialgoengine_custom.so`（`0x2f214` 检查后的分支 `0x2f218`，来自上游 commit `74bb8c9`）：`21020254` → `1f2003d5`（`nop`），解锁 UltraRAW。
   - `libmicamera_adapter.so`（`0x96754`，来自 `android_device_xiaomi_myron` commit `bc660c2d`）：强制 `getStylizationType()` 返回 `0`（`bti c; mov w0, #0; ret`），修复高 ISO 夜景偏色。
   - `com.xiaomi.plugin.mileicafilter.so`（`0xfbf8`、`0x1017c`、`0x101f4`）：适配 Android 17 `libMiPhotoFilter.so` 的 `VideoFilterInterface` 虚表 ABI，修补 `candyProcess` 三处虚表调用（`Reset` `+0x68→+0x78`、`setFilterScript` `+0x50→+0x58`、`Process` `+0x60→+0x68`）。

4. **SELinux 规则（`sepolicy.rule`）**
   - 重签名后的 `MiuiCamera.apk` 运行在 `priv_app_36` / `priv_app` 域，会被拦截访问 `hal_misys_vendor_service` 与 `cameramind_app`，导致启动弹窗“权限受限，请联系研发”及 `MIVILutSaver` 写 LUT 失败。
   - `sepolicy.rule`（已通过 `ksud sepolicy check` 校验）为 `priv_app_36` / `priv_app` 放行 `hal_misys_vendor_service`（`service_manager find`）、与 `hal_misys_vendor_default` 的双向 `binder { call transfer }` / `fd use`，以及连接 `cameramind_app` 的 `unix_stream_socket`。

5. **KernelSU + `nomount` 顶层分区目录与上下文规范**
   - `nomount`（`nm module load`）直接识别模块顶层的 `product/`、`odm/` 分区目录，不应套在 `system/product/` 或 `system/odm/` 下。
   - `customize.sh` 中设置的 SELinux 上下文：
     - `product/` → `u:object_r:system_file:s0`
     - `odm/lib64/` → `u:object_r:vendor_file:s0`
     - `odm/etc/` → `u:object_r:vendor_configs_file:s0`

### 快速构建

```bash
chmod +x ./build_ksu_module.sh

./build_ksu_module.sh \
  --apk ./inputs/MiuiCamera.apk \
  --libmialgoengine ./inputs/libmialgoengine_custom.so \
  --libmicamera-adapter ./inputs/libmicamera_adapter.so \
  --mileicafilter ./inputs/com.xiaomi.plugin.mileicafilter.so \
  --pudding-odm-dir ./inputs/pudding_odm \
  --out ./myron-leica-camera-hyperos4-ksu.zip
```

脚本会自动完成动态库偏移修补、`apktool d -r` 反编译、应用 5 个补丁、`apktool b` 回编、`zipalign` 对齐、使用 `keytool` 现场生成一次性测试密钥并签名、打包 KernelSU 模块 ZIP 并自动清理临时镜像与密钥。将生成的 ZIP 刷入 KernelSU 后重启即可生效。

### 升级小米 17 CN 新版 `MiuiCamera 6.7.000710.0`（`OS4.0.8.0.XPCCNXM`）与 `FaceColor` 恢复

- **`FaceColor` 底层管线恢复（已同步至 `configs/camera/`）**：
  - 在 `camxoverridesettings.txt` 中开启 `enableFaceColor=1`，并在 `satsnapshot.json`（仅在 `PortId 0` 接入 `PortraitRepairInstance0 -> FaceColorInstance0 -> LDCInstance0`，保持 UltraHDR GainMap `PortId 1` 不变）与 `dualbokehsnapshot.json`（`PortraitRepairInstance0 -> FaceColorInstance0 -> CapbeautyInstance0`）中接入 `com.xiaomi.plugin.facecolor`。
  - 支持免重启热切换对比：`setprop persist.vendor.camera.facecolor.enabled 0`（或 `1`）。
- **新版 `6.7.000710.0` 一键移植脚本（`patch_miuicamera_6.7.000710.py`）**：
  - 将全部 12 处徕卡与大师镜头（`28/35/50/75/135mm`）配置覆写到 `com.mi.device.Myron`，并将修改后的 `Myron` 拆分至独立 `classes12.dex` 以避开 `classes4.dex` 的 65,535 方法数上限。
  - 修补 `classes.dex` 中的 `x6.e.o()`：当 `myron` HAL 缺失街拍专用 `roleId=65`（返回 `-1`）时自动回退至 SAT 逻辑镜头 `roleId=60`（`x6.e.w()`），彻底修复街拍模式（`mode=225`）闪退。
  - 保留原包 `STORED` 布局，执行 `zipalign -p 4` 页对齐并以 v1+v2+v3 签名（禁用 v4）。
  - **`nomount` 跨版本升级提示**：在 `nomount` 接管 `/product/priv-app/MiuiCamera/MiuiCamera.apk` 时若直接删除 `/data/system/package_cache/*/*MiuiCamera*`，会因重复目录项触发 PMS 报 `Split name null defined more than once`。升级大版本时可先通过 `post-fs-data.sh` 单次 `mount --bind` 启动以刷新 `package_cache`，再移回模块 `product/priv-app/MiuiCamera/` 由 `nomount` 接管（避免被 KernelSU 对应用 UID `umount`）。

```bash
python3 ./patch_miuicamera_6.7.000710.py \
  --input ./inputs/MiuiCamera_6.7.000710.0_cn.apk \
  --output ./MiuiCamera_6.7.000710.0_myron_signed.apk \
  --keystore /path/to/local.jks \
  --ks-pass android --key-alias leicaport
```

### 已合并的隐藏功能解锁与启动开关（v1.1.0）

原独立的 Vector 解锁模块与 `poco_camera_hidden_toggles` 已全部合并进本 KernelSU 模块，只需维护一个模块：

- **`patch_miuicamera_6.7.000710.py`（smali 补丁）**：
  - **超级月亮 (`188`)**：将 `Myron.z6()` 改为返回 `true`（`classes12.dex`）。
  - **电影模式 (`227`)**：新增 `Myron.D2()` 返回 `true`（`classes12.dex`）。
  - **拍身份证 (`182`)**：在 `classes4.dex` 中直接将 `Te.b.V0()` 改为 `true`（绕过非国行 `Te.b.G()` 限制，不增加方法数）。
  - **OCR 提取文字**：在 `classes4.dex` 中直接将 `Te.b.n1()` 改为 `true`（`Myron.J5()` 原生已为 `true`）。
  - **隐藏徕卡水印与打卡水印**：在 `classes5.dex` 新增 `com.android.camera.compat.WmUnlock`，并在 `LRg/{u..D};` 共 10 个 `LimitationUtil` 过滤器的 `invoke(Object)` 开头对 ID `2, 88–92, 104, 111`（徕卡）及 `9, 10, 11`（打卡水印）直接返回 `false`（按 `.class` 头匹配类名，兼容 macOS 不区分大小写文件系统）。
- **`module_scripts/{common.sh,post-fs-data.sh,service.sh}`**（由 `build_ksu_module.sh` 自动打包）：
  - 通过 `resetprop` 在 `post-fs-data` 与开机完成后设置 `camera.lab.options=true`（实验室选项）和 `camera.feature.isSupportIdPhoto=true`（证件照）。
  - 首次缺少水印资源时自动从已安装的 `MiuiCamera.apk` 解压 `assets/watermarks/leica/{2,88..92,104,111}/*` 与 `assets/watermarks/tag/*` 到 `/data/data/com.android.camera/files/watermarks/`，并自动匹配 UID/GID、`700`/`600` 权限及 `privapp_data_file` 上下文（仓库不存储任何闭源资源）。
- **已验证并刻意排除的项**：
  - AI 帮拍 (`168`) / 姿势引导构图（`libHawk.so` 触发版本与机型不匹配 3s 退出，且依赖国行 `avatar-ai.sec.miui.com`）。
  - 视频水印（底层 `com.xiaomi.plugin.watermarkV2.so` 不支持，成片无水印）。
  - 魔法分身 (`185`)（缺少 `libfenshen_snpe.so`）。
  - `camera.photo.manually.focus.enabled`（`myron` 上 `Te.b.n0()` / `isEvFocusSeparated()` 原生已为 `true`，属冗余）、`camera.debug.preview.10bit`（原生已为 `true`）、`highDynamicColor.forceEnable`、`ev.adjust.rect.enabled`（无 UI 的纯调试开关）。

### 致谢
- **上游作者：** [`lolipuru`](https://github.com/lolipuru)（`Instantnoodlep`）— [`device_xiaomi_myron-miuicamera-leica`](https://github.com/lolipuru/device_xiaomi_myron-miuicamera-leica)
- **Pudding 徕卡组件来源：** [`xiaomi-pudding/vendor_xiaomi_pudding`](https://gitlab.com/xiaomi-pudding/vendor_xiaomi_pudding)
