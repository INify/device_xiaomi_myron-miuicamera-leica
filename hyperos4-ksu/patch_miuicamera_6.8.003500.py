#!/usr/bin/env python3
"""
Reproducible Xiaomi 18 Pro Max (madrid) MiuiCamera 6.8.003500.6 port patcher
for POCO F8 Ultra (myron) on stock HyperOS 4.0 (Android 17).

This repository does NOT distribute any Xiaomi APK, DEX, asset, or signing key.
Supply your own official MiuiCamera.apk extracted from:
  madrid OS4.0.100.5.XEOCNXM (versionName=6.8.003500.6, versionCode=680035006)
  Expected SHA-256: 119304de7ef2532c6973187594a1fe3f6b8d7f86d1e8df27c27fb7db48736b8d

What this script patches (minimal apktool usage only for WmUnlock in classes.dex;
class lookups match `.class` headers so it stays safe on case-insensitive filesystems):
1. classes.dex:
   - Lv6/e;.m()I at 0x6e94fc: changes hardcoded roleId 65 (absent on myron HAL) -> 60
     (SAT logical camera id 5), fixing Street mode (225) openCamera(-1) crash.
   - PixelModule.onCaptureStart at 0x44f25c..0x44f29c: removes no-op Pe.b.L1() call
     and inserts `if-eqz` null check before mPixelManager.b(), preventing FC when
     myron HAL lacks `ultraPixelCaptureDuration`.
   - Adds com.android.camera.compat.WmUnlock.isUnlocked(com.xiaomi.cam.watermark.a)
     and guards all 10 LimitationUtil predicates (LGg/{t,u,v,w,x,y,z,A,B,C};.invoke)
     to keep the 11 hidden Leica (2, 88-92, 104, 111) and CN tag (9, 10, 11) watermarks.
   - Recomputes DEX SHA-1 signature and Adler32 checksum.
2. classes3.dex:
   - Clears ACC_FINAL on the obfuscated madrid base device class and 13 virtual methods
     (X0, Y0, d1, J0, d, Z0, Q0, k5, v, o3, d3, U3, w1) so com.mi.device.Myron can override them.
   - Patches A9/n;.a()Z at 0x1dd158 from `return true` to `return false` to hide the
     hardware-only Master Zoom Ring (`大师变焦环`) setting and search entry under LCC UI.
   - Patches Pe/b;.b1()Z at 0x29cc4c (ID Card mode 182) and Pe/b;.x1()Z at 0x29cf58 (OCR)
     to bypass the global/EEA `Pe.b.K()` gate (`return true` + nop padding).
   - Recomputes DEX SHA-1 signature and Adler32 checksum.
3. classes11.dex (newly compiled with javac + d8):
   - Compiles com.mi.device.Myron (extends the unfinaled madrid base class via JVM
     constant-pool patch) and com.mi.device.Myron_gl with myron zoom arrays, Master lens
     presets (28/35/50/75/135mm), ultra_tele config, shutter-speed ranges, device branding,
     U3()->true (SuperMoon 188), w1()->true (Cinematic 227), o3()->false (removes
     incompatible 200MP mode 175 entry while keeping 163 50MP), and d3()->false (removes
     unsupported Leica Essential `徕卡一瞬` mode 256 and its setting entries/mentions).
4. Repacks preserving original STORED/DEFLATED entry layout, strips old META-INF signatures,
   runs `zipalign -p -f 4`, signs with v1+v2+v3 (`--v4-signing-enabled false`), and verifies.

Requirements:
  - Python 3.8+
  - JDK (javac)
  - apktool (for adding WmUnlock and guarding LimitationUtil predicates in classes.dex)
  - Android SDK with `platforms/android-*/android.jar` and `build-tools/*/{d8,zipalign,apksigner}`

Usage:
  # Generate a local keystore once (NEVER commit your .jks file):
  keytool -genkeypair -v -keystore ./local_port.jks -alias leicaport \
      -keyalg RSA -keysize 2048 -validity 10000 -storepass android -keypass android \
      -dname "CN=LocalPort"

  python3 patch_miuicamera_6.8.003500.py \
      --input /path/to/official_madrid_6.8.003500.6_MiuiCamera.apk \
      --output ./MiuiCamera_6.8.003500.6_myron_signed.apk \
      --keystore ./local_port.jks \
      --ks-pass android --key-alias leicaport
"""

import argparse
import hashlib
import os
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile
import zlib
from pathlib import Path


