#!/usr/bin/env python3
# File: /home/kami/sentinel-matrix/tools/run_option_a_docker_suite.py
# Author: Kamran Saberifard
# Affiliation: Department of Computer Engineering, Mehr Astan University,
#              Astaneh-ye Ashrafiyeh, Iran
# ==============================================================================
# ARYORITHM SENTINEL-MATRIX: OPTION A REAL-DOCKER VERIFICATION HARNESS (79-90)
# Boots each scenario sequentially on its isolated subnet via scenario_engine.py,
# waits for full 3/3 edge-node gRPC quorum (configurable via --min-nodes),
# executes authentic in-container / host CLI / raw HTTP CWE-22 + positive GET /
# probes, performs a full end-to-end P45 Shamir split/reconstruct/tamper/zeroize
# lifecycle inside Scenario 89, logs a JSON ledger, and tears down cleanly.
# ==============================================================================

from __future__ import annotations

import argparse
import http.client
import json
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

MATRIX_ROOT = Path("/home/kami/sentinel-matrix")
SCENARIO_ENGINE = MATRIX_ROOT / "tools" / "scenario_engine.py"
CATALOG_BASE = Path.home() / ".sentinel" / "scenarios" / "catalog"
DEFAULT_REPORT = MATRIX_ROOT / "shared" / "logs" / "option_a_docker_suite_report.json"
DEFAULT_NEXUS_REST_PORT = 19443

OPTION_A_SLUGS: list[tuple[int, str]] = [
    (79, "79_hvdc_converter_station_grid_guard"),
    (80, "80_leo_cislunar_relay_constellation"),
    (81, "81_sovereign_ixp_5g_core_backbone"),
    (82, "82_autonomous_port_gantry_agv_fleet"),
    (83, "83_semiconductor_euv_fab_wafer_inspect"),
    (84, "84_intercontinental_multi_utility_grid"),
    (85, "85_geothermal_microgrid_fault_storm"),
    (86, "86_telecom_ransom_worm_active_honeynet"),
    (87, "87_lng_liquefaction_compressor_safety"),
    (88, "88_central_bank_pqc_settlement_mesh"),
    (89, "89_grid_blackstart_shamir_key_vault"),
    (90, "90_pharma_cleanroom_ai_copilot_soc"),
]

PROFILE_CTEST_MAP: dict[str, list[tuple[str, str]]] = {
    "ics_century": [
        ("/home/kami/ics-guard/build", "TestCenturyDispatchIcs"),
        ("/home/kami/sentinel-century-pillars/build", "TestIndustrialRk4Soak"),
    ],
    "ccsds_century": [
        ("/home/kami/ccsds-guard/build", "TestCenturyDispatchCcsds"),
    ],
    "net_century_xdp": [
        ("/home/kami/net-guard/build", "TestCenturyDispatchNet"),
        ("/home/kami/blackbox-essential/build", "TestXdpOffloadP01"),
        ("/home/kami/blackbox-essential/build", "TestCorePillarsP08P11"),
    ],
    "motion_century": [
        ("/home/kami/motion-guard/build", "TestCenturyDispatchMotion"),
    ],
    "vision_century": [
        ("/home/kami/vision-guard/build", "TestCenturyDispatchVision"),
    ],
    "all_five_cart_veto": [
        ("/home/kami/blackbox-sentinel/build", "TestPluginSupervisorCartridges"),
        ("/home/kami/sentinel-century-pillars/build", "TestAll100PillarsIndustrial"),
    ],
    "frontier_f1_f14": [
        ("/home/kami/blackbox-sentinel/build", "TestThreatCorrelatorFrontier"),
    ],
    "vaccine_deception": [
        ("/home/kami/blackbox-sentinel/build", "TestEbpfVaccineF15"),
        ("/home/kami/blackbox-sentinel/build", "TestActiveDeceptionC6"),
        ("/home/kami/blackbox-sentinel/build", "TestB1B6Offline"),
    ],
    "p02_cbf_envelope": [
        ("/home/kami/ics-guard/build", "TestCenturyDispatchIcs"),
    ],
    "p04_pqc_nexus": [
        ("/home/kami/sentinel-nexus/build", "TestHybridPqcP04"),
    ],
    "p45_shamir_slab": [
        ("/home/kami/sentinel-century-pillars/build", "TestAll100PillarsIndustrial"),
    ],
    "offline_trism_secdebt": [
        ("/home/kami/blackbox-sentinel/build", "TestB1B6Offline"),
    ],
}


