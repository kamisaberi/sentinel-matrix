#!/usr/bin/env python3
# File: /home/kami/sentinel-matrix/tools/migrate_legacy_scenarios_01_78.py
# Author: Kamran Saberifard
# Affiliation: Department of Computer Engineering, Mehr Astan University,
#              Astaneh-ye Ashrafiyeh, Iran
# ==============================================================================
# ARYORITHM SENTINEL-MATRIX: REVERSIBLE LEGACY SCENARIO MIGRATOR (01-78)
# Migrates scenarios 01-78 in ~/.sentinel/scenarios/catalog/ to:
#   - read-only host Option A binaries/libs (incl. libsentinelfs.so & 5 guards)
#   - safe LD_LIBRARY_PATH precedence (/usr/local/lib:/usr/lib/x86_64-linux-gnu:...)
#   - isolated host Nexus ports (15051/19443/19444)
#   - prebuilt local images (avoiding redundant docker build overhead)
#   - corrected nexus.host IPs inside configs/nodes/*.yaml (fixes 84 mismatches)
# Creates a one-time non-destructive YAML backup and supports --dry-run / --restore.
# ==============================================================================

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path
from typing import Any

import yaml

CATALOG_DIR = Path.home() / ".sentinel" / "scenarios" / "catalog"
DEFAULT_BACKUP_DIR = Path("/home/kami/sentinel-docs/archive/legacy-scenarios-01-78-yaml-backup-2026-12-25")

NEXUS_IMAGE = "matrix_production_master_grid-nexus:latest"
EDGE_IMAGE = "matrix_production_master_grid-sentinel-edge-01:latest"
LD_PATH = "/usr/local/lib:/usr/lib/x86_64-linux-gnu:/usr/local/lib/matrix-deps"

HOST_NEXUS_MOUNTS: list[tuple[str, str]] = [
    ("/usr/local/bin/sentinel-nexus", "/usr/local/bin/sentinel-nexus"),
    ("/usr/local/bin/nexus-ctl", "/usr/local/bin/nexus-ctl"),
    ("/usr/local/bin/aryo-century", "/usr/local/bin/aryo-century"),
    ("/usr/local/bin/sentinel-shamir-vault", "/usr/local/bin/sentinel-shamir-vault"),
    ("/usr/local/lib/libsentinelfs.so", "/usr/local/lib/libsentinelfs.so"),
    ("/usr/local/lib/libblackbox.so.1.0.0", "/usr/local/lib/libblackbox.so.1"),
    ("/usr/local/lib/libxinfer.so.1.0.0", "/usr/local/lib/libxinfer.so.1"),
    ("/usr/local/lib/blackbox", "/usr/local/lib/blackbox"),
]

HOST_EDGE_MOUNTS: list[tuple[str, str]] = [
    ("/usr/local/bin/sentinel", "/usr/local/bin/sentinel"),
    ("/usr/local/bin/sentinel-ctl", "/usr/local/bin/sentinel-ctl"),
    ("/usr/local/bin/aryo-century", "/usr/local/bin/aryo-century"),
    ("/usr/local/bin/sentinel-shamir-vault", "/usr/local/bin/sentinel-shamir-vault"),
    ("/usr/local/lib/libsentinelfs.so", "/usr/local/lib/libsentinelfs.so"),
    ("/usr/local/lib/libblackbox.so.1.0.0", "/usr/local/lib/libblackbox.so.1"),
    ("/usr/local/lib/libxinfer.so.1.0.0", "/usr/local/lib/libxinfer.so.1"),
    ("/usr/local/lib/blackbox", "/usr/local/lib/blackbox"),
    ("/usr/local/lib/libics_guard.so", "/usr/local/lib/libics_guard.so"),
    ("/usr/local/lib/libccsds_guard.so", "/usr/local/lib/libccsds_guard.so"),
    ("/usr/local/lib/libnet_guard.so", "/usr/local/lib/libnet_guard.so"),
    ("/usr/local/lib/libmotion_guard.so", "/usr/local/lib/libmotion_guard.so"),
    ("/usr/local/lib/libvision_guard.so", "/usr/local/lib/libvision_guard.so"),
]

PORT_REMAP = {
    "50051:50051": "15051:50051",
    "9443:9443": "19443:9443",
    "9444:9444": "19444:9444",
}

LEGACY_DIR_RE = re.compile(r"^(0[1-9]|[1-6][0-9]|7[0-8])_")


def _mount_target(entry: str) -> str:
    s = entry[len("pack://"):] if entry.startswith("pack://") else entry
    parts = s.split(":")
    return parts[1] if len(parts) >= 2 else s


