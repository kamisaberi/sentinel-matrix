#!/usr/bin/env python3
# File: /home/kami/sentinel-matrix/tools/build_and_verify_artifact_catalog.py
# Author: Kamran Saberifard
# Affiliation: Department of Computer Engineering, Mehr Astan University,
#              Astaneh-ye Ashrafiyeh, Iran
# ==============================================================================
# ARYORITHM ECOSYSTEM: UNIFIED ARTIFACT PROOF CATALOG & TAMPER VERIFIER
# Populates and cryptographically verifies real proof artifacts across all
# sentinel-fs ObjectClass families using installed native binaries (< 2 MB new).
# ==============================================================================

from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, "/home/kami/sentinel-fs/python")
from sentinel_fs import ObjectClass, SentinelPathResolver

ART_BIN = "/usr/local/bin/sentinel-artifact"
PACK_BIN = "/usr/local/bin/sentinel-plugin-pack"
SHAMIR_BIN = "/usr/local/bin/sentinel-shamir-vault"
SCHEMA_PATH = Path("/home/kami/sentinel-fs/schemas/spkg.schema.json")
LEDGER_OUT = Path("/home/kami/sentinel-docs/temp/future/ecosystem_artifact_proof_ledger_2026_12_25.json")

SPKG_PROOF_SPECS: list[dict[str, Any]] = [
    {"id": "org.aryorithm.spkg.ics_ebpf_vaccine", "name": "ics_iec104_breaker_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "IEC104", "port": 2404},
    {"id": "org.aryorithm.spkg.net_ebpf_vaccine", "name": "net_gtpu_slice_hop_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "GTPU", "port": 2152},
    {"id": "org.aryorithm.spkg.ics_hot_rule", "name": "ics_modbus_coil_hotfix", "kind": "hot_rule", "tier": 2, "proto": "MODBUS", "port": 502},
    {"id": "org.aryorithm.spkg.net_hot_rule", "name": "net_dns_dga_entropy_rule", "kind": "hot_rule", "tier": 2, "proto": "DNS", "port": 53},
    {"id": "org.aryorithm.spkg.core_onnx_meta", "name": "core_prompt_guard_onnx_meta", "kind": "onnx_model", "tier": 0, "proto": "TRISM", "port": 8443},
    {"id": "org.aryorithm.spkg.vision_onnx_meta", "name": "vision_wafer_defect_onnx_meta", "kind": "onnx_model", "tier": 0, "proto": "GIGE", "port": 3956},
    {"id": "org.aryorithm.spkg.ics_cbf_policy", "name": "ics_hvdc_p02_cbf_envelope", "kind": "cbf_policy", "tier": 0, "proto": "HVDC", "port": 4712},
    {"id": "org.aryorithm.spkg.motion_cbf_policy", "name": "motion_agv_nagumo_cbf_limits", "kind": "cbf_policy", "tier": 0, "proto": "CANFD", "port": 0},
    {"id": "org.aryorithm.spkg.nexus_ui_plugin", "name": "nexus_option_a_topology_ui", "kind": "ui_plugin", "tier": 1, "proto": "HTTP", "port": 9443},
    {"id": "org.aryorithm.spkg.aerospace_ui_plugin", "name": "ccsds_constellation_panel_ui", "kind": "ui_plugin", "tier": 1, "proto": "CCSDS", "port": 50050},
    {"id": "org.aryorithm.spkg.ccsds_cart_rel", "name": "ccsds_guard_release_manifest", "kind": "cartridge_release", "tier": 0, "proto": "CCSDS", "port": 50050},
    {"id": "org.aryorithm.spkg.vision_cart_rel", "name": "vision_guard_release_manifest", "kind": "cartridge_release", "tier": 0, "proto": "V4L2", "port": 3956},
]


def _run(cmd: list[str], timeout: int = 30) -> tuple[int, str, str]:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.returncode, (p.stdout or "").strip(), (p.stderr or "").strip()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _make_minimal_pcap(path: Path) -> None:
    # Standard libpcap v2.4 global header + 1 Ethernet/IPv4/UDP packet record.
    ghdr = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    payload = b"ARYORITHM_PROOF_PCAP_FRAME_2026"
    eth = b"\x00" * 12 + b"\x08\x00"
    ip_total = 20 + 8 + len(payload)
    ipv4 = struct.pack("!BBHHHBBH4s4s", 0x45, 0, ip_total, 1, 0, 64, 17, 0, b"\x0a\xf0\x00\x65", b"\x0a\xf0\x00\x0a")
    udp = struct.pack("!HHHH", 50200, 502, 8 + len(payload), 0)
    frame = eth + ipv4 + udp + payload
    phdr = struct.pack("<IIII", 1735137000, 123456, len(frame), len(frame))
    path.write_bytes(ghdr + phdr + frame)


def main() -> int:
    root = SentinelPathResolver.initialize_hierarchy()
    utc_now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    checks: list[dict[str, Any]] = []

    def record(name: str, ok: bool, detail: str, extra: dict[str, Any] | None = None) -> None:
        item: dict[str, Any] = {"name": name, "status": "PASS" if ok else "FAIL", "detail": detail}
        if extra:
            item.update(extra)
        checks.append(item)
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")

    # 1. Schema check
    schema_ok = SCHEMA_PATH.exists() and SCHEMA_PATH.stat().st_size > 0
    if schema_ok:
        schema_data = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
        schema_ok = "properties" in schema_data and "kind" in schema_data["properties"]
    record("spkg_schema_valid", schema_ok, str(SCHEMA_PATH))

    with tempfile.TemporaryDirectory(prefix="aryo_art_proof_") as td:
        tmp = Path(td)
        key_prefix = str(tmp / "proof_dev")
        rc, out, err = _run([PACK_BIN, "keygen", key_prefix])
        priv_pem = Path(key_prefix + "_private.pem")
        pub_pem = Path(key_prefix + "_public.pem")
        priv_mode = oct(priv_pem.stat().st_mode & 0o777) if priv_pem.exists() else "missing"
        record("ed25519_keygen_0600", rc == 0 and priv_mode == "0o600", f"rc={rc} priv_mode={priv_mode}")
        if rc != 0:
            print(err)
            return 1

        # Keep only the public key inside ~/.sentinel/pki/certs/
        installed_pub = root / ObjectClass.PKI_CERTS.value / "proof_catalog_ed25519_public.pem"
        shutil.copy2(pub_pem, installed_pub)

        spkg_installed = root / ObjectClass.SPKG_INSTALLED.value
        spkg_staging = root / ObjectClass.SPKG_STAGING.value
        spkg_manifest_list: list[dict[str, Any]] = []

        # 2. Build, sign, verify, and 1-byte tamper-test 12 real .spkg containers
        for spec in SPKG_PROOF_SPECS:
            name = spec["name"]
            m_path = tmp / f"{name}.manifest.json"
            p_path = tmp / f"{name}.payload.bin"
            s_path = tmp / f"{name}.src.txt"
            t_path = tmp / f"{name}.testvec.bin"

            manifest = {
                "id": spec["id"],
                "name": name,
                "version": "1.0.0",
                "kind": spec["kind"],
                "tier": spec["tier"],
                "author": "Kamran Saberifard",
                "affiliation": "Department of Computer Engineering, Mehr Astan University, Astaneh-ye Ashrafiyeh, Iran",
                "target_protocol": spec["proto"],
                "default_port": spec["port"],
                "created_utc": utc_now,
            }
            m_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
            p_path.write_bytes(f"ARYO_PAYLOAD:{spec['kind']}:{name}:{utc_now}".encode("utf-8"))
            s_path.write_text(f"-- Auditable source descriptor for {name} ({spec['kind']})\n", encoding="utf-8")
            t_path.write_bytes(b"\x00\x01\x00\x00\x00\x06\x01\x05\x00\x10\xff\x00")

            staged_spkg = spkg_staging / f"{name}.spkg"
            inst_spkg = spkg_installed / f"{name}.spkg"

            rc_pk, _o, e_pk = _run([
                ART_BIN, "pack-raw", str(priv_pem), str(spec["tier"]),
                str(m_path), str(p_path), str(s_path), str(t_path), str(staged_spkg),
            ])
            rc_vf, _ov, e_vf = _run([ART_BIN, "verify", str(pub_pem), str(staged_spkg)]) if rc_pk == 0 else (1, "", e_pk)

            # 1-byte tamper test (must reject!)
            tamper_ok = False
            if rc_vf == 0 and staged_spkg.exists():
                bad_spkg = tmp / f"{name}.tampered.spkg"
                raw = bytearray(staged_spkg.read_bytes())
                raw[len(raw) - 1] ^= 0x01
                bad_spkg.write_bytes(bytes(raw))
                rc_bad, _ob, _eb = _run([ART_BIN, "verify", str(pub_pem), str(bad_spkg)])
                tamper_ok = (rc_bad != 0)

            ok = (rc_pk == 0 and rc_vf == 0 and tamper_ok)
            if ok:
                shutil.copy2(staged_spkg, inst_spkg)
                spkg_manifest_list.append({
                    "name": name,
                    "kind": spec["kind"],
                    "tier": spec["tier"],
                    "bytes": inst_spkg.stat().st_size,
                    "sha256": _sha256_file(inst_spkg),
                })
            record(f"spkg:{name}", ok, f"pack={rc_pk} verify={rc_vf} tamper_rejected={tamper_ok}", {"err": e_vf if not ok else ""})

        # 3. Signed .splugin container via hardened sentinel-plugin-pack
        splugin_m = tmp / "proof_splugin.manifest.json"
        splugin_p = tmp / "proof_splugin.lua"
        splugin_out = spkg_installed / "proof_lua_guard.splugin"
        splugin_m.write_text(json.dumps({"id": "org.aryorithm.splugin.proof", "name": "proof_lua_guard", "version": "1.0.0", "tier": "lua"}, indent=2), encoding="utf-8")
        splugin_p.write_text("function Rule.inspect(pkt) return 0 end\n", encoding="utf-8")
        rc_sp, _, _ = _run([PACK_BIN, "pack", str(priv_pem), "2", str(splugin_m), str(splugin_p), str(splugin_out)])
        rc_sv, _, _ = _run([PACK_BIN, "verify", str(pub_pem), str(splugin_out)]) if rc_sp == 0 else (1, "", "")
        bad_spl = tmp / "proof_bad.splugin"
        if rc_sv == 0:
            b = bytearray(splugin_out.read_bytes())
            b[-1] ^= 0x01
            bad_spl.write_bytes(bytes(b))
        rc_sb, _, _ = _run([PACK_BIN, "verify", str(pub_pem), str(bad_spl)]) if rc_sv == 0 else (0, "", "")
        record("splugin_sign_verify_tamper", rc_sp == 0 and rc_sv == 0 and rc_sb != 0, f"pack={rc_sp} verify={rc_sv} tamper_rc={rc_sb}")

        # 4. Real .slab (0x534C4142) vaults across all 3 SLAB ObjectClasses
        csv_in = tmp / "telemetry_proof.csv"
        rows = []
        for i in range(24):
            rows.append(",".join(f"{(i * 0.05 + j * 0.01):.4f}" for j in range(8)))
        csv_in.write_text("\n".join(rows) + "\n", encoding="utf-8")
        for cls_obj, fname in [
            (ObjectClass.SLAB_EXPERIMENT, "exp_option_a_hvdc_proof.slab"),
            (ObjectClass.SLAB_BENCHMARK, "bench_option_a_century_proof.slab"),
            (ObjectClass.SLAB_TRAJECTORY, "traj_option_a_rk4_proof.slab"),
        ]:
            dest = root / cls_obj.value / fname
            rc_sc, _, _ = _run([ART_BIN, "slab", "convert", str(csv_in), str(dest), "8"])
            rc_svf, _, _ = _run([ART_BIN, "slab", "verify", str(dest)]) if rc_sc == 0 else (1, "", "")
            record(f"slab:{cls_obj.name}", rc_sc == 0 and rc_svf == 0, f"{dest.name} bytes={dest.stat().st_size if dest.exists() else 0}")

        # 5. Real signed .spcap containers
        pcap_in = tmp / "proof_capture.pcap"
        _make_minimal_pcap(pcap_in)
        pcap_manifest = tmp / "pcap_manifest.json"
        pcap_manifest.write_text(json.dumps({"id": "org.aryorithm.pcap.proof", "name": "proof_capture", "version": "1.0.0"}, indent=2), encoding="utf-8")
        for idx in (1, 2):
            spcap_out = root / ObjectClass.ARTIFACT_PCAP.value / f"proof_signed_capture_0{idx}.spcap"
            rc_pc, _, e_pc = _run([ART_BIN, "pcap", "pack", str(priv_pem), str(pcap_manifest), str(pcap_in), str(spcap_out)])
            record(f"spcap_0{idx}", rc_pc == 0 and spcap_out.exists(), f"{spcap_out.name} bytes={spcap_out.stat().st_size if spcap_out.exists() else 0} {e_pc[:80]}")

        # 6. .blueprint DAG descriptors (apparatus & tsn)
        bp_app = root / ObjectClass.BLUEPRINT_APPARATUS.value / "bp_hvdc_option_a_apparatus.blueprint"
        bp_tsn = root / ObjectClass.BLUEPRINT_TSN.value / "bp_ethercat_tsn_profile.blueprint"
        bp_app.write_text(json.dumps({"kind": "apparatus_blueprint", "version": "1.0.0", "cartridge": "ics-guard", "pillars": ["P02", "P31", "P37", "P41", "P74"], "created_utc": utc_now}, indent=2), encoding="utf-8")
        bp_tsn.write_text(json.dumps({"kind": "tsn_blueprint", "version": "1.0.0", "cartridge": "motion-guard", "pillars": ["P14", "P25", "P89"], "ethertype": "0x88A4", "created_utc": utc_now}, indent=2), encoding="utf-8")
        record("blueprints_apparatus_tsn", bp_app.exists() and bp_tsn.exists(), "2 blueprints written")

        # 7. Scenario snapshot manifest (referencing verified 79-90 suite)
        snap_path = root / ObjectClass.SCENARIO_SNAPSHOT.value / "snapshot_option_a_79_90_2026_12_25.json"
        snap_path.write_text(json.dumps({"snapshot": "option_a_79_90", "report_ref": "/home/kami/sentinel-matrix/shared/logs/option_a_docker_suite_report.json", "created_utc": utc_now}, indent=2), encoding="utf-8")
        record("scenario_snapshot_manifest", snap_path.exists(), snap_path.name)

        # 8. Forge checkpoint pointer manifest (no large model duplication)
        forge_ptr = root / ObjectClass.MODEL_FORGE.value / "checkpoint_trism_offline_ref.manifest.json"
        trism_model = Path("/home/kami/blackbox-sentinel/build/models/model.onnx")
        forge_ptr.write_text(json.dumps({"kind": "onnx_checkpoint_ref", "source_path": str(trism_model), "exists": trism_model.exists(), "bytes": trism_model.stat().st_size if trism_model.exists() else 0, "created_utc": utc_now}, indent=2), encoding="utf-8")
        record("model_forge_checkpoint_ref", forge_ptr.exists(), forge_ptr.name)

        # 9. P45 Shamir .pshard 2-of-3 custody proof (zeroized afterward)
        sec_file = tmp / "p45_secret.bin"
        sec_bytes = b"ARYORITHM-ARTIFACT-PROOF-P45-SHAMIR-2026"
        sec_file.write_bytes(sec_bytes)
        p45_pref = tmp / "p45_key"
        rc_s1, _, _ = _run([SHAMIR_BIN, "split", "2", "3", str(sec_file), str(p45_pref)])
        out_ok = tmp / "p45_rec.bin"
        rc_s2, _, _ = _run([SHAMIR_BIN, "reconstruct", str(out_ok), f"{p45_pref}.s1.pshard", f"{p45_pref}.s3.pshard"])
        s2_bad = tmp / "p45_bad.pshard"
        s2_raw = bytearray(Path(f"{p45_pref}.s2.pshard").read_bytes())
        s2_raw[len(s2_raw) // 2] ^= 0x01
        s2_bad.write_bytes(bytes(s2_raw))
        rc_s3, _, _ = _run([SHAMIR_BIN, "reconstruct", str(tmp / "p45_bad_out.bin"), f"{p45_pref}.s1.pshard", str(s2_bad)])
        rc_s4, _, _ = _run([SHAMIR_BIN, "zeroize", str(sec_file)])
        p45_ok = (rc_s1 == 0 and rc_s2 == 0 and out_ok.exists() and out_ok.read_bytes() == sec_bytes and rc_s3 != 0 and rc_s4 == 0)
        record("pshard_p45_lifecycle", p45_ok, f"split={rc_s1} rec={rc_s2} tamper_rc={rc_s3} zeroize={rc_s4}")

        # 10. Lightweight .aryopack portability bundle (verified SHA-256)
        aryopack_path = root / ObjectClass.ARTIFACT_DOWNLOAD.value / "aryorithm_proof_bundle_2026_12_25.aryopack"
        with tarfile.open(aryopack_path, "w:gz") as tf:
            for item in spkg_installed.glob("*.spkg"):
                tf.add(item, arcname=f"spkg/{item.name}")
            tf.add(bp_app, arcname=f"blueprints/{bp_app.name}")
            tf.add(bp_tsn, arcname=f"blueprints/{bp_tsn.name}")
            tf.add(snap_path, arcname=f"scenarios/{snap_path.name}")
        ap_sha = _sha256_file(aryopack_path)
        record("aryopack_proof_bundle", aryopack_path.exists() and aryopack_path.stat().st_size > 0, f"{aryopack_path.name} bytes={aryopack_path.stat().st_size} sha256={ap_sha[:16]}...")

        # 11. Zeroize temporary private key cleanly before leaving TemporaryDirectory
        _run([SHAMIR_BIN, "zeroize", str(priv_pem)])

    # 12. Verify existing PKI CA cert (read-only)
    ca_certs = list((root / ObjectClass.PKI_CA.value).glob("*.crt"))
    if ca_certs:
        rc_ca, out_ca, _ = _run(["openssl", "x509", "-in", str(ca_certs[0]), "-noout", "-subject"])
        record("pki_ca_cert_valid", rc_ca == 0, out_ca[:100])
    else:
        record("pki_ca_cert_valid", False, "no CA .crt found in pki/ca")

    # 13. Full live inventory snapshot across all 23 ObjectClass directories
    inv = {}
    for obj in ObjectClass:
        d = root / obj.value
        files = [p for p in d.rglob("*") if p.is_file()] if d.exists() else []
        inv[obj.name] = {"path": obj.value, "files": len(files), "bytes": sum(p.stat().st_size for p in files)}

    passed = sum(1 for c in checks if c["status"] == "PASS")
    failed = sum(1 for c in checks if c["status"] == "FAIL")

    ledger = {
        "suite": "aryorithm-ecosystem-artifact-proof-catalog",
        "timestamp_utc": utc_now,
        "author": "Kamran Saberifard, Department of Computer Engineering, Mehr Astan University, Astaneh-ye Ashrafiyeh, Iran",
        "summary": {"total_checks": len(checks), "pass": passed, "fail": failed},
        "spkg_packages_installed": spkg_manifest_list,
        "object_class_inventory": inv,
        "checks": checks,
    }
    LEDGER_OUT.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_OUT.write_text(json.dumps(ledger, indent=2), encoding="utf-8")

    print(f"\n=== ARTIFACT PROOF SUMMARY: PASS={passed} FAIL={failed} | Ledger: {LEDGER_OUT} ===")
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    sys.exit(main())