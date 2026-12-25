#!/usr/bin/env python3
# File: /home/kami/sentinel-matrix/tools/train_l3_onnx_models.py
# Author: Kamran Saberifard
# Affiliation: Department of Computer Engineering, Mehr Astan University,
#              Astaneh-ye Ashrafiyeh, Iran
# ==============================================================================
# ARYORITHM ECOSYSTEM: REAL L3 ONNX AUTOENCODER TRAINER & VERIFIER
# Trains 23 lightweight 32-dim PyTorch autoencoders (11 for Scenarios 79-89 +
# 12 for coupled RK4 Century twins), exports self-contained .onnx models matching
# ModelRouter's [1,32]->[1,32] RMSE contract, validates held-out AUROC/F1 on
# both ONNX Runtime and OpenVINO CPU, installs into ~/.sentinel/models/calibrated
# + scenario models/, and records a JSON ledger.
# ==============================================================================

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import onnx
import onnxruntime as ort
import openvino as ov
import torch
import torch.nn as nn
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score

CALIBRATED_DIR = Path.home() / ".sentinel" / "models" / "calibrated"
CATALOG_DIR = Path.home() / ".sentinel" / "scenarios" / "catalog"
LEDGER_OUT = Path("/home/kami/sentinel-docs/temp/future/l3_onnx_training_ledger_2026_12_25.json")

MODEL_SPECS: list[dict[str, Any]] = [
    # 11 Scenario 79-89 domain models (matching node_*.yaml active_model_name)
    {"name": "hvdc_converter_ae.onnx", "domain": "ics", "scenario": "79_hvdc_converter_station_grid_guard", "pillar": "P41", "freq": 1.2, "seed": 7901},
    {"name": "cislunar_ccsds_ae.onnx", "domain": "aerospace", "scenario": "80_leo_cislunar_relay_constellation", "pillar": "P24", "freq": 1.5, "seed": 8001},
    {"name": "ixp_backbone_ae.onnx", "domain": "net", "scenario": "81_sovereign_ixp_5g_core_backbone", "pillar": "P12", "freq": 1.8, "seed": 8101},
    {"name": "port_gantry_ae.onnx", "domain": "motion", "scenario": "82_autonomous_port_gantry_agv_fleet", "pillar": "P25", "freq": 2.0, "seed": 8201},
    {"name": "euv_wafer_ae.onnx", "domain": "vision", "scenario": "83_semiconductor_euv_fab_wafer_inspect", "pillar": "P48", "freq": 2.2, "seed": 8301},
    {"name": "multi_utility_ae.onnx", "domain": "core", "scenario": "84_intercontinental_multi_utility_grid", "pillar": "P15", "freq": 1.4, "seed": 8401},
    {"name": "geothermal_f1_f14_ae.onnx", "domain": "ics", "scenario": "85_geothermal_microgrid_fault_storm", "pillar": "F2", "freq": 1.6, "seed": 8501},
    {"name": "telecom_vaccine_ae.onnx", "domain": "net", "scenario": "86_telecom_ransom_worm_active_honeynet", "pillar": "P03", "freq": 2.1, "seed": 8601},
    {"name": "lng_cbf_ae.onnx", "domain": "ics", "scenario": "87_lng_liquefaction_compressor_safety", "pillar": "P02", "freq": 1.3, "seed": 8701},
    {"name": "rtgs_pqc_ae.onnx", "domain": "net", "scenario": "88_central_bank_pqc_settlement_mesh", "pillar": "P04", "freq": 1.9, "seed": 8801},
    {"name": "blackstart_vault_ae.onnx", "domain": "ics", "scenario": "89_grid_blackstart_shamir_key_vault", "pillar": "P45", "freq": 1.7, "seed": 8901},
    # 12 Coupled RK4 Century Pillar L3 ONNX models
    {"name": "p12_ptp_jitter_ae.onnx", "domain": "net", "scenario": "", "pillar": "P12", "freq": 1.25, "seed": 1201},
    {"name": "p15_multi_utility_ae.onnx", "domain": "core", "scenario": "", "pillar": "P15", "freq": 1.45, "seed": 1501},
    {"name": "p24_uav_swarm_ae.onnx", "domain": "aerospace", "scenario": "", "pillar": "P24", "freq": 1.85, "seed": 2401},
    {"name": "p25_cobot_kinematics_ae.onnx", "domain": "motion", "scenario": "", "pillar": "P25", "freq": 2.05, "seed": 2501},
    {"name": "p31_nuclear_rod_ae.onnx", "domain": "ics", "scenario": "", "pillar": "P31", "freq": 1.55, "seed": 3101},
    {"name": "p37_bess_thermal_ae.onnx", "domain": "ics", "scenario": "", "pillar": "P37", "freq": 1.15, "seed": 3701},
    {"name": "p40_orbital_cbf_ae.onnx", "domain": "aerospace", "scenario": "", "pillar": "P40", "freq": 1.65, "seed": 4001},
    {"name": "p41_hvdc_synchro_ae.onnx", "domain": "ics", "scenario": "", "pillar": "P41", "freq": 2.25, "seed": 4101},
    {"name": "p48_surgical_vision_ae.onnx", "domain": "vision", "scenario": "", "pillar": "P48", "freq": 1.35, "seed": 4801},
    {"name": "p74_turbine_thd_ae.onnx", "domain": "ics", "scenario": "", "pillar": "P74", "freq": 1.75, "seed": 7401},
    {"name": "p89_surgical_clamp_ae.onnx", "domain": "motion", "scenario": "", "pillar": "P89", "freq": 2.15, "seed": 8902},
    {"name": "p92_cleanroom_vision_ae.onnx", "domain": "vision", "scenario": "", "pillar": "P92", "freq": 1.95, "seed": 9201},
]