EXPECTED_APK_SHA256 = "119304de7ef2532c6973187594a1fe3f6b8d7f86d1e8df27c27fb7db48736b8d"
BASE_CLASS_INTERNAL = "䏢䏮䏬䎯䏬䏨䎯䏥䏤䏷䏨䏢䏤䎯䏌䏠䏥䏳䏨䏥"
BASE_CLASS_DESC = f"L{BASE_CLASS_INTERNAL};"
UNFINAL_METHODS = {"X0", "Y0", "d1", "J0", "d", "Z0", "Q0", "k5", "v", "o3", "d3", "U3", "w1"}

# Hidden Leica watermarks (2, 88..92, 104, 111) + CN check-in/tag watermarks (9, 10, 11)
UNLOCKED_WATERMARK_IDS = (
    "2", "88", "89", "90", "91", "92", "104", "111",
    "9", "10", "11",
)
WM_FILTER_CLASSES = tuple(f"LGg/{c};" for c in ("t", "u", "v", "w", "x", "y", "z", "A", "B", "C"))

# Bytecode patch for classes3.dex: A9/n;.a()Z (LCC handle-ring support check)
OFF_A9_N_A = 0x1DD158
ORIG_A9_N_A = bytes.fromhex("12100f00")  # const/4 v0, #1; return v0
NEW_A9_N_A = bytes.fromhex("12000f00")   # const/4 v0, #0; return v0

# Bytecode patches for classes3.dex: Pe/b;.b1()Z (ID Card 182) and Pe/b;.x1()Z (OCR)
OFF_PE_B_B1 = 0x29CC4C  # code_off=0x29cc3c, 18 code units (36 bytes), tries=0
ORIG_PE_B_B1 = bytes.fromhex(
    "5410f82d6e10d0f000000a0038000a006e10262201000a013801040012110f0112010f01"
)
NEW_PE_B_B1 = bytes.fromhex("12100f00") + b"\x00" * (len(ORIG_PE_B_B1) - 4)

OFF_PE_B_X1 = 0x29CF58  # code_off=0x29cf48, 22 code units (44 bytes), tries=0
ORIG_PE_B_X1 = bytes.fromhex(
    "5410f82d6e106bf100000a0038000e006300f33138000a006e10262201000a013801040012110f0112010f01"
)
NEW_PE_B_X1 = bytes.fromhex("12100f00") + b"\x00" * (len(ORIG_PE_B_X1) - 4)

# Bytecode patch constants for classes.dex (6.8.003500.6)
OFF_LV6_E_M = 0x6E94FC
ORIG_LV6_E_M = bytes.fromhex("13034100")  # const/16 v3, #65
NEW_LV6_E_M = bytes.fromhex("13033c00")   # const/16 v3, #60 (SATCameraId on myron)

OFF_PIXEL_ON_CAPTURE_START = 0x44F214 + 0x24 * 2  # 0x44f25c (32 code units = 64 bytes)
ORIG_PIXEL_INSNS = bytes.fromhex(
    "6e10e4230000"  # invoke-virtual {v0}, LPe/b;.L1:()V (no-op)
    "54316984"      # iget-object v1, v3, mCameraManager
    "721060c40100"  # invoke-interface {v1}, Lk6/j;.c:()Ll9/f;
    "0c01"          # move-result-object v1
    "71106bc80100"  # invoke-static {v1}, Ll9/g;.m3:(Ll9/f;)Z
    "0a01"          # move-result v1
    "38011300"      # if-eqz v1, +0x13 (0044)
    "54314278"      # iget-object v1, v3, mPixelManager
    "6e10f8c90100"  # invoke-virtual {v1}, Lm6/T;.b:()Z
    "0a01"          # move-result v1
    "38010b00"      # if-eqz v1, +0x0b (0044)
    "6e103e240000"  # invoke-virtual {v0}, LPe/b;.k2:()Z
    "0a00"          # move-result v0
    "39000500"      # if-nez v0, +0x05 (0044)
    "6e109ca80300"  # invoke-virtual {v3}, animateCapture()V
)
NEW_PIXEL_INSNS = bytes.fromhex(
    "54316984"      # iget-object v1, v3, mCameraManager
    "721060c40100"  # invoke-interface {v1}, Lk6/j;.c:()Ll9/f;
    "0c01"          # move-result-object v1
    "71106bc80100"  # invoke-static {v1}, Ll9/g;.m3:(Ll9/f;)Z
    "0a01"          # move-result v1
    "38011600"      # if-eqz v1, +0x16 (0044)
    "54314278"      # iget-object v1, v3, mPixelManager
    "38011200"      # if-eqz v1, +0x12 (0044)  <-- added null check
    "6e10f8c90100"  # invoke-virtual {v1}, Lm6/T;.b:()Z
    "0a01"          # move-result v1
    "38010c00"      # if-eqz v1, +0x0c (0044)
    "6e103e240000"  # invoke-virtual {v0}, LPe/b;.k2:()Z
    "0a00"          # move-result v0
    "39000600"      # if-nez v0, +0x06 (0044)
    "6e109ca80300"  # invoke-virtual {v3}, animateCapture()V
    "0000"          # nop
)
OFF_PIXEL_NEXT_INSN = 0x44F29C
EXPECT_PIXEL_NEXT_INSN = bytes.fromhex("6f3037914305")  # invoke-super

