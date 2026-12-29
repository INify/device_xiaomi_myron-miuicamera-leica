#!/usr/bin/env bash
set -euo pipefail

# Build script for Myron Leica Camera KernelSU Module (HyperOS 4.0 / Android 17)
# Supports macOS (auto-creates/mounts a Case-sensitive APFS sparseimage) and Linux.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

APK_PATH=""
LIB_MIALGO=""
LIB_ADAPTER=""
LIB_LEICAFILTER=""
PUDDING_ODM_DIR=""
OUT_ZIP="./myron-leica-camera-hyperos4-ksu.zip"
WORK_DIR="./work_dir"
MODULE_VERSION="v1.1.0"
MODULE_VERSION_CODE="110"

usage() {
  cat <<'EOF'
Usage:
  ./build_ksu_module.sh \
    --apk <path/to/pudding_OS4.0.2.0_MiuiCamera.apk> \
    --libmialgoengine <path/to/libmialgoengine_custom.so> \
    --libmicamera-adapter <path/to/libmicamera_adapter.so> \
    --mileicafilter <path/to/com.xiaomi.plugin.mileicafilter.so> \
    [--pudding-odm-dir <path/to/vendor_xiaomi_pudding_odm_dir>] \
    [--out <./myron-leica-camera-hyperos4-ksu.zip>] \
    [--work-dir <./work_dir>]

Required inputs (must be extracted locally by the user):
  --apk                 MiuiCamera.apk from pudding OS4.0.2.0.XPCCNXM (v6.7.000280.0)
  --libmialgoengine     Stock /odm/lib64/libmialgoengine_custom.so from myron
  --libmicamera-adapter Stock /odm/lib64/libmicamera_adapter.so from myron
  --mileicafilter       com.xiaomi.plugin.mileicafilter.so from xiaomi-pudding/vendor_xiaomi_pudding

Optional inputs:
  --pudding-odm-dir     Directory containing the remaining pudding odm Leica blobs
                        (lib64/libFaceColor.so, lib64/camera/components/libmipurecolor.so,
                        lib64/camera/plugins/com.xiaomi.plugin.{extendbuffer,facecolor}.so,
                        etc/camera/{leica_filter_param.bin,aipurecolor_sim.dlc,mage_facecolor_cl.bin})
  --out                 Output KernelSU module ZIP path (default: ./myron-leica-camera-hyperos4-ksu.zip)
  --work-dir            Working directory for temporary build artifacts (default: ./work_dir)
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --apk) APK_PATH="$2"; shift 2 ;;
    --libmialgoengine) LIB_MIALGO="$2"; shift 2 ;;
    --libmicamera-adapter) LIB_ADAPTER="$2"; shift 2 ;;
    --mileicafilter) LIB_LEICAFILTER="$2"; shift 2 ;;
    --pudding-odm-dir) PUDDING_ODM_DIR="$2"; shift 2 ;;
    --out) OUT_ZIP="$2"; shift 2 ;;
    --work-dir) WORK_DIR="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage; exit 1 ;;
  esac
done

for req_var in APK_PATH LIB_MIALGO LIB_ADAPTER LIB_LEICAFILTER; do
  val="${!req_var}"
  if [[ -z "$val" || ! -f "$val" ]]; then
    echo "Error: missing or unreadable file for $req_var ('$val')" >&2
    usage
    exit 1
  fi
done

# Resolve required tools
find_build_tool() {
  local tool="$1"
  if command -v "$tool" >/dev/null 2>&1; then
    command -v "$tool"
    return 0
  fi
  local sdk_root="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
  if [[ -z "$sdk_root" && -d "$HOME/Library/Android/sdk" ]]; then
    sdk_root="$HOME/Library/Android/sdk"
  elif [[ -z "$sdk_root" && -d "$HOME/Android/Sdk" ]]; then
    sdk_root="$HOME/Android/Sdk"
  fi
  if [[ -n "$sdk_root" && -d "$sdk_root/build-tools" ]]; then
    local found
    found="$(find "$sdk_root/build-tools" -maxdepth 2 -name "$tool" -type f 2>/dev/null | sort -V | tail -n 1 || true)"
    if [[ -n "$found" ]]; then
      echo "$found"
      return 0
    fi
  fi
  return 1
}

for cmd in apktool git python3 keytool zip; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Error: required command '$cmd' not found in PATH." >&2
    exit 1
  fi
done

ZIPALIGN="$(find_build_tool zipalign || true)"
APKSIGNER="$(find_build_tool apksigner || true)"
if [[ -z "$ZIPALIGN" || -z "$APKSIGNER" ]]; then
  echo "Error: 'zipalign' and 'apksigner' (Android SDK build-tools) are required." >&2
  exit 1
fi

