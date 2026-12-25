#!/usr/bin/env python3
# File: /home/kami/sentinel-matrix/tools/register_option_a_aryo_recipes.py
# Author: Kamran Saberifard
# Affiliation: Department of Computer Engineering, Mehr Astan University,
#              Astaneh-ye Ashrafiyeh, Iran
# ==============================================================================
# Registers Option A real-world scenarios 79-90 inside
# /home/kami/sentinel-stack/scenarios/scripts/ so `aryo scenario list-recipes`
# and `aryo scenario provision <slug> [--up|--down|--force]` manage them without
# overwriting verified :ro Option A mounts or downloading external assets.
# ==============================================================================

from __future__ import annotations

import argparse
import sys
from pathlib import Path

SCRIPTS_DIR = Path("/home/kami/sentinel-stack/scenarios/scripts")

OPTION_A_RECIPES: list[tuple[int, str, str]] = [
    (79, "79_hvdc_converter_station_grid_guard", "500 kV HVDC Converter Station & Synchrophasor Protection Guard"),
    (80, "80_leo_cislunar_relay_constellation", "Deep-Space & LEO Cislunar Relay Ground-Station Constellation"),
    (81, "81_sovereign_ixp_5g_core_backbone", "Sovereign Telecom IXP, 5G Core UPF & Line-Rate XDP Edge"),
    (82, "82_autonomous_port_gantry_agv_fleet", "Automated Container-Port Gantry Crane & AGV Kinematics Fleet"),
    (83, "83_semiconductor_euv_fab_wafer_inspect", "Air-Gapped EUV Lithography Fab & Optical Wafer Inspection Line"),
    (84, "84_intercontinental_multi_utility_grid", "Regional Power-Water-Rail-Space Coupled Multi-Utility Fabric"),
    (85, "85_geothermal_microgrid_fault_storm", "Geothermal Microgrid Sensor Storm & Fault-vs-Attack Triage"),
    (86, "86_telecom_ransom_worm_active_honeynet", "National Telecom Core Worm Containment & Active Deception Honeynet"),
    (87, "87_lng_liquefaction_compressor_safety", "LNG Liquefaction Train & Compressor Safety-Envelope Certification"),
    (88, "88_central_bank_pqc_settlement_mesh", "Central-Bank Cross-Border Settlement Mesh & PQC Quorum Custody"),
    (89, "89_grid_blackstart_shamir_key_vault", "National Grid Black-Start Threshold Key Vault & Forensic Custody"),
    (90, "90_pharma_cleanroom_ai_copilot_soc", "Air-Gapped Pharmaceutical Cleanroom AI Copilot & Hardened SOC"),
]

TEMPLATE = """#!/usr/bin/env bash
# File: /home/kami/sentinel-stack/scenarios/scripts/{slug}.sh
# Author: Kamran Saberifard, Department of Computer Engineering,
#         Mehr Astan University, Astaneh-ye Ashrafiyeh, Iran
# Option A Real-World Scenario Recipe ({sid}): {title}

SCENARIO_ID="{sid}"
SCENARIO_SLUG="{slug}"
MATRIX_DIR="${{MATRIX_ROOT:-/home/kami/sentinel-matrix}}"
PROV_PY="${{MATRIX_DIR}}/tools/provision_option_a_scenarios.py"
ENG_PY="${{MATRIX_DIR}}/tools/scenario_engine.py"
SSFS_PY="/home/kami/sentinel-fs/python"

DO_UP="false"
DO_DOWN="false"
DO_FORCE=""

for arg in "$@"; do
    case "$arg" in
        --up)    DO_UP="true" ;;
        --down)  DO_DOWN="true" ;;
        --force) DO_FORCE="--force" ;;
    esac
done

if [ "$DO_DOWN" = "true" ]; then
    PYTHONPATH="${{SSFS_PY}}:${{PYTHONPATH:-}}" python3 "${{ENG_PY}}" down --name "${{SCENARIO_SLUG}}"
    exit $?
fi

if [ -n "$DO_FORCE" ]; then
    PYTHONPATH="${{SSFS_PY}}:${{PYTHONPATH:-}}" python3 "${{PROV_PY}}" --only "${{SCENARIO_ID}}" --force
else
    PYTHONPATH="${{SSFS_PY}}:${{PYTHONPATH:-}}" python3 "${{PROV_PY}}" --only "${{SCENARIO_ID}}"
fi
RC=$?
if [ "$RC" -ne 0 ]; then
    exit "$RC"
fi

if [ "$DO_UP" = "true" ]; then
    PYTHONPATH="${{SSFS_PY}}:${{PYTHONPATH:-}}" python3 "${{ENG_PY}}" load "${{SCENARIO_SLUG}}"
    exit $?
fi

exit 0
"""


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Register Option A scenarios 79-90 inside aryo scenario list-recipes."
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview scripts without writing.")
    args = parser.parse_args()

    if not SCRIPTS_DIR.exists():
        print(f"[-] Scripts directory missing: {SCRIPTS_DIR}")
        return 1

    written = 0
    for sid, slug, title in OPTION_A_RECIPES:
        dest = SCRIPTS_DIR / f"{slug}.sh"
        body = TEMPLATE.format(sid=sid, slug=slug, title=title)
        if args.dry_run:
            print(f"[DRY-RUN] would write {dest}")
        else:
            dest.write_text(body, encoding="utf-8")
            dest.chmod(0o755)
            print(f"[OK] Registered {dest}")
        written += 1

    print(f"[+] {'Planned' if args.dry_run else 'Registered'} {written} Option A aryo recipe(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())