STUB_BASE_JAVA = """\
package mstub;
import android.util.SparseArray;
public class Base {
    public SparseArray<Float[]> X0() { return null; }
    public SparseArray<Float[]> Y0() { return null; }
    public SparseArray<SparseArray<Float[]>> d1() { return null; }
    public SparseArray<Re.b> J0() { return null; }
    public SparseArray<String[]> d() { return null; }
    public String Z0() { return null; }
    public String Q0() { return null; }
    public SparseArray<Integer[]> k5() { return null; }
    public int v() { return 0; }
    public boolean o3() { return false; }
    public boolean d3() { return false; }
    public boolean U3() { return false; }
    public boolean w1() { return false; }
}
"""

STUB_RE_B_JAVA = """\
package Re;
public final class b {
    public b() {}
    public b(float f) {}
    public b(int i, float f, float f2) {}
}
"""

MYRON_JAVA = """\
package com.mi.device;

import android.util.SparseArray;

public class Myron extends mstub.Base {
    @Override
    public SparseArray<Float[]> X0() {
        SparseArray<Float[]> sa = new SparseArray<>();
        Float f07 = Float.valueOf(0.7f);
        Float f1 = Float.valueOf(1.0f);
        Float f2 = Float.valueOf(2.0f);
        Float f5 = Float.valueOf(5.0f);
        Float f10 = Float.valueOf(10.0f);
        sa.put(163, new Float[]{f07, f1, f2, f5, f10});
        sa.put(168, new Float[]{f07, f1, f2, f5, f10});
        sa.put(256, new Float[]{f07, f1, f2, f5, f10});
        sa.put(231, new Float[]{f07, f1, f2, f5, f10});
        sa.put(162, new Float[]{f07, f1, f2, f5});
        sa.put(175, new Float[]{f07, f1, f5});
        sa.put(173, new Float[]{f07, f1, f5});
        sa.put(172, new Float[]{f07, f1, f5});
        sa.put(171, new Float[]{f1, f2, f5});
        sa.put(167, new Float[]{f07, f1, f5});
        sa.put(180, new Float[]{f07, f1, f5});
        return sa;
    }

    @Override
    public SparseArray<Float[]> Y0() {
        SparseArray<Float[]> sa = new SparseArray<>();
        Float f07 = Float.valueOf(0.7f);
        Float f1 = Float.valueOf(1.0f);
        sa.put(163, new Float[]{f07, f1});
        sa.put(168, new Float[]{f07, f1});
        sa.put(230, new Float[]{f07, f1});
        sa.put(162, new Float[]{f07, f1});
        sa.put(175, new Float[]{f07, f1, Float.valueOf(5.0f)});
        sa.put(171, new Float[]{f07, f1, Float.valueOf(1.2f), Float.valueOf(1.5f), Float.valueOf(2.0f)});
        return sa;
    }

    @Override
    public SparseArray<SparseArray<Float[]>> d1() {
        SparseArray<SparseArray<Float[]>> sa = new SparseArray<>();
        SparseArray<Float[]> cap = new SparseArray<>();
        SparseArray<Float[]> vid = new SparseArray<>();
        SparseArray<Float[]> pro = new SparseArray<>();
        SparseArray<Float[]> proVid = new SparseArray<>();
        Float f07 = Float.valueOf(0.7f);
        Float f1 = Float.valueOf(1.0f);
        Float f2 = Float.valueOf(2.0f);
        Float f5 = Float.valueOf(5.0f);
        Float f10 = Float.valueOf(10.0f);
        cap.put(0, new Float[]{f07, f1, f2, f5, f10, Float.valueOf(30.0f), Float.valueOf(60.0f)});
        vid.put(0, new Float[]{f07, f1, f2, f5, f10, Float.valueOf(15.0f)});
        pro.put(0, new Float[]{f07, f1, f2, f5, f10, Float.valueOf(30.0f)});
        proVid.put(3, new Float[]{f1, f2, Float.valueOf(3.0f), f5, Float.valueOf(6.0f)});
        sa.put(163, cap);
        sa.put(168, cap);
        sa.put(162, vid);
        sa.put(167, pro);
        sa.put(180, proVid);
        return sa;
    }

    @Override
    public SparseArray<Re.b> J0() {
        SparseArray<Re.b> sa = new SparseArray<>(5);
        sa.put(28, new Re.b());
        sa.put(35, new Re.b(3, 35.0f, 23.0f));
        sa.put(50, new Re.b(2, 50.0f, 46.0f));
        sa.put(75, new Re.b(2, 75.0f, 46.0f));
        sa.put(135, new Re.b(3, 135.0f, 115.0f));
        return sa;
    }

    @Override
    public SparseArray<String[]> d() {
        SparseArray<String[]> sa = new SparseArray<>(3);
        sa.put(0, new String[]{"REDMI", "K90 Pro Max"});
        sa.put(1, new String[]{"POCO", "F8 Ultra"});
        sa.put(3, new String[]{"REDMI", "K90 Pro Max ALSC"});
        return sa;
    }

    @Override
    public String Z0() {
        return "ultra_tele";
    }

    @Override
    public String Q0() {
        return "167:125000:30000000000;180:125000:125000000;164:125000:125000000;169:125000:30000000000";
    }

    @Override
    public SparseArray<Integer[]> k5() {
        SparseArray<Integer[]> sa = new SparseArray<>(2);
        sa.put(163, new Integer[]{19});
        sa.put(171, new Integer[]{19});
        return sa;
    }

    @Override
    public int v() {
        return 10878977;
    }

    @Override
    public boolean o3() {
        return false;
    }

    @Override
    public boolean d3() {
        return false;
    }

    @Override
    public boolean U3() {
        return true;
    }

    @Override
    public boolean w1() {
        return true;
    }
}
"""

