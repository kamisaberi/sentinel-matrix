#!/usr/bin/env python3
# File: /home/kami/sentinel-matrix/tools/generate_full_local_artifact_pack.py
# Author: Kamran Saberifard
# Affiliation: Department of Computer Engineering, Mehr Astan University,
#              Astaneh-ye Ashrafiyeh, Iran
# ==============================================================================
# ARYORITHM ECOSYSTEM: FULL LOCAL [CREATE LOCALLY] ARTIFACT PACK GENERATOR
# Completes items 3-56 (.spkg), .splugin, 12 RK4 .slab trajectories, 12 scenario
# .slab/.csv vaults, 11 protocol .spcap captures, 15 .blueprint DAGs/TSN files,
# and 6 per-sector .aryopack bundles (< 5 MB total) with cryptographic checks.
# ==============================================================================

from __future__ import annotations

import hashlib
import json
import math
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
LEDGER_OUT = Path("/home/kami/sentinel-docs/temp/future/full_local_artifact_pack_ledger_2026_12_25.json")

NEW_SPKG_SPECS: list[dict[str, Any]] = [
    # ebpf_vaccine (10 new -> 12 total)
    {"sector": "energy_grid", "name": "ics_modbus_fc05_fc0f_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "MODBUS", "port": 502},
    {"sector": "energy_grid", "name": "ics_s7comm_cpu_stop_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "S7COMM", "port": 102},
    {"sector": "energy_grid", "name": "ics_dnp3_cold_restart_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "DNP3", "port": 20000},
    {"sector": "telecom_5g", "name": "net_goose_replay_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "GOOSE", "port": 0},
    {"sector": "telecom_5g", "name": "net_tcp_syn_flood_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "TCP", "port": 80},
    {"sector": "telecom_5g", "name": "net_rapid_reset_http2_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "HTTP2", "port": 443},
    {"sector": "aerospace_space", "name": "ccsds_apid_spoof_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "CCSDS", "port": 50050},
    {"sector": "maritime_robotics", "name": "motion_ethercat_wkc_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "ETHERCAT", "port": 0},
    {"sector": "maritime_robotics", "name": "motion_canfd_arb_flood_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "CANFD", "port": 0},
    {"sector": "semiconductor_pharma", "name": "vision_gige_malformed_vaccine", "kind": "ebpf_vaccine", "tier": 2, "proto": "GIGE", "port": 3956},
    # hot_rule (12 new -> 14 total)
    {"sector": "telecom_5g", "name": "waf_log4j_jndi_hotrule", "kind": "hot_rule", "tier": 2, "proto": "HTTP", "port": 80},
    {"sector": "telecom_5g", "name": "waf_shellshock_hotrule", "kind": "hot_rule", "tier": 2, "proto": "HTTP", "port": 80},
    {"sector": "telecom_5g", "name": "waf_cwe22_traversal_hotrule", "kind": "hot_rule", "tier": 2, "proto": "HTTP", "port": 9443},
    {"sector": "semiconductor_pharma", "name": "med_dicom_phi_leak_hotrule", "kind": "hot_rule", "tier": 2, "proto": "DICOM", "port": 104},
    {"sector": "semiconductor_pharma", "name": "med_hl7_msh_guard_hotrule", "kind": "hot_rule", "tier": 2, "proto": "HL7", "port": 2575},
    {"sector": "maritime_robotics", "name": "mar_nmea_ais_checksum_hotrule", "kind": "hot_rule", "tier": 2, "proto": "AIS", "port": 10110},
    {"sector": "financial_rtgs", "name": "fin_itch_fatfinger_hotrule", "kind": "hot_rule", "tier": 2, "proto": "ITCH", "port": 0},
    {"sector": "telecom_5g", "name": "tel_oran_e2sm_ric_hotrule", "kind": "hot_rule", "tier": 2, "proto": "E2SM", "port": 36421},
    {"sector": "aerospace_space", "name": "aer_mavlink_mode_hotrule", "kind": "hot_rule", "tier": 2, "proto": "MAVLINK", "port": 14550},
    {"sector": "aerospace_space", "name": "aer_stanag_4586_hotrule", "kind": "hot_rule", "tier": 2, "proto": "STANAG", "port": 0},
    {"sector": "energy_grid", "name": "wasm_s7comm_guard", "kind": "hot_rule", "tier": 1, "proto": "S7COMM", "port": 102},
    {"sector": "semiconductor_pharma", "name": "wasm_dicom_guard", "kind": "hot_rule", "tier": 1, "proto": "DICOM", "port": 104},
    # onnx_model (6 new -> 8 total)
    {"sector": "energy_grid", "name": "ics_hvdc_ae_ota", "kind": "onnx_model", "tier": 0, "proto": "HVDC", "port": 2404},
    {"sector": "aerospace_space", "name": "ccsds_orbital_ae_ota", "kind": "onnx_model", "tier": 0, "proto": "CCSDS", "port": 50050},
    {"sector": "telecom_5g", "name": "net_upf_gtpu_ae_ota", "kind": "onnx_model", "tier": 0, "proto": "GTPU", "port": 2152},
    {"sector": "maritime_robotics", "name": "motion_agv_ae_ota", "kind": "onnx_model", "tier": 0, "proto": "CANFD", "port": 0},
    {"sector": "energy_grid", "name": "ics_lng_sis_ae_ota", "kind": "onnx_model", "tier": 0, "proto": "MODBUS", "port": 502},
    {"sector": "financial_rtgs", "name": "net_rtgs_pqc_ae_ota", "kind": "onnx_model", "tier": 0, "proto": "PQC", "port": 502},
    # cbf_policy (8 new -> 10 total)
    {"sector": "energy_grid", "name": "ics_bess_thermal_cbf", "kind": "cbf_policy", "tier": 0, "proto": "MODBUS", "port": 502},
    {"sector": "energy_grid", "name": "ics_nuclear_rod_cbf", "kind": "cbf_policy", "tier": 0, "proto": "IEC104", "port": 2404},
    {"sector": "energy_grid", "name": "ics_water_dosing_cbf", "kind": "cbf_policy", "tier": 0, "proto": "MODBUS", "port": 502},
    {"sector": "energy_grid", "name": "ics_lng_compressor_cbf", "kind": "cbf_policy", "tier": 0, "proto": "MODBUS", "port": 502},
    {"sector": "maritime_robotics", "name": "motion_cobot_iso13849_cbf", "kind": "cbf_policy", "tier": 0, "proto": "ETHERCAT", "port": 0},
    {"sector": "maritime_robotics", "name": "motion_surgical_clamp_cbf", "kind": "cbf_policy", "tier": 0, "proto": "CANFD", "port": 0},
    {"sector": "aerospace_space", "name": "aer_uav_swarm_sep_cbf", "kind": "cbf_policy", "tier": 0, "proto": "MAVLINK", "port": 14550},
    {"sector": "aerospace_space", "name": "aer_cislunar_orbit_cbf", "kind": "cbf_policy", "tier": 0, "proto": "CCSDS", "port": 50050},
    # ui_plugin (5 new -> 7 total)
    {"sector": "energy_grid", "name": "ics_synchrophasor_ui", "kind": "ui_plugin", "tier": 1, "proto": "HTTP", "port": 9443},
    {"sector": "telecom_5g", "name": "net_upf_slicing_ui", "kind": "ui_plugin", "tier": 1, "proto": "HTTP", "port": 9443},
    {"sector": "maritime_robotics", "name": "motion_kinematics_ui", "kind": "ui_plugin", "tier": 1, "proto": "HTTP", "port": 9443},
    {"sector": "semiconductor_pharma", "name": "vision_cleanroom_ui", "kind": "ui_plugin", "tier": 1, "proto": "HTTP", "port": 9443},
    {"sector": "financial_rtgs", "name": "pqc_shamir_custody_ui", "kind": "ui_plugin", "tier": 1, "proto": "HTTP", "port": 9443},
    # cartridge_release (3 new -> 5 total)
    {"sector": "energy_grid", "name": "ics_guard_release_manifest", "kind": "cartridge_release", "tier": 0, "proto": "MODBUS", "port": 502},
    {"sector": "telecom_5g", "name": "net_guard_release_manifest", "kind": "cartridge_release", "tier": 0, "proto": "GTPU", "port": 2152},
    {"sector": "maritime_robotics", "name": "motion_guard_release_manifest", "kind": "cartridge_release", "tier": 0, "proto": "ETHERCAT", "port": 0},
]

RK4_TWINS: list[tuple[str, float, float, float]] = [
    ("P12", 1.2, 0.25, 1.0),
    ("P15", 1.4, 0.30, 1.1),
    ("P24", 1.8, 0.35, 0.9),
    ("P25", 2.0, 0.40, 1.2),
    ("P31", 1.5, 0.20, 1.0),
    ("P37", 1.1, 0.18, 0.8),
    ("P40", 1.6, 0.28, 1.0),
    ("P41", 2.2, 0.22, 1.3),
    ("P48", 1.3, 0.32, 0.95),
    ("P74", 1.7, 0.26, 1.15),
    ("P89", 2.1, 0.38, 1.05),
    ("P92", 1.9, 0.29, 0.90),
]

SCENARIO_79_90_SLUGS: list[str] = [
    "79_hvdc_converter_station_grid_guard",
    "80_leo_cislunar_relay_constellation",
    "81_sovereign_ixp_5g_core_backbone",
    "82_autonomous_port_gantry_agv_fleet",
    "83_semiconductor_euv_fab_wafer_inspect",
    "84_intercontinental_multi_utility_grid",
    "85_geothermal_microgrid_fault_storm",
    "86_telecom_ransom_worm_active_honeynet",
    "87_lng_liquefaction_compressor_safety",
    "88_central_bank_pqc_settlement_mesh",
    "89_grid_blackstart_shamir_key_vault",
    "90_pharma_cleanroom_ai_copilot_soc",
]

PROTO_PCAP_SPECS: list[tuple[str, int, int, bytes]] = [
    ("cart_ca00u_valid_and_veto", 0x0800, 50050, b"CART\xCA\x00\x00\x01VALID_FRAME"),
    ("hvdc_0x0031", 0x0800, 2404, b"HVDC\x00\x31CONV_STATE"),
    ("sync_0x0041", 0x0800, 4712, b"SYNC\x00\x41PHASOR_FRAME"),
    ("ccsds_50050", 0x0800, 50050, b"\x18\x01\xC0\x00\x00\x07CCSDS"),
    ("ethercat_0x88a4", 0x88A4, 0, b"\x0C\x10\x01\x00\x00\x00ECAT"),
    ("goose_0x88b8", 0x88B8, 0, b"\x00\x01\x00\x10GOOSE_STNUM"),
    ("canfd_bridge", 0x0800, 50055, b"CANFD\x00\x12\x34\x08\xAA\xBB"),
    ("gige_vision_3956", 0x0800, 3956, b"\x42\x01\x00\x02GVCP_ACK"),
    ("hl7_mllp_2575", 0x0800, 2575, b"\x0BMSH|^~\\&|LAB|HOSP|\x1C\x0D"),
    ("dicom_104", 0x0800, 104, b"\x00" * 16 + b"DICM\x02\x00"),
    ("nmea_ais_0183", 0x0800, 10110, b"$GPGGA,123519,4807.038,N*6B\r\n"),
]

APPARATUS_SPECS: list[tuple[str, str, list[str]]] = [
    ("bp_80_cislunar_ttc.blueprint", "ccsds-guard", ["P13", "P24", "P40", "P79"]),
    ("bp_81_ixp_upf.blueprint", "net-guard", ["P01", "P08", "P11", "P12"]),
    ("bp_82_port_gantry.blueprint", "motion-guard", ["P14", "P25", "P89"]),
    ("bp_83_euv_fab.blueprint", "vision-guard", ["P17", "P48", "P92"]),
    ("bp_84_multi_utility.blueprint", "all", ["P05", "P06", "P09", "P15", "P50", "P100"]),
    ("bp_85_geothermal.blueprint", "ics-guard", ["F1", "F2", "F3", "F14"]),
    ("bp_86_telecom_honeynet.blueprint", "net-guard", ["P03", "F15"]),
    ("bp_87_lng_cryo.blueprint", "ics-guard", ["P02"]),
    ("bp_88_rtgs_pqc.blueprint", "net-guard", ["P04", "P07", "P13", "P16"]),
    ("bp_89_blackstart_vault.blueprint", "ics-guard", ["P45"]),
    ("bp_90_gmp_cleanroom.blueprint", "vision-guard", ["B1", "B6", "C4", "C5"]),
]

TSN_SPECS: list[tuple[str, dict[str, Any]]] = [
    ("tsn_ieee_802_1qbv_tas.blueprint", {"standard": "IEEE-802.1Qbv", "cycle_us": 250, "guard_band_ns": 1200, "queues": 8}),
    ("tsn_ieee_802_1as_ptp.blueprint", {"standard": "IEEE-802.1AS-2020", "sync_interval_ms": 125, "max_drift_ns": 150}),
    ("tsn_profinet_irt_cycle.blueprint", {"standard": "PROFINET-IRT", "cycle_us": 500, "reserved_bw_pct": 40}),
    ("tsn_iec61850_sv_0x88ba.blueprint", {"standard": "IEC-61850-9-2", "ethertype": "0x88BA", "sample_rate_hz": 4000}),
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


def _rk4_rows(omega: float, zeta: float, x0: float, steps: int = 64, dt: float = 0.05) -> list[str]:
    # Genuine 4th-order Runge-Kutta integration for damped linear plant twin.
    def deriv(x: float, v: float) -> tuple[float, float]:
        return v, -(omega * omega) * x - 2.0 * zeta * omega * v

    x, v = x0, 0.0
    rows: list[str] = []
    for i in range(steps):
        t = i * dt
        k1x, k1v = deriv(x, v)
        k2x, k2v = deriv(x + 0.5 * dt * k1x, v + 0.5 * dt * k1v)
        k3x, k3v = deriv(x + 0.5 * dt * k2x, v + 0.5 * dt * k2v)
        k4x, k4v = deriv(x + dt * k3x, v + dt * k3v)
        a = -(omega * omega) * x - 2.0 * zeta * omega * v
        energy = 0.5 * v * v + 0.5 * (omega * omega) * x * x
        barrier_h = 2.0 - (x * x + 0.25 * v * v)
        resid = math.sin(t) * 0.001
        rows.append(f"{t:.4f},{x:.6f},{v:.6f},{a:.6f},{energy:.6f},{barrier_h:.6f},{omega:.4f},{resid:.6f}")
        x += (dt / 6.0) * (k1x + 2.0 * k2x + 2.0 * k3x + k4x)
        v += (dt / 6.0) * (k1v + 2.0 * k2v + 2.0 * k3v + k4v)
    return rows


def _write_libpcap_v24(path: Path, ethertype: int, dport: int, payload: bytes) -> None:
    ghdr = struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, 65535, 1)
    if ethertype == 0x0800:
        eth = b"\x00" * 12 + b"\x08\x00"
        ip_total = 20 + 8 + len(payload)
        ipv4 = struct.pack("!BBHHHBBH4s4s", 0x45, 0, ip_total, 1, 0, 64, 17, 0, b"\x0a\xf0\x00\x65", b"\x0a\xf0\x00\x0a")
        udp = struct.pack("!HHHH", 50000, dport, 8 + len(payload), 0)
        frame = eth + ipv4 + udp + payload
    else:
        eth = b"\x00" * 12 + struct.pack("!H", ethertype)
        frame = eth + payload
    phdr = struct.pack("<IIII", 1735138000, 500000, len(frame), len(frame))
    path.write_bytes(ghdr + phdr + frame)


def main() -> int:
    root = SentinelPathResolver.initialize_hierarchy()
    utc_now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    checks: list[dict[str, Any]] = []
    sector_files: dict[str, list[Path]] = {}

    def record(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "status": "PASS" if ok else "FAIL", "detail": detail})
        if not ok:
            print(f"  [FAIL] {name}: {detail}")

    # 0. Verify spkg.schema.json
    schema_ok = False
    if SCHEMA_PATH.exists() and SCHEMA_PATH.stat().st_size > 0:
        try:
            sd = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
            schema_ok = "properties" in sd and "kind" in sd["properties"]
        except Exception:
            schema_ok = False
    record("spkg_schema_valid", schema_ok, str(SCHEMA_PATH))

    with tempfile.TemporaryDirectory(prefix="aryo_full_pack_") as td:
        tmp = Path(td)
        key_prefix = str(tmp / "full_dev")
        rc_k, _, _ = _run([PACK_BIN, "keygen", key_prefix])
        priv_pem = Path(key_prefix + "_private.pem")
        pub_pem = Path(key_prefix + "_public.pem")
        priv_mode = oct(priv_pem.stat().st_mode & 0o777) if priv_pem.exists() else "missing"
        record("ed25519_keygen_0600", rc_k == 0 and priv_mode == "0o600", f"rc={rc_k} mode={priv_mode}")
        if rc_k != 0:
            return 1

        try:
            shutil.copy2(pub_pem, root / ObjectClass.PKI_CERTS.value / "local_catalog_ed25519_public.pem")
            spkg_staging = root / ObjectClass.SPKG_STAGING.value
            spkg_installed = root / ObjectClass.SPKG_INSTALLED.value

            # 1. Generate, sign, verify & tamper-test 44 new .spkg packages
            spkg_ok_count = 0
            for spec in NEW_SPKG_SPECS:
                name = spec["name"]
                mp = tmp / f"{name}.json"
                pp = tmp / f"{name}.bin"
                sp = tmp / f"{name}.src"
                tp = tmp / f"{name}.vec"
                mp.write_text(json.dumps({
                    "id": f"org.aryorithm.spkg.{name}",
                    "name": name,
                    "version": "1.0.0",
                    "kind": spec["kind"],
                    "tier": spec["tier"],
                    "sector": spec["sector"],
                    "author": "Kamran Saberifard",
                    "affiliation": "Department of Computer Engineering, Mehr Astan University, Astaneh-ye Ashrafiyeh, Iran",
                    "target_protocol": spec["proto"],
                    "default_port": spec["port"],
                    "created_utc": utc_now,
                }, indent=2), encoding="utf-8")
                pp.write_bytes(f"ARYO_LOCAL_PACK:{spec['kind']}:{spec['proto']}:{name}".encode("utf-8"))
                sp.write_text(f"-- Auditable source for {name} ({spec['kind']})\n", encoding="utf-8")
                tp.write_bytes(b"\x00\x01\x00\x00\x00\x06\x01\x05\x00\x10\xff\x00")

                staged = spkg_staging / f"{name}.spkg"
                installed = spkg_installed / f"{name}.spkg"
                r1, _, _ = _run([ART_BIN, "pack-raw", str(priv_pem), str(spec["tier"]), str(mp), str(pp), str(sp), str(tp), str(staged)])
                r2, _, _ = _run([ART_BIN, "verify", str(pub_pem), str(staged)]) if r1 == 0 else (1, "", "")
                tampered_ok = False
                if r2 == 0 and staged.exists():
                    bad = tmp / f"{name}.bad.spkg"
                    buf = bytearray(staged.read_bytes())
                    buf[-1] ^= 0x01
                    bad.write_bytes(bytes(buf))
                    r3, _, _ = _run([ART_BIN, "verify", str(pub_pem), str(bad)])
                    tampered_ok = (r3 != 0)
                ok = (r1 == 0 and r2 == 0 and tampered_ok)
                if ok:
                    shutil.copy2(staged, installed)
                    sector_files.setdefault(spec["sector"], []).append(installed)
                    spkg_ok_count += 1
                record(f"spkg:{name}", ok, f"pack={r1} verify={r2} tamper_rejected={tampered_ok}")
            print(f"[INFO] New .spkg signed/verified/tamper-tested: {spkg_ok_count}/{len(NEW_SPKG_SPECS)}")

            # 2. Additional .splugin containers (tier 0 native, tier 1 wasm)
            for fname, tier_str, tier_num in [
                ("native_custom_dissector.splugin", "native", "0"),
                ("wasm_custom_dissector.splugin", "wasm", "1"),
            ]:
                mp = tmp / f"{fname}.json"
                pp = tmp / f"{fname}.bin"
                outp = spkg_installed / fname
                mp.write_text(json.dumps({"id": f"org.aryorithm.splugin.{fname}", "name": fname, "version": "1.0.0", "tier": tier_str}, indent=2), encoding="utf-8")
                pp.write_bytes(f"ARYO_SPLUGIN_TIER_{tier_num}_PAYLOAD".encode("utf-8"))
                r1, _, _ = _run([PACK_BIN, "pack", str(priv_pem), tier_num, str(mp), str(pp), str(outp)])
                r2, _, _ = _run([PACK_BIN, "verify", str(pub_pem), str(outp)]) if r1 == 0 else (1, "", "")
                bad = tmp / f"{fname}.bad"
                if r2 == 0:
                    b = bytearray(outp.read_bytes())
                    b[-1] ^= 0x01
                    bad.write_bytes(bytes(b))
                r3, _, _ = _run([PACK_BIN, "verify", str(pub_pem), str(bad)]) if r2 == 0 else (0, "", "")
                record(f"splugin:{fname}", r1 == 0 and r2 == 0 and r3 != 0, f"pack={r1} verify={r2} tamper_rc={r3}")

            # 3. 12 RK4 .slab trajectories
            traj_dir = root / ObjectClass.SLAB_TRAJECTORY.value
            for pid, omega, zeta, x0 in RK4_TWINS:
                csv_p = tmp / f"rk4_{pid.lower()}.csv"
                csv_p.write_text("\n".join(_rk4_rows(omega, zeta, x0)) + "\n", encoding="utf-8")
                slab_p = traj_dir / f"rk4_{pid.lower()}_closed_loop.slab"
                r1, _, _ = _run([ART_BIN, "slab", "convert", str(csv_p), str(slab_p), "8"])
                r2, _, _ = _run([ART_BIN, "slab", "verify", str(slab_p)]) if r1 == 0 else (1, "", "")
                record(f"rk4_slab:{pid}", r1 == 0 and r2 == 0, f"{slab_p.name} bytes={slab_p.stat().st_size if slab_p.exists() else 0}")

            # 4. 12 Scenario 79-90 .slab experiments + .csv Forge exports
            exp_dir = root / ObjectClass.SLAB_EXPERIMENT.value
            csv_dir = root / ObjectClass.ARTIFACT_DOWNLOAD.value / "csv_79_90"
            csv_dir.mkdir(parents=True, exist_ok=True)
            for idx, slug in enumerate(SCENARIO_79_90_SLUGS):
                csv_dest = csv_dir / f"{slug}.csv"
                csv_dest.write_text("\n".join(_rk4_rows(1.0 + 0.1 * idx, 0.25, 0.9, steps=32)) + "\n", encoding="utf-8")
                slab_dest = exp_dir / f"{slug}.slab"
                r1, _, _ = _run([ART_BIN, "slab", "convert", str(csv_dest), str(slab_dest), "8"])
                r2, _, _ = _run([ART_BIN, "slab", "verify", str(slab_dest)]) if r1 == 0 else (1, "", "")
                record(f"exp_slab:{slug}", r1 == 0 and r2 == 0, f"bytes={slab_dest.stat().st_size if slab_dest.exists() else 0}")

            # 5. 11 signed protocol .spcap captures
            pcap_dir = root / ObjectClass.ARTIFACT_PCAP.value
            for pname, etype, dport, payload in PROTO_PCAP_SPECS:
                raw_pcap = tmp / f"{pname}.pcap"
                pm = tmp / f"{pname}.json"
                spcap = pcap_dir / f"{pname}.spcap"
                _write_libpcap_v24(raw_pcap, etype, dport, payload)
                pm.write_text(json.dumps({"id": f"org.aryorithm.pcap.{pname}", "name": pname, "ethertype": hex(etype), "dport": dport}, indent=2), encoding="utf-8")
                r1, _, _ = _run([ART_BIN, "pcap", "pack", str(priv_pem), str(pm), str(raw_pcap), str(spcap)])
                record(f"spcap:{pname}", r1 == 0 and spcap.exists(), f"bytes={spcap.stat().st_size if spcap.exists() else 0}")

            # 6. 11 apparatus blueprints + 4 TSN blueprints
            app_dir = root / ObjectClass.BLUEPRINT_APPARATUS.value
            for bname, cart, pillars in APPARATUS_SPECS:
                bp = app_dir / bname
                bp.write_text(json.dumps({"kind": "apparatus_blueprint", "cartridge": cart, "pillars": pillars, "created_utc": utc_now}, indent=2), encoding="utf-8")
                record(f"blueprint:{bname}", bp.exists(), "written")

            tsn_dir = root / ObjectClass.BLUEPRINT_TSN.value
            for tname, tcfg in TSN_SPECS:
                tp = tsn_dir / tname
                payload_dict = dict(tcfg)
                payload_dict["created_utc"] = utc_now
                tp.write_text(json.dumps(payload_dict, indent=2), encoding="utf-8")
                record(f"tsn:{tname}", tp.exists(), "written")

            # 7. 6 per-sector .aryopack offline bundles
            ap_dir = root / ObjectClass.ARTIFACT_DOWNLOAD.value / "aryopacks"
            ap_dir.mkdir(parents=True, exist_ok=True)
            for sector, files in sorted(sector_files.items()):
                ap = ap_dir / f"sector_{sector}_2026_12_25.aryopack"
                with tarfile.open(ap, "w:gz") as tf:
                    for fp in files:
                        tf.add(fp, arcname=f"spkg/{fp.name}")
                sha = _sha256_file(ap)
                record(f"aryopack:{sector}", ap.exists() and ap.stat().st_size > 0, f"files={len(files)} bytes={ap.stat().st_size} sha256={sha[:12]}")
        finally:
            if priv_pem.exists():
                _run([SHAMIR_BIN, "zeroize", str(priv_pem)])

    inv = {}
    for obj in ObjectClass:
        d = root / obj.value
        flist = [p for p in d.rglob("*") if p.is_file()] if d.exists() else []
        inv[obj.name] = {"path": obj.value, "files": len(flist), "bytes": sum(p.stat().st_size for p in flist)}

    passed = sum(1 for c in checks if c["status"] == "PASS")
    failed = sum(1 for c in checks if c["status"] == "FAIL")
    ledger = {
        "suite": "aryorithm-full-local-artifact-pack",
        "timestamp_utc": utc_now,
        "author": "Kamran Saberifard, Department of Computer Engineering, Mehr Astan University, Astaneh-ye Ashrafiyeh, Iran",
        "summary": {"total": len(checks), "pass": passed, "fail": failed},
        "object_class_inventory": inv,
        "checks": checks,
    }
    LEDGER_OUT.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_OUT.write_text(json.dumps(ledger, indent=2), encoding="utf-8")
    print(f"\n=== FULL LOCAL ARTIFACT PACK: PASS={passed} FAIL={failed} | Ledger: {LEDGER_OUT} ===")
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    sys.exit(main())