def _upsert_ro_mounts(existing: list[Any], additions: list[tuple[str, str]]) -> list[Any]:
    desired_by_target: dict[str, str] = {}
    for host_path, target in additions:
        if Path(host_path).exists():
            desired_by_target[target] = f"{host_path}:{target}:ro"

    updated: list[Any] = []
    seen_targets: set[str] = set()
    for item in existing:
        if not isinstance(item, str):
            updated.append(item)
            continue
        tgt = _mount_target(item)
        if tgt in desired_by_target:
            if tgt not in seen_targets:
                updated.append(desired_by_target[tgt])
                seen_targets.add(tgt)
            continue
        if tgt in seen_targets:
            continue
        updated.append(item)
        seen_targets.add(tgt)

    for tgt, mount_str in desired_by_target.items():
        if tgt not in seen_targets:
            updated.append(mount_str)
            seen_targets.add(tgt)
    return updated


def _upsert_ld_library_path(env: Any) -> Any:
    if isinstance(env, dict):
        out = dict(env)
        out["LD_LIBRARY_PATH"] = LD_PATH
        return out
    items = list(env) if isinstance(env, list) else []
    replaced = False
    out_list: list[Any] = []
    for entry in items:
        if isinstance(entry, str) and entry.startswith("LD_LIBRARY_PATH="):
            out_list.append(f"LD_LIBRARY_PATH={LD_PATH}")
            replaced = True
        else:
            out_list.append(entry)
    if not replaced:
        out_list.insert(0, f"LD_LIBRARY_PATH={LD_PATH}")
    return out_list


def _remap_nexus_ports(ports: Any) -> Any:
    if not isinstance(ports, list):
        return ports
    out = []
    for p in ports:
        if isinstance(p, str):
            stripped = p.strip()
            out.append(PORT_REMAP.get(stripped, stripped))
        else:
            out.append(p)
    return out


def _backup_scenario(scen_dir: Path, backup_root: Path) -> None:
    dst = backup_root / scen_dir.name
    sy = scen_dir / "scenario.yaml"
    if sy.exists():
        dst_sy = dst / "scenario.yaml"
        if not dst_sy.exists():
            dst_sy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(sy, dst_sy)
    nodes_dir = scen_dir / "configs" / "nodes"
    if nodes_dir.exists():
        for ny in nodes_dir.glob("*.yaml"):
            dst_ny = dst / "configs" / "nodes" / ny.name
            if not dst_ny.exists():
                dst_ny.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(ny, dst_ny)


def _restore_all(backup_root: Path, only_ids: set[int] | None) -> int:
    if not backup_root.exists():
        print(f"[-] Backup directory not found: {backup_root}")
        return 1
    restored = 0
    for bdir in sorted(backup_root.iterdir()):
        if not bdir.is_dir() or not LEGACY_DIR_RE.match(bdir.name):
            continue
        sid = int(bdir.name[:2])
        if only_ids is not None and sid not in only_ids:
            continue
        target = CATALOG_DIR / bdir.name
        if not target.exists():
            continue
        for f in bdir.rglob("*.yaml"):
            rel = f.relative_to(bdir)
            dest = target / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dest)
            restored += 1
    print(f"[+] Restored {restored} YAML file(s) from {backup_root}")
    return 0


def _fix_node_nexus_host(node_yaml: Path, expected_ip: str, dry_run: bool) -> bool:
    orig_text = node_yaml.read_text(encoding="utf-8")
    try:
        parsed = yaml.safe_load(orig_text) or {}
    except Exception:
        return False
    cur_host = str(((parsed.get("nexus") or {}).get("host")) or "")
    if not cur_host or cur_host == expected_ip:
        return False

    new_text, count = re.subn(
        r'(?m)^(\s*host:\s*)"?' + re.escape(cur_host) + r'"?(\s*)$',
        r'\1"' + expected_ip + r'"\2',
        orig_text,
        count=1,
    )
    if count == 0:
        return False

    # Validate YAML before writing.
    check_parsed = yaml.safe_load(new_text) or {}
    if str(((check_parsed.get("nexus") or {}).get("host")) or "") != expected_ip:
        raise RuntimeError(f"Post-edit nexus.host verification failed in {node_yaml}")

    if not dry_run:
        node_yaml.write_text(new_text, encoding="utf-8")
    return True


