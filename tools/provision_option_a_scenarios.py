#!/usr/bin/env python3
# File: /home/kami/sentinel-matrix/tools/provision_option_a_scenarios.py
# Author: Kamran Saberifard
# Affiliation: Department of Computer Engineering, Mehr Astan University,
#              Astaneh-ye Ashrafiyeh, Iran
# ==============================================================================
# ARYORITHM SENTINEL-MATRIX: OPTION A REAL-WORLD SCENARIO PROVISIONER (79-90)
# Provisions 12 real-world critical-infrastructure bundles inside sentinel-fs
# (~/.sentinel/scenarios/catalog/) matching the exact schema of scenarios 01-78,
# using zero-copy read-only mounts to the Dec 23 Option A host artifacts
# (libsentinelfs.so + all 5 lib*_guard.so in /usr/local/lib/) and isolated host
# Nexus port mappings (default 15051/19443/19444).
# ==============================================================================

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import yaml

try:
    from sentinel_fs import ObjectClass, SentinelPathResolver

    CATALOG_BASE = SentinelPathResolver.resolve_dir(ObjectClass.SCENARIO_CATALOG)
    _HAS_SSFS = True
except Exception:
    CATALOG_BASE = Path.home() / ".sentinel" / "scenarios" / "catalog"
    SentinelPathResolver = None  # type: ignore[assignment]
    _HAS_SSFS = False

MATRIX_ROOT = Path("/home/kami/sentinel-matrix")
MATRIX_PCAPS_DIR = MATRIX_ROOT / "configs" / "pcaps"
HOST_TRISM_MODEL = Path("/home/kami/blackbox-sentinel/build/models/model.onnx")

NEXUS_IMAGE = "matrix_production_master_grid-nexus:latest"
EDGE_IMAGE = "matrix_production_master_grid-sentinel-edge-01:latest"
DEVICE_IMAGE = "sentinel-matrix/device-runtime:latest"
APPARATUS_IMAGE = "sentinel-matrix/apparatus-runtime:latest"

DEFAULT_NEXUS_HOST_GRPC = 15051
DEFAULT_NEXUS_HOST_REST = 19443
DEFAULT_NEXUS_HOST_STREAM = 19444

ALL_FIVE_CARTRIDGES = (
    "ics-guard",
    "ccsds-guard",
    "net-guard",
    "motion-guard",
    "vision-guard",
)

CARTRIDGE_TO_LIB = {
    "ics-guard": ("libics_guard.so", "ics_guard_dissector_plugin.so"),
    "ccsds-guard": ("libccsds_guard.so", "ccsds_guard_dissector_plugin.so"),
    "net-guard": ("libnet_guard.so", "net_guard_dissector_plugin.so"),
    "motion-guard": ("libmotion_guard.so", "motion_guard_dissector_plugin.so"),
    "vision-guard": ("libvision_guard.so", "vision_guard_dissector_plugin.so"),
}

LD_PATH = "/usr/local/lib:/usr/lib/x86_64-linux-gnu:/usr/local/lib/matrix-deps"

