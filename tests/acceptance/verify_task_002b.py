#!/usr/bin/env python3
"""Independent black-box acceptance checks for TASK-002B (K=1, 256x14 ROM, rho & controls).

Strictly read-only against Codex's workspace files (experiments/p4_3b, results/p4_3b,
build/p4_3b), tagged p4-3-task002-pass, TASK-001 archive, reference/, and ../BP_LCGCD_CProject.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "results" / "p4_3b"
BUILD_DIR = ROOT / "build" / "p4_3b"
OLD_REPO = ROOT.parent / "BP_LCGCD_CProject"

ALLOWED_AGY_MOD_PREFIXES = (
    "AGENTS.md",
    "docs/",
    "literature/",
    "tests/acceptance/",
)

ALLOWED_UNTRACKED_PREFIXES = ALLOWED_AGY_MOD_PREFIXES + (
    "experiments/p4_3b/",
    "results/p4_3b/",
)

EXPECTED_GROSS_SHA = {
    "hx.txt": "9165775604f7b52ecae8ec282f68bf70cf98131f664fff5c22e737f239ac382a",
    "hz.txt": "dd40e839fa3101e472a09081e0ad2a6b694db8b30c5b1b6f67366c9234a035e9",
}

T2B_DELIVERABLES = (
    "b1_k1_budget_7020.csv",
    "b1_k1_ports_e2e.csv",
    "b1_k4_shapes.csv",
    "b1_memory.csv",
    "b1_u9_alternative.csv",
    "b2_rho_enriched.csv",
    "b2_u9_verify.csv",
    "b3_same_frontend_baselines.csv",
    "b1_rom_equiv.json",
    "b4_task003_card.json",
    "P4_3B_REFINE_REPORT.md",
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_csv(name: str) -> list[dict[str, str]]:
    with (RESULTS_DIR / name).open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def check_integrity_and_boundaries() -> None:
    subprocess.run(
        ["sha256sum", "--check", "--quiet", "reference.sha256", "results.sha256"],
        cwd=ROOT,
        check=True,
    )

    diff_res = subprocess.run(
        [
            "git",
            "diff",
            "p4-3-task002-pass",
            "--",
            "experiments/p4_3/",
            "results/p4_3/",
            "experiments/gate_7020/",
            "results/gate_7020/",
            "codes/",
            "model/",
            "architecture/",
            "verification/",
            "reference/",
            "CMakeLists.txt",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert not diff_res.stdout.strip(), f"Frozen/tagged paths modified:\n{diff_res.stdout}"

    git_res = subprocess.run(
        ["git", "status", "--porcelain", "-uall"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    for line in git_res.stdout.splitlines():
        status = line[:2]
        path = line[3:].strip()
        if status == "??":
            assert any(
                path == p or path.startswith(p) for p in ALLOWED_UNTRACKED_PREFIXES
            ), f"Untracked path outside allowed directories: {path}"
        else:
            assert any(
                path == p or path.startswith(p) for p in ALLOWED_AGY_MOD_PREFIXES
            ), f"Modified tracked file outside agy doc dirs: {line}"

    old_res = subprocess.run(
        ["git", "-C", str(OLD_REPO), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert not old_res.stdout.strip(), f"Read-only old repo dirty: {old_res.stdout}"

    for fname, expected in EXPECTED_GROSS_SHA.items():
        actual = sha256_file(BUILD_DIR / "matrices" / "gross" / fname)
        assert actual == expected, f"Gross {fname} SHA mismatch: {actual} != {expected}"

    log_lines = (RESULTS_DIR / "p4_3b.log").read_text(encoding="utf-8").splitlines()
    logged: dict[str, str] = {}
    for line in log_lines[-20:]:
        parts = line.split()
        if len(parts) == 2 and parts[1].startswith("results/p4_3b/"):
            logged[Path(parts[1]).name] = parts[0]
    for fname in T2B_DELIVERABLES:
        assert fname in logged, f"{fname} missing from p4_3b.log tail"
        actual = sha256_file(RESULTS_DIR / fname)
        assert actual == logged[fname], (
            f"{fname} SHA mismatch vs p4_3b.log: {actual} != {logged[fname]}"
        )

    report = (RESULTS_DIR / "P4_3B_REFINE_REPORT.md").read_text(encoding="utf-8")
    for stage, count in (("enrich", 2400), ("verify", 10), ("controls", 100)):
        m_path = BUILD_DIR / "shards" / stage / "sha256.txt"
        lines = m_path.read_text(encoding="utf-8").splitlines()
        assert len(lines) == count, f"{stage} shard count {len(lines)} != {count}"
        m_sha = sha256_file(m_path)
        pat = rf"\|\s*{stage}\s*\|\s*{count}\s*\|\s*{m_sha}\s*\|"
        assert re.search(pat, report), f"Manifest row mismatch for {stage} ({count}, {m_sha})"


def check_wp2b1() -> None:
    eq = json.loads((RESULTS_DIR / "b1_rom_equiv.json").read_text(encoding="utf-8"))
    assert eq["domain_min"] == 0
    assert eq["domain_max"] == 16383
    assert eq["inputs_checked"] == 16384
    assert eq["depth"] == 256
    assert eq["width"] == 14
    assert eq["max_abs_err"] == 0
    assert eq["mismatch_count"] == 0
    assert eq["gross_trace_byte_equal"] is True
    assert eq["tagged_sha256"] == eq["rom_sha256"]
    assert eq["allocations"] == 0 and eq["ge"] == 0

    live_eq = subprocess.run(
        [str(BUILD_DIR / "equiv")],
        cwd=BUILD_DIR,
        capture_output=True,
        check=True,
    )
    assert b"allocations=0 ge=0" in live_eq.stderr
    live_json = json.loads(live_eq.stdout.decode("utf-8"))
    assert live_json["max_abs_err"] == 0 and live_json["mismatch_count"] == 0

    ports = load_csv("b1_k1_ports_e2e.csv")
    assert len(ports) == 13, f"Expected 13 rows in b1_k1_ports_e2e.csv, got {len(ports)}"
    by_ck: dict[tuple[str, int], dict[str, str]] = {}
    for r in ports:
        assert int(r["DOA_REG"]) == 1
        assert int(r["read_delay"]) == 2
        assert int(r["conflicts"]) == 0
        assert int(r["mismatch"]) == 0
        assert int(r["raw_hazards"]) == 0
        assert int(r["slack_2T"]) > 0
        by_ck[(r["code"], int(r["K"]))] = r

    expected_ii = {"r9": 1403, "u9": 2383, "gross": 3458, "r13": 2517, "u13": 4689}
    for code, ii in expected_ii.items():
        assert int(by_ck[(code, 1)]["II_e2e"]) == ii
        assert int(by_ck[(code, 2)]["II_e2e"]) == ii
    assert {("gross", 4), ("u13", 4), ("u15", 4)}.issubset(set(by_ck.keys()))

    brows = load_csv("b1_k1_budget_7020.csv")
    sum_keys = ("LUT6", "LUTRAM", "FF", "CARRY4", "RAMB18E1", "RAMB36E1", "BRAM36_eq", "DSP48E1")
    by_bud: dict[tuple[str, int], list[dict[str, str]]] = {}
    for r in brows:
        by_bud.setdefault((r["code"], int(r["K"])), []).append(r)
    assert len(by_bud) == 10
    for (code, k), items in by_bud.items():
        mods = [r for r in items if r["module"] != "TOTAL"]
        tots = [r for r in items if r["module"] == "TOTAL"]
        assert len(tots) == 1
        tot = tots[0]
        for key in sum_keys:
            assert abs(float(tot[key]) - sum(float(m[key]) for m in mods)) < 1e-9
        for r in items:
            for key in sum_keys:
                v = float(r[key])
                assert abs(float(r[f"{key}_lo"]) - 0.75 * v) < 1e-9
                assert abs(float(r[f"{key}_hi"]) - 1.25 * v) < 1e-9
        assert int(tot["DSP48E1"]) == 32 * k
    gross_k1 = next(r for r in by_bud[("gross", 1)] if r["module"] == "TOTAL")
    assert int(gross_k1["LUT6"]) == 23100
    assert float(gross_k1["BRAM36_eq"]) == 50.0
    assert int(gross_k1["DSP48E1"]) == 32
    u13_k1 = next(r for r in by_bud[("u13", 1)] if r["module"] == "TOTAL")
    assert int(u13_k1["LUT6"]) == 27516 and int(u13_k1["LUT6"]) < 39900
    assert u13_k1["risk"] == "YELLOW" and float(u13_k1["BRAM36_eq"]) == 92.0

    fixed_hdr = (ROOT / "experiments" / "p4_3b" / "fixed_core.hpp").read_text(encoding="utf-8")
    assert "unsigned 13 bits suffice" in fixed_hdr

    card = json.loads((RESULTS_DIR / "b4_task003_card.json").read_text(encoding="utf-8"))
    assert card["device"] == "XC7Z020-2CLG400I"
    assert card["K"] == 1
    assert card["rho"] == "u8.4"
    assert card["soft_rom"] == [256, 14]
    assert card["marginal_shared"] is True
    assert card["II_e2e"] == 3458
    assert card["L_e2e_worst"] == 6059


def check_wp2b2() -> None:
    enr = load_csv("b2_rho_enriched.csv")
    assert len(enr) == 12, f"Expected 12 rows in b2_rho_enriched.csv, got {len(enr)}"
    for r in enr:
        assert int(r["triggers"]) >= 300
        if r["method"] == "u16.4":
            assert int(r["Q_REL_sat"]) == 0
        elif r["method"] == "u8.4":
            assert float(r["low_pp"]) <= 0.0

    ver = load_csv("b2_u9_verify.csv")
    assert len(ver) == 5, f"Expected 5 rows in b2_u9_verify.csv, got {len(ver)}"
    by_m = {r["method"]: r for r in ver}
    assert set(by_m.keys()) == {"u16.4", "u8.4", "u9.4", "u12.7", "FP64"}
    for m in ("u16.4", "u8.4", "u9.4"):
        assert int(by_m[m]["seed"]) == 943817
        assert int(by_m[m]["N"]) == 10000
        assert int(by_m[m]["errors"]) == 185
        assert abs(float(by_m[m]["delta_pp"]) - 0.02) < 1e-9
        assert abs(float(by_m[m]["exact_recovery_match_rate"]) - 1.0) < 1e-12
    assert int(by_m["FP64"]["errors"]) == 183


def check_wp2b3() -> None:
    rows = load_csv("b3_same_frontend_baselines.csv")
    assert len(rows) == 40, f"Expected 40 rows in b3_same_frontend_baselines.csv, got {len(rows)}"
    by_pt: dict[tuple[int, float], dict[str, dict[str, str]]] = {}
    for r in rows:
        key = (int(r["seed"]), float(r["p"]))
        by_pt.setdefault(key, {})[r["method"]] = r

    shared = ("B128-u8.4", "B128-u9.4", "BP-OSD-0", "BP-qOSD-7", "BP-qOSD-10", "BP-LCOSD")
    for key, grp in by_pt.items():
        assert len(grp) == 8
        ref = grp["B128-u8.4"]
        for m in shared:
            r = grp[m]
            assert int(r["front_mismatch"]) == 0
            assert int(r["triggers"]) == int(ref["triggers"])
            assert r["avg_iter"] == ref["avg_iter"]
            assert int(r["direct"]) == int(ref["direct"])

    v010 = by_pt[(943817, 0.10)]
    assert int(v010["B128-u8.4"]["errors"]) == 758
    assert int(v010["BP-OSD-0"]["errors"]) == 918
    assert abs(float(v010["BP-OSD-0"]["delta_pp"]) - 1.60) < 1e-9 and float(v010["BP-OSD-0"]["low_pp"]) > 0.0
    assert int(v010["BP-qOSD-7"]["errors"]) == 786
    assert float(v010["BP-qOSD-7"]["low_pp"]) <= 0.0 <= float(v010["BP-qOSD-7"]["high_pp"])
    assert int(v010["BP-qOSD-10"]["errors"]) == 747
    assert float(v010["BP-qOSD-10"]["low_pp"]) <= 0.0 <= float(v010["BP-qOSD-10"]["high_pp"])
    assert int(v010["BP-LCOSD"]["errors"]) == 639
    assert float(v010["BP-LCOSD"]["high_pp"]) < 0.0
    assert int(v010["Pure-Layered-QBP-T9"]["errors"]) == 1314
    assert abs(float(v010["Pure-Layered-QBP-T9"]["delta_pp"]) - 5.56) < 1e-9
    assert int(v010["Pure-Layered-QBP-T11"]["errors"]) == 1190
    assert abs(float(v010["Pure-Layered-QBP-T11"]["delta_pp"]) - 4.32) < 1e-9


def check_live_binaries_and_spot_repro() -> None:
    for bname in ("equiv", "fixed_192", "fixed_320", "fixed_448", "campaign", "comparator"):
        nm_res = subprocess.run(
            ["nm", str(BUILD_DIR / bname)],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "__wrap_malloc" in nm_res.stdout, f"Missing __wrap_malloc in {bname}"
        assert "__wrap_binary_matrix_systematize" in nm_res.stdout, (
            f"Missing __wrap_binary_matrix_systematize in {bname}"
        )

    def verify_cmd(cmd: list[str], stage: str, shard_name: str) -> None:
        res = subprocess.run(cmd, cwd=BUILD_DIR, capture_output=True, check=True)
        err = res.stderr.decode("utf-8", errors="replace")
        assert "allocations=0 ge=0" in err, f"Guard failed for {stage}/{shard_name}: {err}"
        saved = gzip.decompress((BUILD_DIR / "shards" / stage / shard_name).read_bytes())
        assert sha256_bytes(res.stdout) == sha256_bytes(saved), (
            f"Live spot repro mismatch for {stage}/{shard_name}"
        )

    verify_cmd(
        [
            str(BUILD_DIR / "campaign"),
            str(BUILD_DIR / "matrices" / "u9" / "hx.txt"),
            str(BUILD_DIR / "matrices" / "u9" / "hz.txt"),
            "64",
            "0.1",
            "0",
            "1000",
            "943817",
            str(BUILD_DIR / "u9.trace.spec"),
            "verify",
        ],
        "verify",
        "u9_10_943817_0.gz",
    )
    verify_cmd(
        [
            str(BUILD_DIR / "campaign"),
            str(BUILD_DIR / "matrices" / "gross" / "hx.txt"),
            str(BUILD_DIR / "matrices" / "gross" / "hz.txt"),
            "128",
            "0.05",
            "0",
            "1000",
            "943817",
            str(BUILD_DIR / "gross.trace.spec"),
            "enrich",
        ],
        "enrich",
        "gross_5_943817_0.gz",
    )
    verify_cmd(
        [
            str(BUILD_DIR / "comparator"),
            str(BUILD_DIR / "matrices" / "gross" / "hx.txt"),
            str(BUILD_DIR / "matrices" / "gross" / "hz.txt"),
            "128",
            "0.1",
            "0",
            "1000",
            "943817",
            str(BUILD_DIR / "gross.trace.spec"),
            "controls",
        ],
        "controls",
        "gross_10_943817_0.gz",
    )


def main() -> int:
    check_integrity_and_boundaries()
    check_wp2b1()
    check_wp2b2()
    check_wp2b3()
    check_live_binaries_and_spot_repro()
    print("TASK-002B ACCEPTANCE CHECKS: ALL PASS (K=1 + 256x14 ROM + u8.4 + same-frontend controls)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