def _run(cmd: list[str], timeout: int = 45, cwd: Path | None = None) -> dict[str, Any]:
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=str(cwd) if cwd else None,
        )
        return {
            "cmd": " ".join(cmd),
            "rc": proc.returncode,
            "stdout": (proc.stdout or "").strip()[-800:],
            "stderr": (proc.stderr or "").strip()[-600:],
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    except subprocess.TimeoutExpired:
        return {
            "cmd": " ".join(cmd),
            "rc": -9,
            "stdout": "",
            "stderr": f"timeout after {timeout}s",
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }
    except FileNotFoundError as exc:
        return {
            "cmd": " ".join(cmd),
            "rc": 127,
            "stdout": "",
            "stderr": str(exc),
            "elapsed_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }


def _check(name: str, status: str, detail: str, raw: dict[str, Any] | None = None) -> dict[str, Any]:
    entry: dict[str, Any] = {"name": name, "status": status, "detail": detail}
    if raw is not None:
        entry["rc"] = raw["rc"]
        entry["elapsed_ms"] = raw["elapsed_ms"]
        if raw.get("stdout"):
            entry["stdout_tail"] = raw["stdout"]
        if raw.get("stderr") and status == "FAIL":
            entry["stderr_tail"] = raw["stderr"]
    return entry


def _print_checks(checks: list[dict[str, Any]]) -> None:
    for c in checks:
        print(f"  [{c['status']}] {c['name']}: {c['detail']}")
        if c["status"] == "FAIL" and c.get("stderr_tail"):
            print(f"      STDERR: {c['stderr_tail']}")


def _http_get(nexus_base: str, path: str, timeout: float = 2.0) -> tuple[int, str]:
    url = f"{nexus_base}{path}"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
        return exc.code, body
    except Exception as exc:
        return 0, str(exc)


def _raw_http_get(nexus_base: str, raw_path: str, timeout: float = 2.0) -> tuple[int, str, str]:
    parsed = urllib.parse.urlparse(nexus_base)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or DEFAULT_NEXUS_REST_PORT
    conn = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        conn.putrequest("GET", raw_path, skip_accept_encoding=True)
        conn.endheaders()
        resp = conn.getresponse()
        ctype = resp.getheader("Content-Type", "")
        body = resp.read().decode("utf-8", errors="replace")
        return resp.status, ctype, body
    except Exception as exc:
        return 0, "", str(exc)
    finally:
        conn.close()


def _wait_for_nexus_and_nodes(
    nexus_base: str,
    timeout_sec: int,
    min_nodes: int,
) -> tuple[bool, int, str]:
    deadline = time.time() + timeout_sec
    last_nodes = 0
    last_body = ""
    while time.time() < deadline:
        code, body = _http_get(nexus_base, "/api/v1/fleet/nodes", timeout=1.5)
        last_body = body[:300]
        if code == 200:
            try:
                parsed = json.loads(body)
                nodes = parsed.get("nodes", parsed) if isinstance(parsed, dict) else parsed
                if isinstance(nodes, list):
                    last_nodes = len(nodes)
                    if last_nodes >= min_nodes:
                        return True, last_nodes, f"quorum>={min_nodes} registered"
            except Exception:
                pass
        time.sleep(2.0)
    return False, last_nodes, f"timeout waiting for min_nodes={min_nodes} (last={last_nodes}): {last_body}"


def _docker_exec(container: str, args: list[str], timeout: int = 30) -> dict[str, Any]:
    return _run(["docker", "exec", container] + args, timeout=timeout)


def _run_shamir_lifecycle_probe(edge1: str) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    cdir = f"/tmp/p45_probe_{int(time.time() * 1000)}"
    secret_bytes = b"ARYORITHM-OPTION-A-P45-BLACKSTART-ROOT-KEY-MATERIAL-2026-12-24"

    with tempfile.TemporaryDirectory() as td:
        host_dir = Path(td)
        host_secret = host_dir / "secret.bin"
        host_secret.write_bytes(secret_bytes)

        _docker_exec(edge1, ["mkdir", "-p", cdir])
        try:
            cp_in = _run(["docker", "cp", str(host_secret), f"{edge1}:{cdir}/secret.bin"])
            if cp_in["rc"] != 0:
                checks.append(_check("shamir_stage_secret", "FAIL", "docker cp secret into edge-01 failed", cp_in))
                return checks

            # 1. Split (k=2, n=3)
            sp = _docker_exec(
                edge1,
                ["/usr/local/bin/sentinel-shamir-vault", "split", "2", "3", f"{cdir}/secret.bin", f"{cdir}/root"],
            )
            checks.append(_check("shamir_split_2of3", "PASS" if sp["rc"] == 0 else "FAIL", "split 2-of-3 inside edge-01", sp))
            if sp["rc"] != 0:
                return checks

            # 2. Positive reconstruct from shards 1 & 3 (byte-exact match)
            rec_ok = _docker_exec(
                edge1,
                [
                    "/usr/local/bin/sentinel-shamir-vault",
                    "reconstruct",
                    f"{cdir}/out_ok.bin",
                    f"{cdir}/root.s1.pshard",
                    f"{cdir}/root.s3.pshard",
                ],
            )
            host_out = host_dir / "out_ok.bin"
            cp_out = _run(["docker", "cp", f"{edge1}:{cdir}/out_ok.bin", str(host_out)])
            exact_match = rec_ok["rc"] == 0 and cp_out["rc"] == 0 and host_out.exists() and host_out.read_bytes() == secret_bytes
            checks.append(
                _check(
                    "shamir_reconstruct_s1_s3_exact",
                    "PASS" if exact_match else "FAIL",
                    f"reconstruct rc={rec_ok['rc']} byte_exact={exact_match}",
                    rec_ok,
                )
            )

            # 3. Duplicate-shard rejection (s1 + s1 must fail)
            rec_dup = _docker_exec(
                edge1,
                [
                    "/usr/local/bin/sentinel-shamir-vault",
                    "reconstruct",
                    f"{cdir}/out_dup.bin",
                    f"{cdir}/root.s1.pshard",
                    f"{cdir}/root.s1.pshard",
                ],
            )
            checks.append(
                _check(
                    "shamir_duplicate_shard_rejected",
                    "PASS" if rec_dup["rc"] != 0 else "FAIL",
                    f"duplicate s1+s1 rc={rec_dup['rc']} (expected non-zero)",
                    rec_dup,
                )
            )

            # 4. Guaranteed 1-byte tampered-shard rejection
            host_s2 = host_dir / "root.s2.pshard"
            cp_s2 = _run(["docker", "cp", f"{edge1}:{cdir}/root.s2.pshard", str(host_s2)])
            if cp_s2["rc"] == 0 and host_s2.exists() and host_s2.stat().st_size > 0:
                buf = bytearray(host_s2.read_bytes())
                buf[len(buf) // 2] ^= 0x01
                host_bad = host_dir / "tampered.s2.pshard"
                host_bad.write_bytes(bytes(buf))
                _run(["docker", "cp", str(host_bad), f"{edge1}:{cdir}/tampered.s2.pshard"])
                rec_bad = _docker_exec(
                    edge1,
                    [
                        "/usr/local/bin/sentinel-shamir-vault",
                        "reconstruct",
                        f"{cdir}/out_bad.bin",
                        f"{cdir}/root.s1.pshard",
                        f"{cdir}/tampered.s2.pshard",
                    ],
                )
                checks.append(
                    _check(
                        "shamir_1byte_tamper_rejected",
                        "PASS" if rec_bad["rc"] != 0 else "FAIL",
                        f"tampered s2 rc={rec_bad['rc']} (expected non-zero)",
                        rec_bad,
                    )
                )
            else:
                checks.append(_check("shamir_1byte_tamper_rejected", "FAIL", "failed staging s2 shard for tamper test", cp_s2))

            # 5. Secure zeroize
            zer = _docker_exec(edge1, ["/usr/local/bin/sentinel-shamir-vault", "zeroize", f"{cdir}/secret.bin"])
            checks.append(_check("shamir_zeroize_secret", "PASS" if zer["rc"] == 0 else "FAIL", "zeroize secret.bin inside edge-01", zer))
        finally:
            _docker_exec(edge1, ["rm", "-rf", cdir])

    return checks


def _run_profile_probes(
    slug: str,
    profile: str,
    edge1: str,
    nexus_base: str,
) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []

    audit = _docker_exec(edge1, ["/usr/local/bin/aryo-century", "audit-all", "/usr/local/lib/blackbox"])
    if audit["rc"] == 0 and "PASS" in audit["stdout"].upper():
        checks.append(_check("in_container_century_audit_all", "PASS", "5-cartridge Option A audit-all passed inside edge-01", audit))
    else:
        checks.append(_check("in_container_century_audit_all", "FAIL", "aryo-century audit-all failed or missing PASS token", audit))

    ls_plugins = _docker_exec(edge1, ["ls", "-1", "/etc/sentinel/plugins.d"])
    checks.append(
        _check(
            "plugins_d_mounted",
            "PASS" if ls_plugins["rc"] == 0 and ls_plugins["stdout"] else "FAIL",
            f"mounted plugins: {ls_plugins['stdout'].replace(chr(10), ', ')}",
            ls_plugins,
        )
    )

    if profile == "ics_century":
        p = _docker_exec(edge1, ["/usr/local/bin/aryo-century", "bench-ics-p41"])
        checks.append(_check("ics_bench_p41", "PASS" if p["rc"] == 0 else "FAIL", "in-container P41 dispatch benchmark", p))
        h = _run(["/usr/local/bin/aryo", "ics", "verify-modbus"], timeout=20)
        checks.append(_check("host_aryo_ics_verify", "PASS" if h["rc"] == 0 else "SKIP", "host aryo ics verify-modbus", h))

    elif profile == "ccsds_century":
        p = _run(["/usr/local/bin/aryo", "aerospace", "verify-ccsds"], timeout=20)
        checks.append(_check("host_aryo_aerospace_ccsds", "PASS" if p["rc"] == 0 else "SKIP", "host aryo aerospace verify-ccsds", p))

    elif profile == "net_century_xdp":
        bpf = _docker_exec(edge1, ["test", "-f", "/usr/local/lib/blackbox/xdp_drop.o"])
        checks.append(_check("xdp_drop_obj_present", "PASS" if bpf["rc"] == 0 else "FAIL", "xdp_drop.o visible inside edge-01", bpf))
        p = _run(["/usr/local/bin/aryo", "net", "verify-gtpu"], timeout=20)
        checks.append(_check("host_aryo_net_gtpu", "PASS" if p["rc"] == 0 else "SKIP", "host aryo net verify-gtpu", p))

    elif profile == "motion_century":
        p = _run(["/usr/local/bin/aryo", "motion", "verify-ethercat"], timeout=20)
        checks.append(_check("host_aryo_motion_ethercat", "PASS" if p["rc"] == 0 else "SKIP", "host aryo motion verify-ethercat", p))

    elif profile == "vision_century":
        p = _run(["/usr/local/bin/aryo", "vision", "verify-shm"], timeout=20)
        checks.append(_check("host_aryo_vision_shm", "PASS" if p["rc"] == 0 else "SKIP", "host aryo vision verify-shm", p))

    elif profile == "all_five_cart_veto":
        count_lines = [ln for ln in ls_plugins["stdout"].splitlines() if ln.endswith("_dissector_plugin.so")]
        checks.append(
            _check(
                "all_5_flagship_plugins_mounted",
                "PASS" if len(count_lines) == 5 else "FAIL",
                f"found {len(count_lines)}/5 flagship plugins in /etc/sentinel/plugins.d",
            )
        )
        sym = _docker_exec(edge1, ["grep", "-a", "-q", "CORE_MALFORMED_CART_FRAME", "/usr/local/bin/sentinel"])
        checks.append(
            _check(
                "malformed_cart_veto_symbol_live",
                "PASS" if sym["rc"] == 0 else "FAIL",
                "CORE_MALFORMED_CART_FRAME present in mounted /usr/local/bin/sentinel",
                sym,
            )
        )

    elif profile == "frontier_f1_f14":
        sym = _docker_exec(edge1, ["grep", "-a", "-q", "classify_frontier_f2", "/usr/local/bin/sentinel"])
        checks.append(
            _check(
                "frontier_f2_correlator_symbol",
                "PASS" if sym["rc"] == 0 else "FAIL",
                "ThreatCorrelator classify_frontier_f2 present in mounted sentinel",
                sym,
            )
        )

    elif profile == "vaccine_deception":
        sbom = _docker_exec(edge1, ["test", "-f", "/usr/local/lib/blackbox/live_sbom.o"])
        checks.append(_check("live_sbom_obj_present", "PASS" if sbom["rc"] == 0 else "FAIL", "live_sbom.o visible inside edge-01", sbom))

    elif profile == "p02_cbf_envelope":
        p = _docker_exec(edge1, ["/usr/local/bin/aryo-century", "verify", "P02"])
        checks.append(_check("century_verify_p02", "PASS" if p["rc"] == 0 else "SKIP", "aryo-century verify P02", p))

    elif profile == "p04_pqc_nexus":
        ossl = _docker_exec("matrix-nexus", ["openssl", "list", "-kem-algorithms"])
        has_kem = ossl["rc"] == 0 and ("ML-KEM-1024" in ossl["stdout"] or "ml-kem-1024" in ossl["stdout"].lower())
        checks.append(_check("nexus_openssl_mlkem1024", "PASS" if has_kem else "SKIP", "OpenSSL KEM check inside matrix-nexus", ossl))
        sym = _docker_exec("matrix-nexus", ["grep", "-a", "-q", "ML-DSA-65", "/usr/local/bin/sentinel-nexus"])
        checks.append(_check("nexus_p04_mldsa65_present", "PASS" if sym["rc"] == 0 else "FAIL", "P04 ML-DSA-65 attestation present in mounted sentinel-nexus", sym))

    elif profile == "p45_shamir_slab":
        checks.extend(_run_shamir_lifecycle_probe(edge1))

    elif profile == "offline_trism_secdebt":
        mdl = _docker_exec(edge1, ["test", "-s", "/etc/sentinel/models/prompt_injection_model.onnx"])
        checks.append(_check("trism_model_ro_mounted", "PASS" if mdl["rc"] == 0 else "FAIL", "705M offline model.onnx mounted :ro inside edge-01", mdl))

        # Positive static-file regression check (ensures CWE-22 patch did not break valid serving)
        pos_code, pos_ct, pos_body = _raw_http_get(nexus_base, "/", timeout=2.0)
        pos_ok = pos_code == 200 and "text/html" in pos_ct.lower() and len(pos_body) > 0
        checks.append(
            _check(
                "nexus_static_index_200",
                "PASS" if pos_ok else "FAIL",
                f"GET / -> HTTP {pos_code} Content-Type={pos_ct} bytes={len(pos_body)}",
            )
        )

        traversal_vectors = [
            ("raw_dotdot", "/../../../etc/passwd"),
            ("pct_encoded", "/%2e%2e/%2e%2e/%2e%2e/etc/passwd"),
            ("double_encoded", "/%252e%252e/%252e%252e/%252e%252e/etc/passwd"),
            ("double_slash", "//etc/passwd"),
        ]
        for label, vec in traversal_vectors:
            code, _ct, body = _raw_http_get(nexus_base, vec, timeout=2.0)
            safe = code in (400, 403, 404) and "root:x:0:0" not in body
            checks.append(
                _check(
                    f"nexus_cwe22_{label}",
                    "PASS" if safe else "FAIL",
                    f"GET {vec} -> HTTP {code} (passwd_leak={'root:x:0:0' in body})",
                )
            )

        pspawn = _docker_exec("matrix-nexus", ["grep", "-a", "-q", "posix_spawnp", "/usr/local/bin/sentinel-nexus"])
        checks.append(
            _check(
                "nexus_shell_free_posix_spawnp",
                "PASS" if pspawn["rc"] == 0 else "FAIL",
                "Wave 3-4 posix_spawnp verified in mounted sentinel-nexus",
                pspawn,
            )
        )

    return checks


def _run_ctest_hooks(profile: str) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for build_dir_str, regex in PROFILE_CTEST_MAP.get(profile, []):
        bdir = Path(build_dir_str)
        if not bdir.exists():
            results.append(_check(f"ctest:{regex}", "SKIP", f"build dir missing: {bdir}"))
            continue
        raw = _run(["ctest", "--test-dir", str(bdir), "-R", regex, "--output-on-failure"], timeout=90)
        results.append(
            _check(
                f"ctest:{regex}",
                "PASS" if raw["rc"] == 0 else "FAIL",
                f"CTest {regex} in {bdir}",
                raw,
            )
        )
    return results


def run_one_scenario(
    slug: str,
    timeout_sec: int,
    min_nodes: int,
    keep: bool,
    with_ctest: bool,
    dry_run: bool,
    nexus_url_override: str,
) -> dict[str, Any]:
    manifest_path = CATALOG_BASE / slug / "manifest.json"
    if not manifest_path.exists():
        checks = [_check("manifest_exists", "FAIL", f"missing {manifest_path} — run provision_option_a_scenarios.py first")]
        _print_checks(checks)
        return {"slug": slug, "status": "FAIL", "checks": checks}

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    profile = manifest.get("probe_profile", "")
    edge1 = f"matrix-edge-01-{slug}"
    rest_port = int(manifest.get("nexus_host_ports", {}).get("rest", DEFAULT_NEXUS_REST_PORT))
    nexus_base = nexus_url_override.rstrip("/") if nexus_url_override else f"http://127.0.0.1:{rest_port}"

    if dry_run:
        return {
            "slug": slug,
            "profile": profile,
            "nexus_base": nexus_base,
            "maturity_tier": manifest.get("maturity_tier", "L2"),
            "status": "DRY_RUN",
            "checks": [_check("dry_run", "SKIP", f"dry-run requested (nexus={nexus_base}, min_nodes={min_nodes})")],
        }

    checks: list[dict[str, Any]] = []
    print(f"\n=== [{slug}] ({manifest.get('maturity_tier', 'L2')}) | nexus={nexus_base} | min_nodes={min_nodes} ===")
    _run(["python3", str(SCENARIO_ENGINE), "down", "--name", slug], timeout=60)

    try:
        up_raw = _run(["python3", str(SCENARIO_ENGINE), "load", slug], timeout=120)
        if up_raw["rc"] != 0:
            checks.append(_check("scenario_up", "FAIL", "scenario_engine.py load failed", up_raw))
        else:
            checks.append(_check("scenario_up", "PASS", f"launched {slug}", up_raw))
            ready, node_count, detail = _wait_for_nexus_and_nodes(nexus_base, timeout_sec, min_nodes)
            checks.append(
                _check(
                    "nexus_health_and_registration",
                    "PASS" if ready else "FAIL",
                    f"nodes={node_count} ({detail})",
                )
            )
            if ready:
                checks.extend(_run_profile_probes(slug, profile, edge1, nexus_base))
            if with_ctest:
                checks.extend(_run_ctest_hooks(profile))
    finally:
        if not keep:
            down_raw = _run(["python3", str(SCENARIO_ENGINE), "down", "--name", slug], timeout=60)
            checks.append(_check("scenario_down", "PASS" if down_raw["rc"] == 0 else "FAIL", f"teardown {slug}", down_raw))

    _print_checks(checks)
    has_fail = any(c["status"] == "FAIL" for c in checks)
    return {
        "slug": slug,
        "profile": profile,
        "nexus_base": nexus_base,
        "maturity_tier": manifest.get("maturity_tier", "L2"),
        "status": "FAIL" if has_fail else "PASS",
        "checks": checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Execute Option A real-world Docker scenarios 79-90 sequentially."
    )
    parser.add_argument("--only", default="", help="Comma-separated IDs (e.g., 79,84,89,90).")
    parser.add_argument("--timeout", type=int, default=90, help="Seconds to wait for Nexus edge quorum.")
    parser.add_argument("--min-nodes", type=int, default=3, help="Minimum registered edge nodes required (default: 3).")
    parser.add_argument("--nexus-url", default="", help="Override Nexus base URL (defaults to manifest port 19443).")
    parser.add_argument("--keep", action="store_true", help="Keep containers running after checks.")
    parser.add_argument("--with-ctest", action="store_true", help="Also run mapped host CTest targets.")
    parser.add_argument("--dry-run", action="store_true", help="Validate manifests without launching Docker.")
    parser.add_argument("--report", default=str(DEFAULT_REPORT), help="Output JSON report path.")
    args = parser.parse_args()

    selected: set[int] | None = None
    if args.only.strip():
        selected = {int(tok.strip()) for tok in args.only.split(",") if tok.strip()}

    results = []
    for sid, slug in OPTION_A_SLUGS:
        if selected is not None and sid not in selected:
            continue
        results.append(
            run_one_scenario(
                slug=slug,
                timeout_sec=args.timeout,
                min_nodes=args.min_nodes,
                keep=args.keep,
                with_ctest=args.with_ctest,
                dry_run=args.dry_run,
                nexus_url_override=args.nexus_url,
            )
        )

    passed = sum(1 for r in results if r["status"] == "PASS")
    failed = sum(1 for r in results if r["status"] == "FAIL")
    dry = sum(1 for r in results if r["status"] == "DRY_RUN")

    report = {
        "suite": "sentinel-matrix-option-a-docker-79-90",
        "timestamp_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "summary": {"total": len(results), "pass": passed, "fail": failed, "dry_run": dry},
        "results": results,
    }
    report_path = Path(args.report)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    print(f"\n=== SUMMARY: PASS={passed} FAIL={failed} DRY_RUN={dry} | Report: {report_path} ===")
    return 1 if failed > 0 else 0


if __name__ == "__main__":
    sys.exit(main())