SCENARIOS: list[dict[str, Any]] = [
    {
        "id": 79,
        "slug": "79_hvdc_converter_station_grid_guard",
        "title": "500 kV HVDC Converter Station & Synchrophasor Protection Guard",
        "description": (
            "Multi-terminal 500 kV HVDC converter station exercising all 17 ICS wire "
            "pillars (CART 0xCA00U), legacy HVDC (0x0031) & SYNC (0x0041) frames, "
            "and RK4 closed-loop plant twins (P31, P37, P41, P74)."
        ),
        "sector": "ENERGY_GRID",
        "cartridge": "ics-guard",
        "mount_all_plugins": False,
        "subnet_octet": 179,
        "apparatus_port": 18279,
        "apparatus_type": "synchrophasor",
        "proto_port": 2404,
        "transport": "tcp",
        "sensor_type": "IEC104_BREAKER",
        "domain_model": "hvdc_converter_ae.onnx",
        "pcap_hint": "industroyer_iec104.pcap",
        "compliance": ["IEC-62443-4-2", "NERC-CIP", "EU-NIS2"],
        "maturity": "L2+RK4",
        "pillars": [
            "P23", "P26", "P29", "P31", "P37", "P41", "P52", "P53", "P60",
            "P67", "P74", "P75", "P76", "P77", "P78", "P91", "P93",
        ],
        "rk4_twins": ["P31", "P37", "P41", "P74"],
        "probe_profile": "ics_century",
        "nodes": [
            ("HVDC-Valve-Hall-01", "hvdc-valve-01.matrix.internal", "INTEL_OPENVINO", "Converter-Valve-01", "ELECTRICAL", "kV", 500.0, 2404),
            ("PMU-Synchrophasor-02", "pmu-sync-02.matrix.internal", "NVIDIA_TENSORRT", "WAMPAC-PMU-02", "ELECTRICAL", "Hz", 50.0, 4712),
            ("DC-Breaker-RTU-03", "dc-brk-03.matrix.internal", "ROCKCHIP_RKNN", "HVDC-Breaker-RTU-03", "INDUSTRIAL_CPS", "ops", 12.0, 502),
        ],
    },
    {
        "id": 80,
        "slug": "80_leo_cislunar_relay_constellation",
        "title": "Deep-Space & LEO Cislunar Relay Ground-Station Constellation",
        "description": (
            "Satellite TT&C ground-station cluster exercising all 26 aerospace wire "
            "pillars (CCSDS 133 / UDP :50050 fallback), cooperative HVDC/SYNC "
            "passthrough, and RK4 closed-loop orbital twins (P24, P40)."
        ),
        "sector": "AEROSPACE_SPACE",
        "cartridge": "ccsds-guard",
        "mount_all_plugins": False,
        "subnet_octet": 180,
        "apparatus_port": 18280,
        "apparatus_type": "satcom_telemetry",
        "proto_port": 50050,
        "transport": "udp",
        "sensor_type": "CCSDS_SPACE_PACKET",
        "domain_model": "cislunar_ccsds_ae.onnx",
        "pcap_hint": "",
        "compliance": ["CCSDS-133.0-B-2", "NIST-SP-800-171", "IEC-62443-4-2"],
        "maturity": "L2+RK4",
        "pillars": [
            "P13", "P19", "P20", "P22", "P24", "P28", "P30", "P32", "P35",
            "P40", "P42", "P44", "P49", "P54", "P56", "P59", "P62", "P63",
            "P66", "P68", "P72", "P79", "P80", "P81", "P82", "P83",
        ],
        "rk4_twins": ["P24", "P40"],
        "probe_profile": "ccsds_century",
        "nodes": [
            ("TTC-Antenna-Bay-01", "ttc-ant-01.matrix.internal", "INTEL_OPENVINO", "KaBand-TTC-01", "AVIONICS", "dBm", -72.5, 50050),
            ("Orbital-Relay-Node-02", "relay-02.matrix.internal", "NVIDIA_TENSORRT", "Cislunar-Relay-02", "PROPULSION", "deg", 0.12, 50050),
            ("Flight-Dynamics-03", "fdy-03.matrix.internal", "ROCKCHIP_RKNN", "AOCS-Attitude-03", "KINEMATIC", "dps", 0.05, 502),
        ],
    },
    {
        "id": 81,
        "slug": "81_sovereign_ixp_5g_core_backbone",
        "title": "Sovereign Telecom IXP, 5G Core UPF & Line-Rate XDP Edge",
        "description": (
            "Carrier-grade IXP peering & 5G Core UPF enclave validating all 14 net "
            "wire pillars (GTP-U/GOOSE/ITCH), P12 RK4 twin, P01 XDP offload probe, "
            "P08/P11 core probes, and xdp_drop.o SKB attachment readiness."
        ),
        "sector": "TELECOM_5G",
        "cartridge": "net-guard",
        "mount_all_plugins": False,
        "subnet_octet": 181,
        "apparatus_port": 18281,
        "apparatus_type": "upf_slice_scope",
        "proto_port": 2152,
        "transport": "udp",
        "sensor_type": "5G_GTPU_SLICE",
        "domain_model": "ixp_backbone_ae.onnx",
        "pcap_hint": "cve_2023_44487_rapid_reset.pcap",
        "compliance": ["3GPP-TS-33.501", "IEC-62443-4-2", "EU-NIS2"],
        "maturity": "L2+RK4",
        "pillars": [
            "P01", "P08", "P10", "P11", "P12", "P27", "P39", "P43",
            "P51", "P57", "P61", "P69", "P70", "P71", "P73", "P97", "P99",
        ],
        "rk4_twins": ["P12"],
        "probe_profile": "net_century_xdp",
        "nodes": [
            ("IXP-Peering-Edge-01", "ixp-edge-01.matrix.internal", "INTEL_OPENVINO", "BGP-XDP-Edge-01", "NETWORK", "Mpps", 4.2, 2152),
            ("Core-UPF-Slice-02", "upf-slice-02.matrix.internal", "NVIDIA_TENSORRT", "5G-UPF-N3-02", "NETWORK", "Gbps", 10.0, 2152),
            ("ITCH-Risk-Gateway-03", "itch-gw-03.matrix.internal", "ROCKCHIP_RKNN", "OrderFlow-ITCH-03", "NETWORK", "us", 1.8, 502),
        ],
    },
    {
        "id": 82,
        "slug": "82_autonomous_port_gantry_agv_fleet",
        "title": "Automated Container-Port Gantry Crane & AGV Kinematics Fleet",
        "description": (
            "Autonomous maritime terminal coordinating gantry cranes and heavy AGVs "
            "across all 14 motion wire pillars (EtherCAT/CAN-FD), A3 graduated guard, "
            "and RK4 kinematic closed-loop twins (P25, P89)."
        ),
        "sector": "MARITIME_ROBOTICS",
        "cartridge": "motion-guard",
        "mount_all_plugins": False,
        "subnet_octet": 182,
        "apparatus_port": 18282,
        "apparatus_type": "canfd_kinematics",
        "proto_port": 502,
        "transport": "tcp",
        "sensor_type": "ETHERCAT_DRIVE",
        "domain_model": "port_gantry_ae.onnx",
        "pcap_hint": "",
        "compliance": ["ISO-13849-1", "ISO-10218", "IEC-62443-4-2"],
        "maturity": "L2+RK4",
        "pillars": [
            "P14", "P25", "P33", "P38", "P46", "P47", "P58",
            "P65", "P84", "P85", "P86", "P87", "P88", "P89",
        ],
        "rk4_twins": ["P25", "P89"],
        "probe_profile": "motion_century",
        "nodes": [
            ("STS-Gantry-Drive-01", "gantry-01.matrix.internal", "INTEL_OPENVINO", "Gantry-Hoist-01", "KINEMATIC", "m/s", 2.4, 502),
            ("AGV-Steering-CAN-02", "agv-can-02.matrix.internal", "NVIDIA_TENSORRT", "AGV-CANFD-02", "AUTOMOTIVE", "deg", 14.0, 502),
            ("Yard-Interlock-03", "yard-plc-03.matrix.internal", "ROCKCHIP_RKNN", "Spreader-Lock-03", "INDUSTRIAL_CPS", "kN", 42.0, 502),
        ],
    },
    {
        "id": 83,
        "slug": "83_semiconductor_euv_fab_wafer_inspect",
        "title": "Air-Gapped EUV Lithography Fab & Optical Wafer Inspection Line",
        "description": (
            "Zero-egress cleanroom EUV lithography and wafer metrology bay validating "
            "all 14 vision wire pillars (GigE Vision/V4L2/ToF), V4L2 reserved==4 "
            "bypass guard, C2/C3 checks, and RK4 optical twins (P48, P92)."
        ),
        "sector": "SEMICONDUCTOR_FAB",
        "cartridge": "vision-guard",
        "mount_all_plugins": False,
        "subnet_octet": 183,
        "apparatus_port": 18283,
        "apparatus_type": "optical_metrology",
        "proto_port": 3956,
        "transport": "udp",
        "sensor_type": "GIGE_VISION_CAM",
        "domain_model": "euv_wafer_ae.onnx",
        "pcap_hint": "",
        "compliance": ["SEMI-E187", "IEC-62443-4-2", "ISO-27001"],
        "maturity": "L2+RK4",
        "pillars": [
            "P17", "P18", "P21", "P34", "P36", "P48", "P55",
            "P64", "P90", "P92", "P94", "P95", "P96", "P98",
        ],
        "rk4_twins": ["P48", "P92"],
        "probe_profile": "vision_century",
        "nodes": [
            ("EUV-Reticle-Cam-01", "euv-cam-01.matrix.internal", "INTEL_OPENVINO", "Reticle-GigE-01", "SEMICONDUCTOR", "nm", 13.5, 3956),
            ("Wafer-ToF-Stage-02", "tof-stage-02.matrix.internal", "NVIDIA_TENSORRT", "Wafer-ToF-02", "OPTICAL", "mm", 0.02, 3956),
            ("Cleanroom-Air-03", "fab-air-03.matrix.internal", "ROCKCHIP_RKNN", "ISO1-Airlock-03", "TEMPERATURE", "C", 21.0, 502),
        ],
    },
    {
        "id": 84,
        "slug": "84_intercontinental_multi_utility_grid",
        "title": "Regional Power-Water-Rail-Space Coupled Multi-Utility Fabric",
        "description": (
            "Cross-domain critical-infrastructure hub loading all 5 flagship .so "
            "cartridges simultaneously (95/95 wire pillars live, 0 quarantines), "
            "Core wire pillars (P05, P06, P09, P15, P50, P100), P15 RK4 twin, and "
            "adversarial malformed CART 0xCA00U frame veto (CORE_MALFORMED_CART_FRAME)."
        ),
        "sector": "MULTI_UTILITY_CPS",
        "cartridge": "ics-guard",
        "mount_all_plugins": True,
        "subnet_octet": 184,
        "apparatus_port": 18284,
        "apparatus_type": "synchrophasor",
        "proto_port": 2404,
        "transport": "tcp",
        "sensor_type": "MULTI_DOMAIN_CART",
        "domain_model": "multi_utility_ae.onnx",
        "pcap_hint": "industroyer2_substation.pcap",
        "compliance": ["IEC-62443-4-2", "EU-NIS2", "NERC-CIP"],
        "maturity": "L2+RK4",
        "pillars": ["P05", "P06", "P09", "P15", "P50", "P100"],
        "rk4_twins": ["P15"],
        "probe_profile": "all_five_cart_veto",
        "nodes": [
            ("Regional-Dispatch-01", "reg-disp-01.matrix.internal", "INTEL_OPENVINO", "CrossDomain-Hub-01", "INDUSTRIAL_CPS", "Hz", 50.0, 2404),
            ("Water-Power-Tie-02", "wp-tie-02.matrix.internal", "NVIDIA_TENSORRT", "Utility-Tie-02", "ELECTRICAL", "kV", 132.0, 502),
            ("Rail-Sat-Sync-03", "rail-sat-03.matrix.internal", "ROCKCHIP_RKNN", "PTP-Master-03", "NETWORK", "ns", 120.0, 50050),
        ],
    },
    {
        "id": 85,
        "slug": "85_geothermal_microgrid_fault_storm",
        "title": "Geothermal Microgrid Sensor Storm & Fault-vs-Attack Triage",
        "description": (
            "Remote geothermal power plant under cascading lightning faults and "
            "spoofed readings exercising ThreatCorrelator Frontier gates F1-F14, "
            "classify_frontier_f2(), OUT_OF_BOUNDS/NaN/Inf fail-closed isolation, "
            "and F3 INT32_MIN edge handling."
        ),
        "sector": "ENERGY_MICROGRID",
        "cartridge": "ics-guard",
        "mount_all_plugins": True,
        "subnet_octet": 185,
        "apparatus_port": 18285,
        "apparatus_type": "synchrophasor",
        "proto_port": 502,
        "transport": "tcp",
        "sensor_type": "GEOTHERMAL_PRESSURE",
        "domain_model": "geothermal_f1_f14_ae.onnx",
        "pcap_hint": "industroyer_iec104.pcap",
        "compliance": ["IEC-62443-4-2", "IEEE-1547", "EU-NIS2"],
        "maturity": "L2",
        "pillars": ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12", "F13", "F14"],
        "rk4_twins": [],
        "probe_profile": "frontier_f1_f14",
        "nodes": [
            ("Wellhead-Turbine-01", "geo-turb-01.matrix.internal", "INTEL_OPENVINO", "Steam-Turbine-01", "PRESSURE", "bar", 42.5, 502),
            ("Reinjection-Pump-02", "geo-pump-02.matrix.internal", "NVIDIA_TENSORRT", "Brine-Pump-02", "VIBRATION", "mm/s", 1.9, 502),
            ("Microgrid-Inverter-03", "geo-inv-03.matrix.internal", "ROCKCHIP_RKNN", "GridForm-Inv-03", "ELECTRICAL", "Hz", 50.0, 2404),
        ],
    },
    {
        "id": 86,
        "slug": "86_telecom_ransom_worm_active_honeynet",
        "title": "National Telecom Core Worm Containment & Active Deception Honeynet",
        "description": (
            "ISP core segment confronting self-propagating ransom worms using "
            "P03/F15 EbpfVaccineSynthesizer, C6 Active Deception redirection, "
            "B1/B6 offline execution, live_sbom.o integrity, and shell-free "
            "posix_spawn() plugin discovery."
        ),
        "sector": "TELECOM_SOC",
        "cartridge": "net-guard",
        "mount_all_plugins": False,
        "subnet_octet": 186,
        "apparatus_port": 18286,
        "apparatus_type": "upf_slice_scope",
        "proto_port": 2152,
        "transport": "udp",
        "sensor_type": "CORE_NETFLOW_TAP",
        "domain_model": "telecom_vaccine_ae.onnx",
        "pcap_hint": "cve_2023_44487_rapid_reset.pcap",
        "compliance": ["IEC-62443-4-2", "NIST-CSF-2.0", "EU-NIS2"],
        "maturity": "L2",
        "pillars": ["P03", "F15"],
        "rk4_twins": [],
        "probe_profile": "vaccine_deception",
        "nodes": [
            ("Core-Tap-Sensor-01", "tel-tap-01.matrix.internal", "INTEL_OPENVINO", "ISP-SPAN-Tap-01", "NETWORK", "Mpps", 2.8, 2152),
            ("Decoy-Honeynet-02", "tel-decoy-02.matrix.internal", "NVIDIA_TENSORRT", "Active-Decoy-02", "NETWORK", "flows", 140.0, 502),
            ("DNS-Sinkhole-03", "tel-sink-03.matrix.internal", "ROCKCHIP_RKNN", "Carrier-Sink-03", "MICROARCH", "us", 0.9, 502),
        ],
    },
    {
        "id": 87,
        "slug": "87_lng_liquefaction_compressor_safety",
        "title": "LNG Liquefaction Train & Compressor Safety-Envelope Certification",
        "description": (
            "Cryogenic LNG liquefaction train protecting centrifugal compressors via "
            "P02 analytical interval/Gronwall/Euler/SHA-256 CBF safety certificates "
            "(honestly bounded: no Z3/dReal/Lean 4 claim), 1-byte tamper rejection, "
            "and graduated A1/A5/B2/B3 ICS checks."
        ),
        "sector": "OIL_GAS_LNG",
        "cartridge": "ics-guard",
        "mount_all_plugins": False,
        "subnet_octet": 187,
        "apparatus_port": 18287,
        "apparatus_type": "synchrophasor",
        "proto_port": 502,
        "transport": "tcp",
        "sensor_type": "LNG_COMPRESSOR_SIS",
        "domain_model": "lng_cbf_ae.onnx",
        "pcap_hint": "triton_trisis_sis.pcap",
        "compliance": ["IEC-61511", "IEC-62443-4-2", "API-1164"],
        "maturity": "L2",
        "pillars": ["P02"],
        "rk4_twins": [],
        "probe_profile": "p02_cbf_envelope",
        "nodes": [
            ("MR-Compressor-SIS-01", "lng-sis-01.matrix.internal", "INTEL_OPENVINO", "Cryo-Comp-01", "PRESSURE", "bar", 68.0, 502),
            ("Cold-Box-Valve-02", "lng-cbx-02.matrix.internal", "NVIDIA_TENSORRT", "LNG-ColdBox-02", "TEMPERATURE", "C", -161.5, 502),
            ("Flare-Interlock-03", "lng-flr-03.matrix.internal", "ROCKCHIP_RKNN", "Flare-ESD-03", "CHEMICAL", "pct", 0.4, 502),
        ],
    },
    {
        "id": 88,
        "slug": "88_central_bank_pqc_settlement_mesh",
        "title": "Central-Bank Cross-Border Settlement Mesh & PQC Quorum Custody",
        "description": (
            "Sovereign interbank settlement hub enforcing P04 hybrid post-quantum "
            "attestation (X25519+ML-KEM-1024, ED25519+ML-DSA-65), P07 salted SHA-256 "
            "commitment (no zk-STARK claim), P16 PML/OpVaR risk clamp, P13 quorum, "
            "and C4/C5 Nexus controls."
        ),
        "sector": "FINANCIAL_RTGS",
        "cartridge": "net-guard",
        "mount_all_plugins": False,
        "subnet_octet": 188,
        "apparatus_port": 18288,
        "apparatus_type": "upf_slice_scope",
        "proto_port": 502,
        "transport": "tcp",
        "sensor_type": "RTGS_FIX_ITCH",
        "domain_model": "rtgs_pqc_ae.onnx",
        "pcap_hint": "",
        "compliance": ["NIST-FIPS-203", "NIST-FIPS-204", "DORA", "PCI-DSS-4.0"],
        "maturity": "L2",
        "pillars": ["P04", "P07", "P13", "P16"],
        "rk4_twins": [],
        "probe_profile": "p04_pqc_nexus",
        "nodes": [
            ("RTGS-Clearing-01", "rtgs-01.matrix.internal", "INTEL_OPENVINO", "CB-Clearing-01", "NETWORK", "tps", 12000.0, 502),
            ("HSM-PQC-Quorum-02", "hsm-pqc-02.matrix.internal", "NVIDIA_TENSORRT", "MLDSA-Quorum-02", "QUANTUM", "ms", 0.31, 502),
            ("FX-Settlement-03", "fx-settle-03.matrix.internal", "ROCKCHIP_RKNN", "OpVaR-Gate-03", "NETWORK", "bps", 1.2, 502),
        ],
    },
    {
        "id": 89,
        "slug": "89_grid_blackstart_shamir_key_vault",
        "title": "National Grid Black-Start Threshold Key Vault & Forensic Custody",
        "description": (
            "Post-blackout grid restoration enclave securing root credentials via "
            "P45 Shamir secret sharing (1-byte tampered-share rejection), chained "
            "SHA-256 .slab evidence sealing, and in-container aryo-century audit-all "
            "across all 5 flagship plugins."
        ),
        "sector": "ENERGY_BLACKSTART",
        "cartridge": "ics-guard",
        "mount_all_plugins": True,
        "subnet_octet": 189,
        "apparatus_port": 18289,
        "apparatus_type": "synchrophasor",
        "proto_port": 2404,
        "transport": "tcp",
        "sensor_type": "BLACKSTART_BREAKER",
        "domain_model": "blackstart_vault_ae.onnx",
        "pcap_hint": "stuxnet_s7comm.pcap",
        "compliance": ["NERC-CIP-009", "IEC-62443-4-2", "EU-NIS2"],
        "maturity": "L2",
        "pillars": ["P45"],
        "rk4_twins": [],
        "probe_profile": "p45_shamir_slab",
        "nodes": [
            ("BlackStart-Hydro-01", "bs-hydro-01.matrix.internal", "INTEL_OPENVINO", "Hydro-Governor-01", "ELECTRICAL", "Hz", 50.0, 2404),
            ("Custody-Vault-02", "bs-vault-02.matrix.internal", "NVIDIA_TENSORRT", "Shamir-Custody-02", "QUANTUM", "shares", 3.0, 502),
            ("Forensic-SLAB-03", "bs-slab-03.matrix.internal", "ROCKCHIP_RKNN", "SLAB-Recorder-03", "MICROARCH", "MB/s", 64.0, 502),
        ],
    },
    {
        "id": 90,
        "slug": "90_pharma_cleanroom_ai_copilot_soc",
        "title": "Air-Gapped Pharmaceutical Cleanroom AI Copilot & Hardened SOC",
        "description": (
            "GMP pharmaceutical manufacturing SOC running offline XINFER_OFFLINE=1 "
            "OpenVINO CPU prompt-injection defense (705M model.onnx bind-mounted :ro, "
            "zero copy) alongside Security-Debt Waves 1-4 checks: canonical path-"
            "traversal rejection, 0600 credential hygiene, and shell-injection defense."
        ),
        "sector": "PHARMA_GMP",
        "cartridge": "vision-guard",
        "mount_all_plugins": True,
        "subnet_octet": 190,
        "apparatus_port": 18290,
        "apparatus_type": "optical_metrology",
        "proto_port": 502,
        "transport": "tcp",
        "sensor_type": "GMP_COPILOT_GUARD",
        "domain_model": "prompt_injection_model.onnx",
        "pcap_hint": "",
        "compliance": ["FDA-21-CFR-11", "EU-GMP-Annex-11", "OWASP-LLM-Top10"],
        "maturity": "L2/L3",
        "pillars": ["B1", "B6", "C4", "C5"],
        "rk4_twins": [],
        "probe_profile": "offline_trism_secdebt",
        "nodes": [
            ("GMP-Copilot-Edge-01", "gmp-ai-01.matrix.internal", "INTEL_OPENVINO", "TRiSM-Copilot-01", "BIOPROCESS", "pH", 7.02, 502),
            ("Sterile-Fill-Cam-02", "gmp-cam-02.matrix.internal", "NVIDIA_TENSORRT", "Vial-Inspect-02", "OPTICAL", "fps", 30.0, 3956),
            ("Batch-SOC-Audit-03", "gmp-soc-03.matrix.internal", "ROCKCHIP_RKNN", "GMP-Audit-03", "MICROARCH", "ms", 4.1, 502),
        ],
    },
]


