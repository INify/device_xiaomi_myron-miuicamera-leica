#!/usr/bin/env python3
"""
Reproducible Leica Camera & hidden-feature patcher for POCO F8 Ultra (myron) on Xiaomi 17 CN MiuiCamera 6.7.000710.0.

What this script patches:
1. classes4.dex -> classes12.dex (avoids DEX 65,535 method_id ceiling):
   - Patches com.mi.device.Myron (obfuscated: L辑辝辟远辟辛远辖辗辄辛辑辗远辿辋辀辝辜;) with all 12 Leica/Master-lens overrides:
     G1()->{16}, n7()->true, F()->2, O3()->true, P()->4, Q4()->true, U()->0, V2()->true,
     Z1()->1, m5()->true, v4()->true, u1()->SparseArray<Ve.b>{28,35,50,75,135mm}.
   - Unlocks SuperMoon (188) via z6()->true and Cinematic mode (227) via D2()->true on Myron.
   - Splits Myron into classes12.dex while keeping Myron_gl inheritance intact.
   - Patches Te.b.V0()->true (ID Card 182) and Te.b.n1()->true (OCR) directly in classes4.dex
     (no new method_ids added; bypasses global/EEA Te.b.G() gate).
2. classes5.dex:
   - Adds com.android.camera.compat.WmUnlock.isUnlocked(com.xiaomi.cam.watermark.a) matching
     hidden Leica watermarks (2, 88-92, 104, 111) + CN check-in/tag watermarks (9, 10, 11).
   - Guards all 10 LimitationUtil predicates (LRg/{u,v,w,x,y,z,A,B,C,D};.invoke) to return
     Boolean.FALSE (keep) for those 11 IDs (located by .class header, safe on case-insensitive APFS).
3. classes.dex:
   - Patches x6.e.o() so when roleId=65 (street-mode logical camera, absent on myron HAL) returns -1,
     it automatically falls back to x6.e.w() (SAT logical camera roleId=60), fixing Street mode (225) crash.
4. Repacks preserving original STORED/DEFLATED entries, runs zipalign -p 4, and signs (v1+v2+v3, v4 disabled).

Usage:
  python3 patch_miuicamera_myron.py \
      --input /path/to/official_cn_6.7.000710.0_MiuiCamera.apk \
      --output ./MiuiCamera_6.7.000710.0_myron_signed.apk \
      --keystore /path/to/leicaport.jks \
      --ks-pass android --key-alias leicaport
"""

import argparse
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path


MYRON_SMALI = "辑辝辟远辟辛远辖辗辄辛辑辗远辿辋辀辝辜.smali"