MYRON_GL_JAVA = """\
package com.mi.device;

public class Myron_gl extends Myron {
}
"""


def run(cmd):
    print("+", " ".join(str(x) for x in cmd))
    subprocess.run(cmd, check=True)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def version_key(p):
    return tuple(int(x) for x in re.findall(r"\d+", p.name))


def sdk_candidates(sdk_dir=None):
    cands = []
    if sdk_dir:
        cands.append(Path(sdk_dir))
    for env in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        val = os.environ.get(env)
        if val:
            cands.append(Path(val))
    cands.extend([
        Path.home() / "Library/Android/sdk",
        Path.home() / "Android/Sdk",
        Path("/opt/android-sdk"),
    ])
    return cands


def find_build_tool(name, sdk_dir=None):
    found = shutil.which(name)
    if found:
        return found
    for base in sdk_candidates(sdk_dir):
        bt = base / "build-tools"
        if bt.is_dir():
            for ver in sorted(bt.iterdir(), key=version_key, reverse=True):
                p = ver / name
                if p.is_file():
                    return str(p)
    raise FileNotFoundError(f"Android build-tool not found: {name} (pass --android-sdk)")


def find_android_jar(sdk_dir=None):
    for base in sdk_candidates(sdk_dir):
        plats = base / "platforms"
        if plats.is_dir():
            for ver in sorted(plats.iterdir(), key=version_key, reverse=True):
                jar = ver / "android.jar"
                if jar.is_file():
                    return str(jar)
    raise FileNotFoundError("android.jar not found under SDK platforms/ (pass --android-sdk)")


def read_uleb128(data, off):
    result = 0
    shift = 0
    while True:
        b = data[off]
        off += 1
        result |= (b & 0x7F) << shift
        if not (b & 0x80):
            break
        shift += 7
    return result, off


def finalize_dex(d):
    d[12:32] = hashlib.sha1(d[32:]).digest()
    chk = zlib.adler32(d[12:]) & 0xFFFFFFFF
    struct.pack_into("<I", d, 8, chk)
    return bytes(d), chk