def _resolve_pack_mount(pack_uri: str, container_target: str) -> str | None:
    if not _HAS_SSFS or SentinelPathResolver is None:
        return None
    try:
        resolved = SentinelPathResolver.resolve_pack_uri(pack_uri)
        if resolved and Path(resolved).exists():
            return f"{pack_uri}:{container_target}:ro"
    except Exception:
        return None
    return None


def _build_host_option_a_mounts(spec: dict[str, Any], role: str) -> list[str]:
    mounts: list[str] = []

    if role == "nexus":
        candidates = [
            ("/usr/local/bin/sentinel-nexus", "/usr/local/bin/sentinel-nexus:ro"),
            ("/usr/local/bin/nexus-ctl", "/usr/local/bin/nexus-ctl:ro"),
            ("/usr/local/bin/aryo-century", "/usr/local/bin/aryo-century:ro"),
            ("/usr/local/bin/sentinel-shamir-vault", "/usr/local/bin/sentinel-shamir-vault:ro"),
            ("/usr/local/lib/libsentinelfs.so", "/usr/local/lib/libsentinelfs.so:ro"),
            ("/usr/local/lib/libblackbox.so.1.0.0", "/usr/local/lib/libblackbox.so.1:ro"),
            ("/usr/local/lib/libxinfer.so.1.0.0", "/usr/local/lib/libxinfer.so.1:ro"),
            ("/usr/local/lib/blackbox", "/usr/local/lib/blackbox:ro"),
        ]
    else:
        candidates = [
            ("/usr/local/bin/sentinel", "/usr/local/bin/sentinel:ro"),
            ("/usr/local/bin/sentinel-ctl", "/usr/local/bin/sentinel-ctl:ro"),
            ("/usr/local/bin/aryo-century", "/usr/local/bin/aryo-century:ro"),
            ("/usr/local/bin/sentinel-shamir-vault", "/usr/local/bin/sentinel-shamir-vault:ro"),
            ("/usr/local/lib/libsentinelfs.so", "/usr/local/lib/libsentinelfs.so:ro"),
            ("/usr/local/lib/libblackbox.so.1.0.0", "/usr/local/lib/libblackbox.so.1:ro"),
            ("/usr/local/lib/libxinfer.so.1.0.0", "/usr/local/lib/libxinfer.so.1:ro"),
            ("/usr/local/lib/blackbox", "/usr/local/lib/blackbox:ro"),
        ]
        # Always expose all 5 Dec 23 lib*_guard.so runtime libs so in-container
        # aryo-century audit-all /usr/local/lib/blackbox validates 85/85 pillars
        # without falling back to older Nov 22 copies in matrix-deps.
        for cart in ALL_FIVE_CARTRIDGES:
            lib_name, _plugin_name = CARTRIDGE_TO_LIB[cart]
            candidates.append((f"/usr/local/lib/{lib_name}", f"/usr/local/lib/{lib_name}:ro"))

        # Keep /etc/sentinel/plugins.d/ accurately scoped to the scenario's active cartridge(s).
        plugin_carts = ALL_FIVE_CARTRIDGES if spec["mount_all_plugins"] else (spec["cartridge"],)
        for cart in plugin_carts:
            _lib_name, plugin_name = CARTRIDGE_TO_LIB[cart]
            candidates.append(
                (
                    f"/usr/local/lib/blackbox/{plugin_name}",
                    f"/etc/sentinel/plugins.d/{plugin_name}:ro",
                )
            )
        if spec["slug"].startswith("90_") and HOST_TRISM_MODEL.exists():
            candidates.append(
                (
                    str(HOST_TRISM_MODEL),
                    "/etc/sentinel/models/prompt_injection_model.onnx:ro",
                )
            )

    for host_path, mount_suffix in candidates:
        if Path(host_path).exists():
            mounts.append(f"{host_path}:{mount_suffix}")
    return mounts