ADDED_MYRON_METHODS = """
.method public final D2()Z
    .locals 0

    const/4 p0, 0x1

    return p0
.end method

.method public final F()I
    .locals 0

    const/4 p0, 0x2

    return p0
.end method

.method public final O3()Z
    .locals 0

    const/4 p0, 0x1

    return p0
.end method

.method public final P()I
    .locals 0

    const/4 p0, 0x4

    return p0
.end method

.method public final Q4()Z
    .locals 0

    const/4 p0, 0x1

    return p0
.end method

.method public final U()I
    .locals 0

    const/4 p0, 0x0

    return p0
.end method

.method public final V2()Z
    .locals 0

    const/4 p0, 0x1

    return p0
.end method

.method public final Z1()I
    .locals 0

    const/4 p0, 0x1

    return p0
.end method

.method public final m5()Z
    .locals 0

    const/4 p0, 0x1

    return p0
.end method

.method public final u1()Landroid/util/SparseArray;
    .locals 9
    .annotation system Ldalvik/annotation/Signature;
        value = {
            "()",
            "Landroid/util/SparseArray<",
            "LVe/b;",
            ">;"
        }
    .end annotation

    new-instance p0, Landroid/util/SparseArray;

    const/4 v0, 0x1

    invoke-direct {p0, v0}, Landroid/util/SparseArray;-><init>(I)V

    new-instance v0, LVe/b;

    invoke-direct {v0}, LVe/b;-><init>()V

    new-instance v1, LVe/b;

    const/high16 v2, 0x420c0000    # 35.0f

    const/high16 v3, 0x41b80000    # 23.0f

    const/4 v4, 0x3

    invoke-direct {v1, v2, v3, v3, v4}, LVe/b;-><init>(FFFI)V

    new-instance v2, LVe/b;

    const/high16 v5, 0x42480000    # 50.0f

    const/high16 v6, 0x42380000    # 46.0f

    const/4 v7, 0x2

    invoke-direct {v2, v5, v6, v3, v7}, LVe/b;-><init>(FFFI)V

    new-instance v5, LVe/b;

    const/high16 v8, 0x42960000    # 75.0f

    invoke-direct {v5, v8, v6, v3, v7}, LVe/b;-><init>(FFFI)V

    new-instance v6, LVe/b;

    const/high16 v7, 0x43070000    # 135.0f

    const/high16 v8, 0x42e60000    # 115.0f

    invoke-direct {v6, v7, v8, v3, v4}, LVe/b;-><init>(FFFI)V

    const/16 v3, 0x1c

    invoke-virtual {p0, v3, v0}, Landroid/util/SparseArray;->put(ILjava/lang/Object;)V

    const/16 v0, 0x23

    invoke-virtual {p0, v0, v1}, Landroid/util/SparseArray;->put(ILjava/lang/Object;)V

    const/16 v0, 0x32

    invoke-virtual {p0, v0, v2}, Landroid/util/SparseArray;->put(ILjava/lang/Object;)V

    const/16 v0, 0x4b

    invoke-virtual {p0, v0, v5}, Landroid/util/SparseArray;->put(ILjava/lang/Object;)V

    const/16 v0, 0x87

    invoke-virtual {p0, v0, v6}, Landroid/util/SparseArray;->put(ILjava/lang/Object;)V

    return-object p0
.end method

.method public final v4()Z
    .locals 0

    const/4 p0, 0x1

    return p0
.end method
"""

# Hidden Leica watermarks (2, 88..92, 104, 111) + CN check-in/tag watermarks (9, 10, 11)
UNLOCKED_WATERMARK_IDS = (
    "2", "88", "89", "90", "91", "92", "104", "111",
    "9", "10", "11",
)

WM_FILTER_CLASSES = tuple(f"LRg/{c};" for c in ("u", "v", "w", "x", "y", "z", "A", "B", "C", "D"))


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


def replace_bool_method_return_true(txt, method_sig, label):
    header = f".method public final {method_sig}"
    idx = txt.find(header)
    assert idx != -1, f"{label} ({method_sig}) not found"
    end = txt.find(".end method", idx)
    assert end != -1, f".end method not found for {label} ({method_sig})"
    end += len(".end method")
    replacement = (
        f".method public final {method_sig}\n"
        "    .locals 0\n\n"
        "    const/4 p0, 0x1\n\n"
        "    return p0\n"
        ".end method"
    )
    return txt[:idx] + replacement + txt[end:]


def run(cmd):
    print("+", " ".join(str(x) for x in cmd))
    subprocess.run(cmd, check=True)


def find_tool(name, sdk_dir=None):
    found = shutil.which(name)
    if found:
        return found
    candidates = []
    if sdk_dir:
        candidates.append(Path(sdk_dir) / "build-tools")
    candidates.append(Path.home() / "Library/Android/sdk/build-tools")
    for base in candidates:
        if base.is_dir():
            for ver in sorted(base.iterdir(), reverse=True):
                p = ver / name
                if p.is_file():
                    return str(p)
    raise FileNotFoundError(f"Tool not found: {name}")


def build_mini_apk(src_apk, dex_name, out_apk):
    with zipfile.ZipFile(src_apk, "r") as zin, zipfile.ZipFile(out_apk, "w", zipfile.ZIP_DEFLATED) as zout:
        zout.writestr("AndroidManifest.xml", zin.read("AndroidManifest.xml"))
        zout.writestr("classes.dex", zin.read(dex_name))