def build_wm_unlock_smali():
    checks = []
    for wid in UNLOCKED_WATERMARK_IDS:
        checks.append(
            f'    const-string v1, "{wid}"\n\n'
            f"    invoke-virtual {{v1, v0}}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n\n"
            f"    move-result v1\n\n"
            f"    if-eqz v1, :cond_next_{wid}\n\n"
            f"    const/4 v0, 0x1\n\n"
            f"    return v0\n\n"
            f"    :cond_next_{wid}"
        )
    body = "\n\n".join(checks)
    return (
        ".class public final Lcom/android/camera/compat/WmUnlock;\n"
        ".super Ljava/lang/Object;\n"
        "\n\n"
        ".method public static isUnlocked(Lcom/xiaomi/cam/watermark/a;)Z\n"
        "    .locals 2\n\n"
        "    if-nez p0, :cond_nonnull\n\n"
        "    const/4 v0, 0x0\n\n"
        "    return v0\n\n"
        "    :cond_nonnull\n"
        "    invoke-virtual {p0}, Lcom/xiaomi/cam/watermark/a;->V()Ljava/lang/String;\n\n"
        "    move-result-object v0\n\n"
        "    if-nez v0, :cond_check\n\n"
        "    const/4 v0, 0x0\n\n"
        "    return v0\n\n"
        "    :cond_check\n"
        f"{body}\n\n"
        "    const/4 v0, 0x0\n\n"
        "    return v0\n"
        ".end method\n"
    )


def find_smali_by_class_desc(smali_root, class_desc):
    suffix = f" {class_desc}"
    for p in smali_root.rglob("*.smali"):
        with p.open("r", encoding="utf-8") as f:
            first = f.readline().strip()
        if first.endswith(suffix):
            return p
    return None


def patch_classes1_watermarks(apktool, src_apk, c1_bytes, workdir):
    mini = workdir / "mini_c1.apk"
    dec = workdir / "c1_dec"
    out = workdir / "mini_c1_patched.apk"
    with zipfile.ZipFile(src_apk, "r") as zin, zipfile.ZipFile(mini, "w", zipfile.ZIP_DEFLATED) as zout:
        zout.writestr("AndroidManifest.xml", zin.read("AndroidManifest.xml"))
        zout.writestr("classes.dex", c1_bytes)
    run([apktool, "d", "-r", "-f", str(mini), "-o", str(dec)])

    helper_path = dec / "smali/com/android/camera/compat/WmUnlock.smali"
    helper_path.parent.mkdir(parents=True, exist_ok=True)
    helper_path.write_text(build_wm_unlock_smali(), encoding="utf-8")

    guard = (
        "    check-cast p1, Lcom/xiaomi/cam/watermark/a;\n\n"
        "    invoke-static {p1}, Lcom/android/camera/compat/WmUnlock;->isUnlocked(Lcom/xiaomi/cam/watermark/a;)Z\n\n"
        "    move-result v0\n\n"
        "    if-eqz v0, :cond_wm_keep\n\n"
        "    sget-object v0, Ljava/lang/Boolean;->FALSE:Ljava/lang/Boolean;\n\n"
        "    return-object v0\n\n"
        "    :cond_wm_keep"
    )
    anchor = "    check-cast p1, Lcom/xiaomi/cam/watermark/a;"
    method_hdr = ".method public final invoke(Ljava/lang/Object;)Ljava/lang/Object;"

    for cls_desc in WM_FILTER_CLASSES:
        p = find_smali_by_class_desc(dec / "smali", cls_desc)
        assert p is not None, f"Watermark filter class not found: {cls_desc}"
        txt = p.read_text(encoding="utf-8")
        idx = txt.find(method_hdr)
        assert idx != -1, f"invoke(Object) not found in {cls_desc} ({p})"
        end = txt.find(".end method", idx)
        assert end != -1, f".end method not found in {cls_desc} ({p})"
        method_body = txt[idx:end]
        assert "cond_wm_keep" not in method_body, f"{cls_desc} already patched"
        assert anchor in method_body, f"check-cast anchor not found in {cls_desc} ({p})"
        patched_body = method_body.replace(anchor, guard, 1)
        p.write_text(txt[:idx] + patched_body + txt[end:], encoding="utf-8")
        print(f"  Guarded watermark filter {cls_desc} ({p.name})")

    run([apktool, "b", str(dec), "-o", str(out)])
    with zipfile.ZipFile(out, "r") as z:
        patched = z.read("classes.dex")
    print(f"Patched classes.dex: WmUnlock + {len(WM_FILTER_CLASSES)} LGg predicates ({len(patched)} B)")
    return patched