def _build_node_yaml(spec: dict[str, Any], node_tuple: tuple[Any, ...], idx: int) -> dict[str, Any]:
    ident, _hostname, backend, sensor_id, _cat, _unit, _nominal, port = node_tuple
    cart = spec["cartridge"]
    _lib_name, plugin_name = CARTRIDGE_TO_LIB[cart]
    octet = spec["subnet_octet"]
    active_model = spec["domain_model"] if idx == 1 else "network_threat_int8.onnx"
    return {
        "node": {
            "identifier": ident,
            "site_identifier": f"{spec['sector']}-{ident}",
            "hardware": {
                "type": "DEVICE_VIRTUAL_TPM",
                "primary_backend": backend,
                "xdp_driver_mode": "SKB",
            },
        },
        "nexus": {
            "enabled": True,
            "host": f"10.240.{octet}.10",
            "port": 50051,
            "nexus_http_port": 9443,
            "active_model_name": active_model,
            "local_models_dir": "/etc/sentinel/models",
        },
        "subsystems": {
            "option_a_century_guard": True,
            "primary_cartridge": cart,
            "maturity_tier": spec["maturity"],
            "ebpf_line_rate_drop": True,
        },
        "routes": [
            {
                "sensor_id": sensor_id,
                "sensor_type": spec["sensor_type"],
                "driver_mode": "AF_XDP_UMEM",
                "match": {
                    "port": port,
                    "transport": spec["transport"],
                    "package_id": f"org.aryorithm.package.{spec['slug']}_{idx}",
                    "plugin_id": plugin_name,
                    "owner_subsystem": "18_cps_sec" if cart == "ics-guard" else "03_ndr",
                    "execution_mode": "CASCADE_SHORT_CIRCUIT",
                    "model_id": active_model,
                    "silicon_target": backend,
                    "format": "ONNX",
                    "precision": "INT8",
                    "latency_budget_ns": 15000,
                    "threshold_drop": 0.85,
                },
            }
        ],
    }