def patch_classes4(apktool, src_apk, workdir):
    mini = workdir / "mini_c4.apk"
    dec = workdir / "c4_dec"
    out = workdir / "mini_c4_patched.apk"
    build_mini_apk(src_apk, "classes4.dex", mini)
    run([apktool, "d", "-r", "-f", str(mini), "-o", str(dec)])

    myron_path = dec / "smali" / MYRON_SMALI
    txt = myron_path.read_text(encoding="utf-8")

    g1_old = ".method public final G1()[I\n    .locals 0\n\n    const/16 p0, 0x11"
    g1_new = ".method public final G1()[I\n    .locals 0\n\n    const/16 p0, 0x10"
    assert g1_old in txt, "G1() not found in Myron.smali"
    txt = txt.replace(g1_old, g1_new, 1)

    n7_old = ".method public final n7()Z\n    .locals 0\n\n    const/4 p0, 0x0"
    n7_new = ".method public final n7()Z\n    .locals 0\n\n    const/4 p0, 0x1"
    assert n7_old in txt, "n7() not found in Myron.smali"
    txt = txt.replace(n7_old, n7_new, 1)

    z6_old = ".method public final z6()Z\n    .locals 0\n\n    const/4 p0, 0x0"
    z6_new = ".method public final z6()Z\n    .locals 0\n\n    const/4 p0, 0x1"
    assert z6_old in txt, "z6() (SuperMoon 188) not found in Myron.smali"
    txt = txt.replace(z6_old, z6_new, 1)

    txt = txt.rstrip() + "\n" + ADDED_MYRON_METHODS
    myron_path.write_text(txt, encoding="utf-8")

    # Patch Te.b.V0() (ID Card 182) and Te.b.n1() (OCR) in-place in classes4.dex
    tb_path = find_smali_by_class_desc(dec / "smali", "LTe/b;")
    assert tb_path is not None, "Te/b.smali not found in classes4.dex"
    tb_txt = tb_path.read_text(encoding="utf-8")
    tb_txt = replace_bool_method_return_true(tb_txt, "V0()Z", "Te.b.V0 (ID Card 182)")
    tb_txt = replace_bool_method_return_true(tb_txt, "n1()Z", "Te.b.n1 (OCR)")
    tb_path.write_text(tb_txt, encoding="utf-8")

    # Move patched Myron into smali_classes2 so classes4.dex stays under 65,535 method_ids
    cls2_dir = dec / "smali_classes2"
    cls2_dir.mkdir(exist_ok=True)
    shutil.move(str(myron_path), str(cls2_dir / MYRON_SMALI))

    run([apktool, "b", str(dec), "-o", str(out)])
    with zipfile.ZipFile(out, "r") as z:
        return z.read("classes.dex"), z.read("classes2.dex")


def patch_classes5_watermarks(apktool, src_apk, workdir):
    mini = workdir / "mini_c5.apk"
    dec = workdir / "c5_dec"
    out = workdir / "mini_c5_patched.apk"
    build_mini_apk(src_apk, "classes5.dex", mini)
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

    run([apktool, "b", str(dec), "-o", str(out)])
    with zipfile.ZipFile(out, "r") as z:
        return z.read("classes.dex")