# Resolve paths to absolute before changing directories
abspath() {
  python3 -c 'import os, sys; print(os.path.abspath(sys.argv[1]))' "$1"
}

APK_PATH="$(abspath "$APK_PATH")"
LIB_MIALGO="$(abspath "$LIB_MIALGO")"
LIB_ADAPTER="$(abspath "$LIB_ADAPTER")"
LIB_LEICAFILTER="$(abspath "$LIB_LEICAFILTER")"
OUT_ZIP="$(abspath "$OUT_ZIP")"
WORK_DIR="$(abspath "$WORK_DIR")"
if [[ -n "$PUDDING_ODM_DIR" ]]; then
  PUDDING_ODM_DIR="$(abspath "$PUDDING_ODM_DIR")"
fi

mkdir -p "$WORK_DIR"
SPARSE_IMG=""
MOUNT_POINT=""

cleanup() {
  if [[ -n "$MOUNT_POINT" && -d "$MOUNT_POINT" ]]; then
    echo "[*] Detaching temporary case-sensitive disk image: $MOUNT_POINT"
    hdiutil detach "$MOUNT_POINT" -quiet 2>/dev/null || hdiutil detach "$MOUNT_POINT" -force -quiet 2>/dev/null || true
  fi
  if [[ -n "$SPARSE_IMG" && -e "$SPARSE_IMG" ]]; then
    rm -f "$SPARSE_IMG"
  fi
  if [[ -n "${EPHEMERAL_JKS:-}" && -f "${EPHEMERAL_JKS:-}" ]]; then
    rm -f "$EPHEMERAL_JKS"
  fi
}
trap cleanup EXIT

# Prepare case-sensitive working directory for apktool
OS_NAME="$(uname -s)"
if [[ "$OS_NAME" == "Darwin" ]]; then
  VOL_NAME="apkwork_$$"
  SPARSE_IMG="$WORK_DIR/${VOL_NAME}.sparseimage"
  MOUNT_POINT="/Volumes/${VOL_NAME}"
  echo "[*] macOS detected: creating temporary Case-sensitive APFS image at $SPARSE_IMG"
  hdiutil create -size 2g -type SPARSE -fs "Case-sensitive APFS" -volname "$VOL_NAME" "$SPARSE_IMG" >/dev/null
  hdiutil attach "$SPARSE_IMG" -mountpoint "$MOUNT_POINT" -nobrowse -quiet
  APK_WORK_DIR="$MOUNT_POINT/work_apk"
else
  APK_WORK_DIR="$WORK_DIR/work_apk"
  rm -rf "$APK_WORK_DIR"
fi

# 1. Binary offset patches for the 3 shared libraries
PATCHED_ODM_DIR="$WORK_DIR/patched_odm"
mkdir -p "$PATCHED_ODM_DIR/lib64/camera/plugins"
cp "$LIB_MIALGO" "$PATCHED_ODM_DIR/lib64/libmialgoengine_custom.so"
cp "$LIB_ADAPTER" "$PATCHED_ODM_DIR/lib64/libmicamera_adapter.so"
cp "$LIB_LEICAFILTER" "$PATCHED_ODM_DIR/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so"

echo "[*] Applying verified binary offset patches to shared libraries..."
python3 - "$PATCHED_ODM_DIR" <<'PY'
import os
import sys

base = sys.argv[1]

PATCHES = [
    (
        "lib64/libmialgoengine_custom.so",
        "UltraRAW unlock (branch after 0x2f214 check, upstream commit 74bb8c9)",
        [
            # 0x2f218: b.ne -> nop
            (0x2F218, bytes.fromhex("21020254"), bytes.fromhex("1f2003d5")),
        ],
    ),
    (
        "lib64/libmicamera_adapter.so",
        "Force getStylizationType() -> 0 (fix high-ISO night tint, commit bc660c2d)",
        [
            # 0x96754: paciasp; sub sp, sp, #0x70; stp x29, x30, [sp, #0x40]
            #       -> bti c; mov w0, #0; ret
            (
                0x96754,
                bytes.fromhex("3f2303d5ffc301d1fd7b04a9"),
                bytes.fromhex("5f2403d500008052c0035fd6"),
            ),
        ],
    ),
    (
        "lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so",
        "Android 17 libMiPhotoFilter.so VideoFilterInterface vtable ABI adaptation",
        [
            # 0xfbf8:  Reset           +0x68 -> +0x78
            (0x0FBF8, bytes.fromhex("083540f9"), bytes.fromhex("083d40f9")),
            # 0x1017c: setFilterScript +0x50 -> +0x58
            (0x1017C, bytes.fromhex("082940f9"), bytes.fromhex("082d40f9")),
            # 0x101f4: Process         +0x60 -> +0x68
            (0x101F4, bytes.fromhex("083140f9"), bytes.fromhex("083540f9")),
        ],
    ),
]