def migrate_one(
    scen_dir: Path,
    backup_root: Path,
    keep_build: bool,
    apply_changes: bool,
) -> tuple[bool, int]:
    sy = scen_dir / "scenario.yaml"
    if not sy.exists():
        return False, 0

    orig_raw = sy.read_text(encoding="utf-8")
    data = yaml.safe_load(orig_raw) or {}
    svcs = data.get("services")
    if not isinstance(svcs, dict) or "nexus" not in svcs:
        return False, 0

    # Migrate nexus
    nex = svcs["nexus"]
    if not keep_build:
        nex.pop("build", None)
        nex["image"] = NEXUS_IMAGE
    nex["ports"] = _remap_nexus_ports(nex.get("ports"))
    nex["volumes"] = _upsert_ro_mounts(list(nex.get("volumes") or []), HOST_NEXUS_MOUNTS)
    nex["environment"] = _upsert_ld_library_path(nex.get("environment"))

    nex_ip = None
    for net_v in (nex.get("networks") or {}).values():
        if isinstance(net_v, dict) and net_v.get("ipv4_address"):
            nex_ip = str(net_v["ipv4_address"])
            break

    # Migrate edge-* services
    for svc_name, svc_cfg in svcs.items():
        if not svc_name.startswith("edge-") or not isinstance(svc_cfg, dict):
            continue
        if not keep_build:
            svc_cfg.pop("build", None)
            svc_cfg["image"] = EDGE_IMAGE
        svc_cfg["volumes"] = _upsert_ro_mounts(list(svc_cfg.get("volumes") or []), HOST_EDGE_MOUNTS)
        svc_cfg["environment"] = _upsert_ld_library_path(svc_cfg.get("environment"))

        # Confirm zero duplicate container mount targets.
        seen: set[str] = set()
        for m in svc_cfg["volumes"]:
            if isinstance(m, str):
                tgt = _mount_target(m)
                if tgt in seen:
                    raise RuntimeError(f"Duplicate mount target {tgt} in {scen_dir.name}:{svc_name}")
                seen.add(tgt)

    new_yaml = yaml.safe_dump(data, sort_keys=False, default_flow_style=False)
    # Re-parse check before touching disk.
    reparsed = yaml.safe_load(new_yaml)
    if not isinstance(reparsed, dict) or "services" not in reparsed:
        raise RuntimeError(f"Serialized YAML invalid for {scen_dir.name}")

    if apply_changes:
        _backup_scenario(scen_dir, backup_root)
        sy.write_text(new_yaml, encoding="utf-8")

    fixed_nodes = 0
    if nex_ip:
        nodes_dir = scen_dir / "configs" / "nodes"
        if nodes_dir.exists():
            for ny in sorted(nodes_dir.glob("*.yaml")):
                if _fix_node_nexus_host(ny, nex_ip, dry_run=(not apply_changes)):
                    fixed_nodes += 1

    return True, fixed_nodes


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Reversibly migrate legacy scenarios 01-78 to Option A :ro mounts & isolated Nexus ports."
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview changes without modifying files.")
    parser.add_argument("--apply", action="store_true", help="Create YAML backup and apply migrations.")
    parser.add_argument("--restore", action="store_true", help="Restore YAML files from backup archive.")
    parser.add_argument("--only", default="", help="Comma-separated scenario IDs (e.g., 1,14,21,28,38,56).")
    parser.add_argument("--keep-build", action="store_true", help="Preserve build: blocks instead of image:.")
    parser.add_argument("--backup-dir", default=str(DEFAULT_BACKUP_DIR), help="Backup directory path.")
    args = parser.parse_args()

    only_ids: set[int] | None = None
    if args.only.strip():
        only_ids = {int(tok.strip()) for tok in args.only.split(",") if tok.strip()}

    backup_root = Path(args.backup_dir)
    if args.restore:
        return _restore_all(backup_root, only_ids)

    if not args.apply and not args.dry_run:
        args.dry_run = True

    scen_dirs = sorted([p for p in CATALOG_DIR.iterdir() if p.is_dir() and LEGACY_DIR_RE.match(p.name)])
    migrated = 0
    total_nodes_fixed = 0
    for d in scen_dirs:
        sid = int(d.name[:2])
        if only_ids is not None and sid not in only_ids:
            continue
        ok, fixed_n = migrate_one(d, backup_root, keep_build=args.keep_build, apply_changes=args.apply)
        if ok:
            migrated += 1
            total_nodes_fixed += fixed_n

    mode = "APPLIED" if args.apply else "DRY-RUN"
    print(f"[{mode}] Scenarios processed: {migrated} | node nexus.host IPs fixed: {total_nodes_fixed}")
    if args.apply:
        print(f"[BACKUP] Original YAMLs preserved in: {backup_root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())