def patch_classes1(raw_bytes):
    d = bytearray(raw_bytes)
    assert d[OFF_LV6_E_M:OFF_LV6_E_M + 4] == ORIG_LV6_E_M, (
        f"Unexpected bytes at Lv6/e.m (0x{OFF_LV6_E_M:x}): "
        f"{d[OFF_LV6_E_M:OFF_LV6_E_M + 4].hex()}"
    )
    d[OFF_LV6_E_M:OFF_LV6_E_M + 4] = NEW_LV6_E_M
    print(f"Patched classes.dex: Lv6/e.m() roleId 65 -> 60 at 0x{OFF_LV6_E_M:x}")

    assert len(ORIG_PIXEL_INSNS) == 64 and len(NEW_PIXEL_INSNS) == 64
    assert d[OFF_PIXEL_ON_CAPTURE_START:OFF_PIXEL_ON_CAPTURE_START + 64] == ORIG_PIXEL_INSNS, (
        f"Unexpected bytes at PixelModule.onCaptureStart (0x{OFF_PIXEL_ON_CAPTURE_START:x})"
    )
    d[OFF_PIXEL_ON_CAPTURE_START:OFF_PIXEL_ON_CAPTURE_START + 64] = NEW_PIXEL_INSNS
    assert d[OFF_PIXEL_NEXT_INSN:OFF_PIXEL_NEXT_INSN + 6] == EXPECT_PIXEL_NEXT_INSN, (
        "Instruction immediately after PixelModule.onCaptureStart patch mismatch!"
    )
    print(f"Patched classes.dex: PixelModule.onCaptureStart() null check at 0x{OFF_PIXEL_ON_CAPTURE_START:x}")

    out, chk = finalize_dex(d)
    print(f"  -> classes.dex ({len(out)} B, checksum=0x{chk:08x})")
    return out


def patch_classes3(raw_bytes):
    d = bytearray(raw_bytes)
    _, string_ids_off = struct.unpack_from("<II", d, 56)
    _, type_ids_off = struct.unpack_from("<II", d, 64)
    _, method_ids_off = struct.unpack_from("<II", d, 88)
    class_defs_size, class_defs_off = struct.unpack_from("<II", d, 96)

    def get_str(idx):
        s_off = struct.unpack_from("<I", d, string_ids_off + idx * 4)[0]
        _, p = read_uleb128(d, s_off)
        end = d.index(b"\x00", p)
        return d[p:end].decode("utf-8", "surrogatepass")

    def get_type(idx):
        return get_str(struct.unpack_from("<I", d, type_ids_off + idx * 4)[0])

    def get_method_name(idx):
        _, _, n_idx = struct.unpack_from("<HHI", d, method_ids_off + idx * 8)
        return get_str(n_idx)

    found = False
    patched = 0
    for i in range(class_defs_size):
        off = class_defs_off + i * 32
        class_idx, access_flags, _, _, _, _, class_data_off, _ = struct.unpack_from("<IIIIIIII", d, off)
        if get_type(class_idx) != BASE_CLASS_DESC:
            continue
        found = True
        assert access_flags == 0x11, f"Unexpected base class flags: 0x{access_flags:x}"
        struct.pack_into("<I", d, off + 4, access_flags & ~0x10)
        print(f"Patched classes3.dex: unfinaled base class {BASE_CLASS_DESC} (0x11 -> 0x01)")

        p = class_data_off
        sf, p = read_uleb128(d, p)
        if_, p = read_uleb128(d, p)
        dm, p = read_uleb128(d, p)
        vm, p = read_uleb128(d, p)
        for _ in range(sf + if_):
            _, p = read_uleb128(d, p)
            _, p = read_uleb128(d, p)
        mid = 0
        for _ in range(dm):
            diff, p = read_uleb128(d, p)
            mid += diff
            _, p = read_uleb128(d, p)
            _, p = read_uleb128(d, p)
        mid = 0
        for _ in range(vm):
            diff, p = read_uleb128(d, p)
            mid += diff
            fl_off = p
            fl, p = read_uleb128(d, p)
            _, p = read_uleb128(d, p)
            mname = get_method_name(mid)
            if mname in UNFINAL_METHODS:
                assert fl == 0x11 and d[fl_off] == 0x11, f"Unexpected flags on {mname}: 0x{fl:x}"
                d[fl_off] = 0x01
                patched += 1
                print(f"  Unfinaled method {mname} at off=0x{fl_off:x}")
        break

    assert found, f"Base class not found in classes3.dex: {BASE_CLASS_DESC}"
    assert patched == len(UNFINAL_METHODS), f"Unfinaled {patched}/{len(UNFINAL_METHODS)} methods"

    assert d[OFF_A9_N_A:OFF_A9_N_A + 4] == ORIG_A9_N_A, (
        f"Unexpected bytes at A9/n;.a()Z (0x{OFF_A9_N_A:x}): "
        f"{d[OFF_A9_N_A:OFF_A9_N_A + 4].hex()}"
    )
    d[OFF_A9_N_A:OFF_A9_N_A + 4] = NEW_A9_N_A
    print(f"Patched classes3.dex: A9/n;.a()Z true -> false (hide Master Zoom Ring) at 0x{OFF_A9_N_A:x}")

    assert d[OFF_PE_B_B1:OFF_PE_B_B1 + len(ORIG_PE_B_B1)] == ORIG_PE_B_B1, (
        f"Unexpected bytes at Pe/b;.b1()Z (0x{OFF_PE_B_B1:x})"
    )
    d[OFF_PE_B_B1:OFF_PE_B_B1 + len(NEW_PE_B_B1)] = NEW_PE_B_B1
    print(f"Patched classes3.dex: Pe/b;.b1()Z -> true (unlock ID Card 182) at 0x{OFF_PE_B_B1:x}")

    assert d[OFF_PE_B_X1:OFF_PE_B_X1 + len(ORIG_PE_B_X1)] == ORIG_PE_B_X1, (
        f"Unexpected bytes at Pe/b;.x1()Z (0x{OFF_PE_B_X1:x})"
    )
    d[OFF_PE_B_X1:OFF_PE_B_X1 + len(NEW_PE_B_X1)] = NEW_PE_B_X1
    print(f"Patched classes3.dex: Pe/b;.x1()Z -> true (unlock OCR) at 0x{OFF_PE_B_X1:x}")

    out, chk = finalize_dex(d)
    print(f"  -> classes3.dex ({len(out)} B, checksum=0x{chk:08x})")
    return out