def _build_scenario_yaml(
    spec: dict[str, Any],
    nexus_host_grpc: int,
    nexus_host_rest: int,
    nexus_host_stream: int,
) -> dict[str, Any]:
    slug = spec["slug"]
    octet = spec["subnet_octet"]
    net_name = f"{slug}-net"
    cart = spec["cartridge"]

    nexus_volumes = [
        "./configs:/opt/sentinel-nexus/configs:ro",
        "./models:/opt/sentinel-nexus/models",
        "./pcaps:/opt/sentinel-nexus/pcaps:ro",
        "shared-datasets:/var/lib/sentinel-nexus/forge_datasets",
        "shared-logs:/var/log/sentinel-nexus",
        "./shared/lib:/usr/local/lib/matrix-deps:ro",
        "./web:/opt/sentinel-nexus/web:ro",
    ]
    web_pack = _resolve_pack_mount(f"pack://{cart}/web", "/opt/sentinel-nexus/web/plugins")
    if web_pack:
        nexus_volumes.append(web_pack)
    nexus_volumes.extend(_build_host_option_a_mounts(spec, "nexus"))

    services: dict[str, Any] = {
        "nexus": {
            "image": NEXUS_IMAGE,
            "container_name": "matrix-nexus",
            "hostname": "nexus.matrix.internal",
            "restart": "unless-stopped",
            "privileged": True,
            "networks": {net_name: {"ipv4_address": f"10.240.{octet}.10"}},
            "ports": [
                f"{nexus_host_grpc}:50051",
                f"{nexus_host_rest}:9443",
                f"{nexus_host_stream}:9444",
            ],
            "volumes": nexus_volumes,
            "environment": [
                f"LD_LIBRARY_PATH={LD_PATH}",
                "NEXUS_ENV=simulation",
                "XINFER_OFFLINE=1",
                f"OPTION_A_SCENARIO={slug}",
            ],
            "healthcheck": {
                "test": ["CMD", "curl", "-f", "http://localhost:9443/api/v1/fleet/nodes"],
                "interval": "5s",
                "timeout": "3s",
                "retries": 5,
                "start_period": "10s",
            },
        }
    }

    for idx, node_tuple in enumerate(spec["nodes"], start=1):
        ident, hostname, backend, sensor_id, _cat, _unit, _nominal, _port = node_tuple
        edge_ip = f"10.240.{octet}.{100 + idx}"
        dev_ip = f"10.240.{octet}.{140 + idx}"
        host_modbus_port = 15700 + (spec["id"] * 10) + idx

        edge_volumes = [
            f"./configs/nodes/node_0{idx}_{ident}.yaml:/etc/sentinel/sentinel.yaml:ro",
            "./configs:/etc/sentinel/configs:ro",
            "./models:/etc/sentinel/models:rw",
            "shared-logs:/var/log/sentinel",
            "shared-can-bus:/var/run/sentinel-bus",
            "./shared/lib:/usr/local/lib/matrix-deps:ro",
        ]
        edge_volumes.extend(_build_host_option_a_mounts(spec, "edge"))

        services[f"edge-0{idx}"] = {
            "image": EDGE_IMAGE,
            "container_name": f"matrix-edge-0{idx}-{slug}",
            "hostname": hostname,
            "restart": "unless-stopped",
            "privileged": True,
            "cap_add": ["NET_ADMIN", "NET_RAW", "SYS_ADMIN", "BPF"],
            "depends_on": {"nexus": {"condition": "service_healthy"}},
            "networks": {net_name: {"ipv4_address": edge_ip}},
            "volumes": edge_volumes,
            "environment": [
                f"LD_LIBRARY_PATH={LD_PATH}",
                f"NODE_IDENTIFIER={ident}",
                f"SITE_IDENTIFIER={ident}",
                f"PRIMARY_BACKEND={backend}",
                f"NEXUS_HOST=10.240.{octet}.10",
                "NEXUS_PORT=50051",
                "XINFER_OFFLINE=1",
                f"OPTION_A_PROFILE={spec['probe_profile']}",
            ],
        }

        services[f"device-0{idx}"] = {
            "image": DEVICE_IMAGE,
            "container_name": f"matrix-device-0{idx}-{slug}",
            "restart": "unless-stopped",
            "networks": {net_name: {"ipv4_address": dev_ip}},
            "ports": [f"{host_modbus_port}:502"],
            "command": [
                "--archetype", "sensor",
                "--protocol", "modbus",
                "--port", "502",
                "--name", sensor_id,
            ],
        }

    apparatus_volumes = ["./pcaps:/app/pcaps:ro"]
    app_pack = _resolve_pack_mount(
        f"pack://{cart}/apparatus_plugins", "/app/apparatus_plugins"
    )
    if app_pack:
        apparatus_volumes.append(app_pack)

    services["apparatus-01"] = {
        "image": APPARATUS_IMAGE,
        "container_name": f"matrix-apparatus-{slug}",
        "restart": "unless-stopped",
        "depends_on": {"nexus": {"condition": "service_healthy"}},
        "networks": {net_name: {"ipv4_address": f"10.240.{octet}.131"}},
        "ports": [f"{spec['apparatus_port']}:8090"],
        "volumes": apparatus_volumes,
        "command": [
            "--type", spec["apparatus_type"],
            "--name", spec["title"],
            "--target-ip", f"10.240.{octet}.101",
            "--target-port", str(spec["proto_port"]),
            "--api-port", "8090",
        ],
    }

    return {
        "version": "1.0",
        "scenario": {
            "name": slug,
            "description": spec["description"],
        },
        "networks": {
            net_name: {
                "driver": "bridge",
                "subnet": f"10.240.{octet}.0/24",
                "gateway": f"10.240.{octet}.1",
                "internal": False,
            }
        },
        "volumes": {
            "shared-datasets": {"driver": "local"},
            "shared-logs": {"driver": "local"},
            "shared-can-bus": {"driver": "local"},
        },
        "services": services,
    }