class CompactAutoencoder32(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(32, 16),
            nn.ReLU(),
            nn.Linear(16, 6),
            nn.ReLU(),
            nn.Linear(6, 16),
            nn.ReLU(),
            nn.Linear(16, 32),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def _synthesize_domain_manifold(n: int, freq: float, seed: int, anomalous: bool) -> np.ndarray:
    rng = np.random.default_rng(seed)
    idx = np.arange(32, dtype=np.float32)[None, :] / 32.0
    phase = rng.uniform(0.0, 2.0 * np.pi, size=(n, 1)).astype(np.float32)
    amp = rng.uniform(0.65, 1.05, size=(n, 1)).astype(np.float32)
    base = amp * np.sin(2.0 * np.pi * freq * idx + phase) + 0.30 * np.cos(4.0 * np.pi * freq * idx - phase)
    x = base + rng.normal(0.0, 0.03, size=(n, 32)).astype(np.float32)
    if anomalous:
        mode = rng.integers(0, 3, size=n)
        for i in range(n):
            if mode[i] == 0:
                # Impulse / actuator step injection
                pos = int(rng.integers(4, 24))
                x[i, pos : pos + 6] += rng.choice([-1.0, 1.0]) * rng.uniform(1.1, 1.8)
            elif mode[i] == 1:
                # High-frequency harmonic spoof / jitter attack
                x[i] += 0.85 * np.sin(14.0 * np.pi * idx[0] + float(rng.uniform(0.0, 3.14)))
            else:
                # Stuck-at / sensor-blinding flatline drift
                x[i, 8:28] = rng.uniform(1.4, 2.2)
    return x.astype(np.float32)


def train_and_verify_one(spec: dict[str, Any], ov_core: ov.Core) -> dict[str, Any]:
    seed = int(spec["seed"])
    freq = float(spec["freq"])
    torch.manual_seed(seed)

    x_train = _synthesize_domain_manifold(2000, freq, seed + 1, anomalous=False)
    x_val_clean = _synthesize_domain_manifold(400, freq, seed + 2, anomalous=False)
    x_test_clean = _synthesize_domain_manifold(600, freq, seed + 3, anomalous=False)
    x_test_anom = _synthesize_domain_manifold(400, freq, seed + 4, anomalous=True)

    model = CompactAutoencoder32()
    opt = torch.optim.Adam(model.parameters(), lr=3e-3)
    loss_fn = nn.MSELoss()

    ds_t = torch.from_numpy(x_train)
    model.train()
    batch_sz = 128
    for _epoch in range(120):
        perm = torch.randperm(ds_t.size(0))
        for start in range(0, ds_t.size(0), batch_sz):
            xb = ds_t[perm[start : start + batch_sz]]
            opt.zero_grad()
            recon = model(xb)
            loss = loss_fn(recon, xb)
            loss.backward()
            opt.step()

    model.eval()
    CALIBRATED_DIR.mkdir(parents=True, exist_ok=True)
    out_path = CALIBRATED_DIR / spec["name"]
    dummy = torch.zeros((1, 32), dtype=torch.float32)

    try:
        torch.onnx.export(
            model,
            dummy,
            str(out_path),
            input_names=["input"],
            output_names=["reconstructed"],
            opset_version=17,
            do_constant_folding=True,
            dynamo=False,
        )
    except TypeError:
        torch.onnx.export(
            model,
            dummy,
            str(out_path),
            input_names=["input"],
            output_names=["reconstructed"],
            opset_version=17,
            do_constant_folding=True,
        )

    # Guarantee self-contained single-file .onnx (zero external .data sidecar).
    onnx_model = onnx.load(str(out_path))
    onnx.checker.check_model(onnx_model)
    onnx.save_model(onnx_model, str(out_path), save_as_external_data=False)

    # Verify via ONNX Runtime
    ort_sess = ort.InferenceSession(str(out_path), providers=["CPUExecutionProvider"])
    in_name = ort_sess.get_inputs()[0].name
    out_name = ort_sess.get_outputs()[0].name

    def _ort_rmse(arr: np.ndarray) -> np.ndarray:
        errs = np.empty(arr.shape[0], dtype=np.float32)
        for i in range(arr.shape[0]):
            pred = ort_sess.run([out_name], {in_name: arr[i : i + 1]})[0]
            errs[i] = float(np.sqrt(np.mean((arr[i : i + 1] - pred) ** 2)))
        return errs

    val_err = _ort_rmse(x_val_clean)
    thr = float(np.mean(val_err) + 3.0 * np.std(val_err))

    t0 = time.perf_counter()
    te_clean_err = _ort_rmse(x_test_clean)
    te_anom_err = _ort_rmse(x_test_anom)
    ort_us_per_frame = ((time.perf_counter() - t0) * 1e6) / float(len(x_test_clean) + len(x_test_anom))

    y_true = np.concatenate([np.zeros(len(te_clean_err), dtype=np.int64), np.ones(len(te_anom_err), dtype=np.int64)])
    y_score = np.concatenate([te_clean_err, te_anom_err])
    y_pred = (y_score > thr).astype(np.int64)

    auroc = float(roc_auc_score(y_true, y_score))
    f1 = float(f1_score(y_true, y_pred))
    prec = float(precision_score(y_true, y_pred, zero_division=0))
    rec = float(recall_score(y_true, y_pred, zero_division=0))

    # Verify identical inference via OpenVINO CPU
    ov_compiled = ov_core.compile_model(str(out_path), "CPU")
    ov_out_port = ov_compiled.output(0)
    ov_t0 = time.perf_counter()
    ov_sample_pred = ov_compiled(x_test_anom[:1])[ov_out_port]
    ov_us = (time.perf_counter() - ov_t0) * 1e6
    ort_sample_pred = ort_sess.run([out_name], {in_name: x_test_anom[:1]})[0]
    max_ov_ort_diff = float(np.max(np.abs(ov_sample_pred - ort_sample_pred)))

    # Copy into matching Scenario 79-89 models/ directory if applicable.
    scenario_copy = ""
    if spec["scenario"]:
        scen_models = CATALOG_DIR / spec["scenario"] / "models"
        if scen_models.parent.exists():
            scen_models.mkdir(parents=True, exist_ok=True)
            dst = scen_models / spec["name"]
            shutil.copy2(out_path, dst)
            scenario_copy = str(dst)

    passed = (auroc >= 0.95 and f1 >= 0.90 and max_ov_ort_diff < 1e-4)
    return {
        "name": spec["name"],
        "domain": spec["domain"],
        "pillar": spec["pillar"],
        "scenario": spec["scenario"],
        "path": str(out_path),
        "scenario_copy": scenario_copy,
        "bytes": out_path.stat().st_size,
        "threshold_rmse": round(thr, 6),
        "auroc": round(auroc, 6),
        "f1": round(f1, 6),
        "precision": round(prec, 6),
        "recall": round(rec, 6),
        "ort_us_per_frame": round(ort_us_per_frame, 2),
        "ov_single_us": round(ov_us, 2),
        "max_ov_ort_diff": max_ov_ort_diff,
        "status": "PASS" if passed else "FAIL",
    }


def main() -> int:
    ov_core = ov.Core()
    results = []
    for spec in MODEL_SPECS:
        r = train_and_verify_one(spec, ov_core)
        results.append(r)
        print(
            f"  [{r['status']}] {r['name']:<30s} bytes={r['bytes']:<6d} "
            f"AUROC={r['auroc']:.4f} F1={r['f1']:.4f} ort={r['ort_us_per_frame']:.1f}us diff={r['max_ov_ort_diff']:.2e}"
        )

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    total_bytes = sum(int(r["bytes"]) for r in results)

    ledger = {
        "suite": "aryorithm-l3-onnx-models-training-ledger",
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "author": "Kamran Saberifard, Department of Computer Engineering, Mehr Astan University, Astaneh-ye Ashrafiyeh, Iran",
        "summary": {"total": len(results), "pass": passed, "fail": failed, "total_bytes": total_bytes},
        "models": results,
    }
    LEDGER_OUT.parent.mkdir(parents=True, exist_ok=True)
    LEDGER_OUT.write_text(json.dumps(ledger, indent=2), encoding="utf-8")

    print(f"\n=== L3 ONNX TRAINING SUMMARY: PASS={passed} FAIL={failed} TOTAL_BYTES={total_bytes} | Ledger: {LEDGER_OUT} ===")
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    sys.exit(main())