def patch_classfile_utf8(path, old_s, new_s):
    data = path.read_bytes()
    old_b = old_s.encode("utf-8")
    new_b = new_s.encode("utf-8")
    needle = b"\x01" + struct.pack(">H", len(old_b)) + old_b
    repl = b"\x01" + struct.pack(">H", len(new_b)) + new_b
    count = data.count(needle)
    assert count == 1, f"Expected 1 occurrence of {old_s!r} in {path}, got {count}"
    path.write_bytes(data.replace(needle, repl, 1))


def build_classes11(workdir, javac, d8, android_jar):
    stubs_dir = workdir / "stubs"
    src_dir = workdir / "src"
    cls_stub = workdir / "classes_stub"
    cls_out = workdir / "classes"
    dex_out = workdir / "dex11"
    for d in (stubs_dir / "mstub", stubs_dir / "Re", src_dir / "com/mi/device", cls_stub, cls_out, dex_out):
        d.mkdir(parents=True, exist_ok=True)

    (stubs_dir / "mstub/Base.java").write_text(STUB_BASE_JAVA, encoding="utf-8")
    (stubs_dir / "Re/b.java").write_text(STUB_RE_B_JAVA, encoding="utf-8")
    (src_dir / "com/mi/device/Myron.java").write_text(MYRON_JAVA, encoding="utf-8")
    (src_dir / "com/mi/device/Myron_gl.java").write_text(MYRON_GL_JAVA, encoding="utf-8")

    run([
        javac, "-encoding", "UTF-8", "-source", "11", "-target", "11",
        "-cp", android_jar, "-d", str(cls_stub),
        str(stubs_dir / "mstub/Base.java"),
        str(stubs_dir / "Re/b.java"),
    ])
    run([
        javac, "-encoding", "UTF-8", "-source", "11", "-target", "11",
        "-cp", f"{android_jar}{os.pathsep}{cls_stub}", "-d", str(cls_out),
        str(src_dir / "com/mi/device/Myron.java"),
        str(src_dir / "com/mi/device/Myron_gl.java"),
    ])

    myron_class = cls_out / "com/mi/device/Myron.class"
    myron_gl_class = cls_out / "com/mi/device/Myron_gl.class"
    patch_classfile_utf8(myron_class, "mstub/Base", BASE_CLASS_INTERNAL)

    run([
        d8, "--min-api", "29", "--lib", android_jar,
        "--output", str(dex_out),
        str(myron_class),
        str(myron_gl_class),
    ])
    c11 = (dex_out / "classes.dex").read_bytes()
    print(f"Built classes11.dex ({len(c11)} B)")
    return c11