def _build_manifest(
    spec: dict[str, Any],
    nexus_host_grpc: int,
    nexus_host_rest: int,
    nexus_host_stream: int,
) -> dict[str, Any]:
    return {
        "name": spec["slug"],
        "slug": spec["slug"],
        "title": spec["title"],
        "version": "1.0.0",
        "asset_type": "scenario",
        "target_sector": spec["sector"],
        "category": "CYBER_PHYSICAL",
        "cartridge": spec["cartridge"],
        "option_a_tier": True,
        "maturity_tier": spec["maturity"],
        "mount_all_plugins": spec["mount_all_plugins"],
        "probe_profile": spec["probe_profile"],
        "nexus_host_ports": {
            "grpc": nexus_host_grpc,
            "rest": nexus_host_rest,
            "stream": nexus_host_stream,
        },
        "pillars": spec["pillars"],
        "rk4_twins": spec["rk4_twins"],
        "description": spec["description"],
        "compliance": spec["compliance"],
    }


def _build_lab_plugin(spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "scenario": spec["slug"],
        "title": spec["title"],
        "cartridge": spec["cartridge"],
        "sector": spec["sector"],
        "probe_profile": spec["probe_profile"],
        "pillars": spec["pillars"],
        "rk4_twins": spec["rk4_twins"],
        "maturity_tier": spec["maturity"],
        "host_option_a_bind_mount": True,
    }