for rel_path, desc, hunks in PATCHES:
    full_path = os.path.join(base, rel_path)
    with open(full_path, "rb") as f:
        data = bytearray(f.read())
    for offset, expected, replacement in hunks:
        end = offset + len(expected)
        actual = bytes(data[offset:end])
        if actual == replacement:
            print(f"  [=] {rel_path} @ 0x{offset:x}: already patched")
            continue
        if actual != expected:
            raise RuntimeError(
                f"Byte mismatch in {rel_path} at 0x{offset:x}: "
                f"expected {expected.hex()}, got {actual.hex()}. "
                "Ensure you supplied the matching binary version."
            )
        data[offset:end] = replacement
        print(f"  [+] {rel_path} @ 0x{offset:x}: {expected.hex()} -> {replacement.hex()}")
    with open(full_path, "wb") as f:
        f.write(data)
    print(f"  [OK] {rel_path} ({desc})")
PY

# 2. Decompile MiuiCamera.apk without decoding resources (-r)
echo "[*] Decompiling MiuiCamera.apk with apktool d -r..."
apktool d -r -f "$APK_PATH" -o "$APK_WORK_DIR"

# 3. Apply the 5 curated HyperOS 4.0 smali patches
echo "[*] Applying 5 curated HyperOS 4.0 smali patches..."
PATCH_LIST=(
  "0002-Load-obfuscated-resources-sanely.patch"
  "0012-unlock-leica-filter-and-dolby-vision-for-myron.patch"
  "0014-don-t-blank-geocoded-for-user-outside-mainland.patch"
  "0016-advertise-fastshot-for-myron.patch"
  "0017-Use-HEVCProfileMain10HDR10Plus-for-HDR10-video.patch"
)
for patch_name in "${PATCH_LIST[@]}"; do
  patch_file="$SCRIPT_DIR/patches/$patch_name"
  echo "  [+] Applying $patch_name"
  git -C "$APK_WORK_DIR" apply --whitespace=nowarn "$patch_file"
done

# 4. Rebuild, align, and sign with an ephemeral one-time keystore
UNSIGNED_APK="$WORK_DIR/MiuiCamera-unsigned.apk"
ALIGNED_APK="$WORK_DIR/MiuiCamera-aligned.apk"
SIGNED_APK="$WORK_DIR/MiuiCamera.apk"
EPHEMERAL_JKS="$WORK_DIR/ephemeral_test_key_$$.jks"
KEY_PASS="leicaport_tmp_$$"

echo "[*] Rebuilding APK with apktool b..."
apktool b "$APK_WORK_DIR" -o "$UNSIGNED_APK"

echo "[*] Aligning APK with zipalign..."
"$ZIPALIGN" -f -p 4 "$UNSIGNED_APK" "$ALIGNED_APK"

echo "[*] Generating ephemeral one-time signing key via keytool..."
keytool -genkeypair -v \
  -keystore "$EPHEMERAL_JKS" \
  -storetype JKS \
  -storepass "$KEY_PASS" \
  -keypass "$KEY_PASS" \
  -alias leicaport \
  -keyalg RSA -keysize 2048 -validity 3650 \
  -dname "CN=LeicaPortLocal, OU=HyperOS4, O=LocalBuild, L=NA, ST=NA, C=XX" >/dev/null 2>&1

echo "[*] Signing APK with apksigner..."
"$APKSIGNER" sign \
  --ks "$EPHEMERAL_JKS" \
  --ks-key-alias leicaport \
  --ks-pass "pass:$KEY_PASS" \
  --key-pass "pass:$KEY_PASS" \
  --out "$SIGNED_APK" \
  "$ALIGNED_APK"

"$APKSIGNER" verify "$SIGNED_APK"

# 5. Stage KernelSU module using nomount top-level partition layout (product/, odm/)
MOD_STAGE="$WORK_DIR/ksu_module"
rm -rf "$MOD_STAGE"
mkdir -p \
  "$MOD_STAGE/META-INF/com/google/android" \
  "$MOD_STAGE/product/priv-app/MiuiCamera" \
  "$MOD_STAGE/odm/lib64/camera/plugins" \
  "$MOD_STAGE/odm/lib64/camera/components" \
  "$MOD_STAGE/odm/etc/camera/xiaomi"

cp "$SIGNED_APK" "$MOD_STAGE/product/priv-app/MiuiCamera/MiuiCamera.apk"
cp "$PATCHED_ODM_DIR/lib64/libmialgoengine_custom.so" "$MOD_STAGE/odm/lib64/"
cp "$PATCHED_ODM_DIR/lib64/libmicamera_adapter.so" "$MOD_STAGE/odm/lib64/"
cp "$PATCHED_ODM_DIR/lib64/camera/plugins/com.xiaomi.plugin.mileicafilter.so" "$MOD_STAGE/odm/lib64/camera/plugins/"