def patch_classes1_street_fallback(apktool, src_apk, workdir):
    mini = workdir / "mini_c1.apk"
    dec = workdir / "c1_dec"
    out = workdir / "mini_c1_patched.apk"
    build_mini_apk(src_apk, "classes.dex", mini)
    run([apktool, "d", "-r", "-f", str(mini), "-o", str(dec)])

    # Locate x6/e.smali (on case-insensitive macOS APFS apktool may name it x6.1/e.smali)
    target = None
    for cand in (dec / "smali").glob("x6*/e.smali"):
        content = cand.read_text(encoding="utf-8")
        if "Warning: getAuxCameraId(): #init() failed, roleId=65" in content:
            target = cand
            break
    assert target is not None, "Could not locate x6/e.smali with roleId=65"

    txt = target.read_text(encoding="utf-8")
    old = (
        '    const-string v3, "Warning: getAuxCameraId(): #init() failed, roleId=65"\n\n'
        "    new-array v1, v1, [Ljava/lang/Object;\n\n"
        "    invoke-static {v2, v3, v1}, Lcom/android/camera/log/LogC;->v(Ljava/lang/String;Ljava/lang/String;[Ljava/lang/Object;)V\n"
        "    :try_end_1"
    )
    new = (
        '    const-string v3, "Warning: getAuxCameraId(): #init() failed, roleId=65"\n\n'
        "    new-array v1, v1, [Ljava/lang/Object;\n\n"
        "    invoke-static {v2, v3, v1}, Lcom/android/camera/log/LogC;->v(Ljava/lang/String;Ljava/lang/String;[Ljava/lang/Object;)V\n\n"
        "    invoke-virtual {p0}, Lx6/e;->w()I\n\n"
        "    move-result v0\n"
        "    :try_end_1"
    )
    assert old in txt, "Expected roleId=65 block not found in x6/e.smali"
    target.write_text(txt.replace(old, new, 1), encoding="utf-8")

    run([apktool, "b", str(dec), "-o", str(out)])
    with zipfile.ZipFile(out, "r") as z:
        return z.read("classes.dex")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", required=True, help="Official Xiaomi 17 CN 6.7.000710.0 MiuiCamera.apk")
    ap.add_argument("--output", required=True, help="Output signed APK path")
    ap.add_argument("--keystore", required=True, help="Path to JKS keystore (never commit!)")
    ap.add_argument("--ks-pass", default="android")
    ap.add_argument("--key-pass", default=None)
    ap.add_argument("--key-alias", default="leicaport")
    ap.add_argument("--android-sdk", default=None)
    args = ap.parse_args()

    apktool = find_tool("apktool")
    zipalign = find_tool("zipalign", args.android_sdk)
    apksigner = find_tool("apksigner", args.android_sdk)
    key_pass = args.key_pass or args.ks_pass

    with tempfile.TemporaryDirectory(prefix="myron_leica_") as td:
        workdir = Path(td)
        c4_bytes, c12_bytes = patch_classes4(apktool, args.input, workdir)
        c5_bytes = patch_classes5_watermarks(apktool, args.input, workdir)
        c1_bytes = patch_classes1_street_fallback(apktool, args.input, workdir)

        raw_apk = workdir / "repacked_raw.apk"
        aligned_apk = workdir / "repacked_aligned.apk"
        dex_compress = zipfile.ZIP_STORED

        with zipfile.ZipFile(args.input, "r") as zin, zipfile.ZipFile(raw_apk, "w") as zout:
            for info in zin.infolist():
                fn = info.filename
                if fn.startswith("META-INF/") and (
                    fn == "META-INF/MANIFEST.MF" or fn.endswith((".SF", ".RSA", ".DSA", ".EC"))
                ):
                    continue
                zi = zipfile.ZipInfo(fn, date_time=info.date_time)
                zi.compress_type = info.compress_type
                zi.external_attr = info.external_attr
                if fn == "classes.dex":
                    zout.writestr(zi, c1_bytes)
                elif fn == "classes4.dex":
                    dex_compress = info.compress_type
                    zout.writestr(zi, c4_bytes)
                elif fn == "classes5.dex":
                    zout.writestr(zi, c5_bytes)
                else:
                    zout.writestr(zi, zin.read(fn))
            zi12 = zipfile.ZipInfo("classes12.dex", date_time=(2026, 1, 1, 0, 0, 0))
            zi12.compress_type = dex_compress
            zout.writestr(zi12, c12_bytes)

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
        print(f"Done: {args.output}")


if __name__ == "__main__":
    main()