def main():
    ap = argparse.ArgumentParser(
        description="Patch Xiaomi 18 Pro Max (madrid) MiuiCamera 6.8.003500.6 for POCO F8 Ultra (myron)."
    )
    ap.add_argument("--input", required=True, help="Official madrid OS4.0.100.5.XEOCNXM MiuiCamera.apk")
    ap.add_argument("--output", required=True, help="Output signed APK path")
    ap.add_argument("--keystore", required=True, help="Path to local JKS keystore (never commit!)")
    ap.add_argument("--ks-pass", default="android", help="Keystore password (default: android)")
    ap.add_argument("--key-pass", default=None, help="Key password (default: same as --ks-pass)")
    ap.add_argument("--key-alias", default="leicaport", help="Key alias (default: leicaport)")
    ap.add_argument("--android-sdk", default=None, help="Path to Android SDK root")
    ap.add_argument("--strict-sha256", action="store_true", help="Abort if input APK SHA-256 differs from tested build")
    args = ap.parse_args()

    in_sha = sha256_file(args.input)
    print(f"Input SHA-256: {in_sha}")
    if in_sha != EXPECTED_APK_SHA256:
        msg = f"Expected tested SHA-256 {EXPECTED_APK_SHA256}"
        if args.strict_sha256:
            raise SystemExit(f"ERROR: {msg}")
        print(f"WARNING: {msg}; continuing because bytecode assertions will guard patch sites.")

    javac = shutil.which("javac")
    if not javac:
        raise FileNotFoundError("javac not found in PATH (install JDK 11+)")
    apktool = shutil.which("apktool")
    if not apktool:
        raise FileNotFoundError("apktool not found in PATH (needed for WmUnlock in classes.dex)")
    android_jar = find_android_jar(args.android_sdk)
    d8 = find_build_tool("d8", args.android_sdk)
    zipalign = find_build_tool("zipalign", args.android_sdk)
    apksigner = find_build_tool("apksigner", args.android_sdk)
    key_pass = args.key_pass or args.ks_pass

    with tempfile.TemporaryDirectory(prefix="myron_madrid_68_") as td:
        workdir = Path(td)
        with zipfile.ZipFile(args.input, "r") as zin:
            if "classes11.dex" in zin.namelist():
                raise SystemExit("ERROR: input APK already contains classes11.dex")
            c1_bytes = patch_classes1(zin.read("classes.dex"))
            c3_bytes = patch_classes3(zin.read("classes3.dex"))

        c1_bytes = patch_classes1_watermarks(apktool, args.input, c1_bytes, workdir)
        c11_bytes = build_classes11(workdir, javac, d8, android_jar)

        raw_apk = workdir / "repacked_unsigned.apk"
        aligned_apk = workdir / "repacked_aligned.apk"
        with zipfile.ZipFile(args.input, "r") as zin, zipfile.ZipFile(raw_apk, "w") as zout:
            for info in zin.infolist():
                name = info.filename
                if name.startswith("META-INF/") and (
                    name == "META-INF/MANIFEST.MF" or name.endswith((".SF", ".RSA", ".DSA", ".EC"))
                ):
                    continue
                if name == "classes.dex":
                    data = c1_bytes
                elif name == "classes3.dex":
                    data = c3_bytes
                else:
                    data = zin.read(name)
                zi = zipfile.ZipInfo(name, date_time=info.date_time)
                zi.compress_type = info.compress_type
                zi.external_attr = info.external_attr
                zi.internal_attr = info.internal_attr
                if info.compress_type == zipfile.ZIP_STORED:
                    zout.writestr(zi, data, compress_type=zipfile.ZIP_STORED)
                else:
                    zout.writestr(zi, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)

            zi11 = zipfile.ZipInfo("classes11.dex", date_time=(2026, 12, 31, 0, 0, 0))
            zi11.external_attr = 0o644 << 16
            zout.writestr(zi11, c11_bytes, compress_type=zipfile.ZIP_STORED)

        run([zipalign, "-p", "-f", "4", str(raw_apk), str(aligned_apk)])
        run([
            apksigner, "sign",
            "--ks", args.keystore,
            "--ks-pass", f"pass:{args.ks_pass}",
            "--key-pass", f"pass:{key_pass}",
            "--ks-key-alias", args.key_alias,
            "--v1-signing-enabled", "true",
            "--v2-signing-enabled", "true",
            "--v3-signing-enabled", "true",
            "--v4-signing-enabled", "false",
            "--out", args.output,
            str(aligned_apk),
        ])
        run([apksigner, "verify", args.output])
        print(f"Done: {args.output} ({os.path.getsize(args.output)} B)")


if __name__ == "__main__":
    main()