# Copy plain-text camera configs
cp "$SCRIPT_DIR/configs/camera/camxoverridesettings.txt" "$MOD_STAGE/odm/etc/camera/"
cp "$SCRIPT_DIR/configs/camera/xiaomi/"*.json "$MOD_STAGE/odm/etc/camera/xiaomi/"

# Copy optional remaining pudding odm Leica plugins/models if supplied
if [[ -n "$PUDDING_ODM_DIR" ]]; then
  echo "[*] Bundling additional pudding odm blobs from $PUDDING_ODM_DIR..."
  for rel in \
    "lib64/libFaceColor.so" \
    "lib64/camera/components/libmipurecolor.so" \
    "lib64/camera/plugins/com.xiaomi.plugin.extendbuffer.so" \
    "lib64/camera/plugins/com.xiaomi.plugin.facecolor.so" \
    "etc/camera/leica_filter_param.bin" \
    "etc/camera/aipurecolor_sim.dlc" \
    "etc/camera/mage_facecolor_cl.bin"
  do
    if [[ -f "$PUDDING_ODM_DIR/$rel" ]]; then
      mkdir -p "$MOD_STAGE/odm/$(dirname "$rel")"
      cp "$PUDDING_ODM_DIR/$rel" "$MOD_STAGE/odm/$rel"
    else
      echo "  [!] Warning: optional blob not found: $PUDDING_ODM_DIR/$rel"
    fi
  done
fi

# Copy SELinux policy rules
cp "$SCRIPT_DIR/sepolicy.rule" "$MOD_STAGE/sepolicy.rule"

# Copy merged hidden-feature toggle & watermark extraction scripts
for script_name in common.sh post-fs-data.sh service.sh; do
  cp "$SCRIPT_DIR/module_scripts/$script_name" "$MOD_STAGE/$script_name"
  chmod 0755 "$MOD_STAGE/$script_name"
done

# Module metadata & installer scripts
cat > "$MOD_STAGE/module.prop" <<EOF
id=myron_leica_camera
name=Myron Leica Camera Port (HyperOS 4.0)
version=${MODULE_VERSION}
versionCode=${MODULE_VERSION_CODE}
author=lolipuru / HyperOS4-KSU-port
description=Leica camera port for Poco F8 Ultra (myron) on HyperOS 4.0 (patched MiuiCamera + hidden modes/watermarks/lab/ID photo toggles + odm libs/configs + SELinux rules)
EOF

cat > "$MOD_STAGE/customize.sh" <<'EOF'
ui_print "- Installing Myron Leica Camera Port for HyperOS 4.0"
set_perm_recursive "$MODPATH/product" 0 0 0755 0644 u:object_r:system_file:s0
set_perm_recursive "$MODPATH/odm/lib64" 0 0 0755 0644 u:object_r:vendor_file:s0
set_perm_recursive "$MODPATH/odm/etc" 0 0 0755 0644 u:object_r:vendor_configs_file:s0
for s in common.sh post-fs-data.sh service.sh; do
  [ -f "$MODPATH/$s" ] && set_perm "$MODPATH/$s" 0 0 0755
done
ui_print "- Clearing package_cache and MiuiCamera dalvik-cache"
rm -rf /data/system/package_cache/* 2>/dev/null || true
rm -rf /data/dalvik-cache/arm64/*MiuiCamera* 2>/dev/null || true
EOF

cat > "$MOD_STAGE/META-INF/com/google/android/update-binary" <<'EOF'
#!/sbin/sh
umask 022
ui_print() { echo "$1"; }
require_new_magisk() {
  ui_print "*******************************"
  ui_print " Please install Magisk v20.4+ or KernelSU! "
  ui_print "*******************************"
  exit 1
}
OUTFD=$2
ZIPFILE=$3
mount /data 2>/dev/null
[ -f /data/adb/magisk/util_functions.sh ] || require_new_magisk
. /data/adb/magisk/util_functions.sh
install_module
exit 0
EOF
chmod +x "$MOD_STAGE/META-INF/com/google/android/update-binary"

printf '#MAGISK\n' > "$MOD_STAGE/META-INF/com/google/android/updater-script"

# 6. Pack final KernelSU module ZIP
echo "[*] Packing KernelSU module ZIP: $OUT_ZIP"
rm -f "$OUT_ZIP"
(cd "$MOD_STAGE" && zip -r -q "$OUT_ZIP" .)

echo "[✓] Done! KernelSU module built at: $OUT_ZIP"