def _build_sensor_attack_matrix(spec: dict[str, Any]) -> dict[str, Any]:
    entries = []
    for idx, node_tuple in enumerate(spec["nodes"], start=1):
        ident, _hostname, _backend, sensor_id, cat, unit, nominal, port = node_tuple
        entries.append(
            {
                "node_id": idx,
                "identifier": ident,
                "sensor_id": sensor_id,
                "category": cat,
                "unit": unit,
                "nominal_value": nominal,
                "port": port,
                "attack_vector": spec["probe_profile"],
            }
        )
    return {"scenario": spec["slug"], "sensors": entries}


def provision_one(
    spec: dict[str, Any],
    force: bool,
    dry_run: bool,
    nexus_host_grpc: int,
    nexus_host_rest: int,
    nexus_host_stream: int,
) -> str:
    target = CATALOG_BASE / spec["slug"]
    if target.exists() and not force:
        return f"SKIP (exists): {target}"

    if dry_run:
        return (
            f"DRY-RUN: would write {target} "
            f"(subnet 10.240.{spec['subnet_octet']}.0/24, nexus host ports "
            f"{nexus_host_grpc}/{nexus_host_rest}/{nexus_host_stream})"
        )

    if target.exists() and force:
        shutil.rmtree(target)

    (target / "configs" / "lab_plugins").mkdir(parents=True, exist_ok=True)
    (target / "configs" / "nodes").mkdir(parents=True, exist_ok=True)
    (target / "models").mkdir(parents=True, exist_ok=True)
    (target / "pcaps").mkdir(parents=True, exist_ok=True)

    (target / "models" / ".gitkeep").write_text("", encoding="utf-8")
    (target / "pcaps" / ".gitkeep").write_text("", encoding="utf-8")

    pcap_hint = spec.get("pcap_hint", "")
    if pcap_hint:
        src_pcap = MATRIX_PCAPS_DIR / pcap_hint
        if src_pcap.exists() and src_pcap.stat().st_size < 5_000_000:
            shutil.copy2(src_pcap, target / "pcaps" / pcap_hint)

    for idx, node_tuple in enumerate(spec["nodes"], start=1):
        ident = node_tuple[0]
        node_yaml = _build_node_yaml(spec, node_tuple, idx)
        node_path = target / "configs" / "nodes" / f"node_0{idx}_{ident}.yaml"
        node_path.write_text(
            yaml.safe_dump(node_yaml, sort_keys=False, default_flow_style=False),
            encoding="utf-8",
        )

    (target / "configs" / "lab_plugins" / f"{spec['slug']}.json").write_text(
        json.dumps(_build_lab_plugin(spec), indent=2), encoding="utf-8"
    )
    (target / "configs" / "sensor_attack_matrix.json").write_text(
        json.dumps(_build_sensor_attack_matrix(spec), indent=2), encoding="utf-8"
    )
    (target / "manifest.json").write_text(
        json.dumps(
            _build_manifest(spec, nexus_host_grpc, nexus_host_rest, nexus_host_stream),
            indent=2,
        ),
        encoding="utf-8",
    )
    (target / "scenario.yaml").write_text(
        yaml.safe_dump(
            _build_scenario_yaml(spec, nexus_host_grpc, nexus_host_rest, nexus_host_stream),
            sort_keys=False,
            default_flow_style=False,
        ),
        encoding="utf-8",
    )
    return (
        f"PROVISIONED: {target} "
        f"(subnet 10.240.{spec['subnet_octet']}.0/24, nexus host ports "
        f"{nexus_host_grpc}/{nexus_host_rest}/{nexus_host_stream})"
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Provision Option A real-world Docker scenarios 79-90 inside sentinel-fs."
    )
    parser.add_argument(
        "--only",
        default="",
        help="Comma-separated scenario IDs to provision (e.g., 79,84,90).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing scenario directories strictly within IDs 79-90.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned actions without writing files.",
    )
    parser.add_argument(
        "--nexus-grpc-port",
        type=int,
        default=DEFAULT_NEXUS_HOST_GRPC,
        help="Host port mapped to container Nexus gRPC :50051 (default: 15051).",
    )
    parser.add_argument(
        "--nexus-rest-port",
        type=int,
        default=DEFAULT_NEXUS_HOST_REST,
        help="Host port mapped to container Nexus REST :9443 (default: 19443).",
    )
    parser.add_argument(
        "--nexus-stream-port",
        type=int,
        default=DEFAULT_NEXUS_HOST_STREAM,
        help="Host port mapped to container Nexus Stream :9444 (default: 19444).",
    )
    args = parser.parse_args()

    selected_ids: set[int] | None = None
    if args.only.strip():
        selected_ids = {int(tok.strip()) for tok in args.only.split(",") if tok.strip()}

    CATALOG_BASE.mkdir(parents=True, exist_ok=True)
    count = 0
    for spec in SCENARIOS:
        if selected_ids is not None and spec["id"] not in selected_ids:
            continue
        msg = provision_one(
            spec,
            force=args.force,
            dry_run=args.dry_run,
            nexus_host_grpc=args.nexus_grpc_port,
            nexus_host_rest=args.nexus_rest_port,
            nexus_host_stream=args.nexus_stream_port,
        )
        print(f"[*] {msg}")
        count += 1

    print(f"[+] Completed {count} Option A scenario action(s) in {CATALOG_BASE}")
    return 0


if __name__ == "__main__":
    sys.exit(main())