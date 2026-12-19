#!/usr/bin/env python3
"""Independent black-box acceptance checks for TASK-001 (XC7Z020 pre-P4-3 gate).

Strictly read-only against Codex's workspace files (experiments/gate_7020,
results/gate_7020, build/gate_7020), reference/, and ../BP_LCGCD_CProject.
"""
from __future__ import annotations

import csv
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "results" / "gate_7020"
BUILD_DIR = ROOT / "build" / "gate_7020"
OLD_REPO = ROOT.parent / "BP_LCGCD_CProject"

ALLOWED_UNTRACKED_PREFIXES = (
    "AGENTS.md",
    "docs/",
    "literature/",
    "tests/acceptance/",
    "experiments/gate_7020/",
    "results/gate_7020/",
)

EXPECTED_GROSS_SHA = {
    "hx.txt": "9165775604f7b52ecae8ec282f68bf70cf98131f664fff5c22e737f239ac382a",
    "hz.txt": "dd40e839fa3101e472a09081e0ad2a6b694db8b30c5b1b6f67366c9234a035e9",
}

EXPECTED_DELIVERABLES = (
    "wp1_ports_bram.csv",
    "wp2_scan_jfold.csv",
    "wp3_rho_quant.csv",
    "wp4_soft_mfe.csv",
    "wp5_lut_budget_7020.csv",
    "GATE_7020_REPORT.md",
)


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
        assert status == "??", f"Unexpected modified tracked file: {line}"
        assert any(
            path == p or path.startswith(p) for p in ALLOWED_UNTRACKED_PREFIXES
        ), f"Untracked path outside allowed directories: {path}"

    old_res = subprocess.run(
        ["git", "-C", str(OLD_REPO), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert not old_res.stdout.strip(), f"Read-only old repo is dirty: {old_res.stdout}"

    for fname, expected in EXPECTED_GROSS_SHA.items():
        actual = sha256_file(BUILD_DIR / "matrices" / "gross" / fname)
        assert actual == expected, f"Gross {fname} SHA mismatch: {actual} != {expected}"

    gate_log_lines = (RESULTS_DIR / "gate.log").read_text(encoding="utf-8").splitlines()
    logged_hashes: dict[str, str] = {}
    for line in gate_log_lines[-12:]:
        parts = line.split()
        if len(parts) == 2 and parts[1].startswith("results/gate_7020/"):
            logged_hashes[Path(parts[1]).name] = parts[0]

    for fname in EXPECTED_DELIVERABLES:
        assert fname in logged_hashes, f"{fname} missing from gate.log hash summary"
        actual = sha256_file(RESULTS_DIR / fname)
        assert actual == logged_hashes[fname], (
            f"{fname} SHA mismatch vs gate.log: {actual} != {logged_hashes[fname]}"
        )


def check_wp1() -> dict[str, float]:
    rows = load_csv("wp1_ports_bram.csv")
    assert len(rows) == 30, f"Expected 30 rows in wp1, got {len(rows)}"
    expected_bram_k2 = {
        "r9": 42.0,
        "u9": 57.0,
        "gross": 53.0,
        "r13": 57.0,
        "u13": 93.0,
        "u15": 137.0,
    }
    observed_k2: dict[str, float] = {}
    for r in rows:
        assert int(r["conflicts"]) == 0
        assert int(r["mismatch"]) == 0
        assert int(r["G_peak"]) <= 2
        assert int(r["list_read_peak"]) == 1
        assert int(r["list_write_peak"]) == 1
        assert int(r["list_simultaneous"]) > 0
        assert int(r["subsets_per_axis"]) == 12870
        if int(r["K"]) == 2:
            code = r["code"]
            bram = float(r["bram_total"])
            observed_k2[code] = bram
            assert bram == expected_bram_k2[code], (
                f"Unexpected K2 BRAM36 for {code}: {bram}"
            )
            if code == "u15":
                assert r["bram_flag"] == "RED"
            else:
                assert r["bram_flag"] == "OK"
    assert observed_k2 == expected_bram_k2
    assert observed_k2["gross"] <= 60.0
    return observed_k2


def check_wp2() -> None:
    rows = load_csv("wp2_scan_jfold.csv")
    assert len(rows) == 36, f"Expected 36 rows in wp2, got {len(rows)}"
    gross_1 = None
    gross_4 = None
    for r in rows:
        assert int(r["adversarial_pass"]) == 8
        assert int(r["slack_2T"]) > 0
        if r["code"] == "gross" and int(r["width"]) == 1:
            if int(r["j_fold"]) == 1:
                gross_1 = (int(r["J"]), int(r["II"]))
            elif int(r["j_fold"]) == 4:
                gross_4 = (int(r["J"]), int(r["II"]))
    assert gross_1 == (494, 1976), f"Unexpected Gross j_fold=1: {gross_1}"
    assert gross_4 == (206, 824), f"Unexpected Gross j_fold=4: {gross_4}"


def check_wp3() -> None:
    rows = load_csv("wp3_rho_quant.csv")
    assert len(rows) == 44, f"Expected 44 rows in wp3, got {len(rows)}"
    by_point: dict[tuple[str, float], dict[str, dict[str, str]]] = {}
    for r in rows:
        assert int(r["seed"]) == 82031
        assert int(r["rank_mismatch"]) == 0
        key = (r["code"], float(r["p"]))
        by_point.setdefault(key, {})[r["method"]] = r

    expected_points = {
        ("gross", 0.05): 5000,
        ("gross", 0.07): 10000,
        ("gross", 0.085): 5000,
        ("gross", 0.1): 10000,
        ("gross", 0.12): 5000,
        ("u13", 0.07): 5000,
        ("u13", 0.1): 5000,
        ("u13", 0.12): 5000,
        ("r13", 0.07): 5000,
        ("r13", 0.1): 5000,
        ("r13", 0.12): 5000,
    }
    assert set(by_point.keys()) == set(expected_points.keys())
    for key, n_expected in expected_points.items():
        group = by_point[key]
        assert set(group.keys()) == {"FP64", "u8.4", "u8.3", "u12.7"}
        ref = group["FP64"]
        for method, r in group.items():
            assert int(r["N"]) == n_expected
            assert int(r["trigger"]) == int(ref["trigger"])
            assert r["avg_iter"] == ref["avg_iter"]
            assert int(r["direct"]) == int(ref["direct"])
        u84 = group["u8.4"]
        assert int(u84["precision_pass"]) == 1, f"u8.4 failed on {key}"
        assert float(u84["delta_pp"]) <= 0.15 and float(u84["low_pp"]) <= 0.0

    u83_u13_012 = by_point[("u13", 0.12)]["u8.3"]
    assert float(u83_u13_012["delta_pp"]) == 0.18
    assert int(u83_u13_012["precision_pass"]) == 0


def check_wp4() -> None:
    rows = load_csv("wp4_soft_mfe.csv")
    assert len(rows) == 45, f"Expected 45 rows in wp4, got {len(rows)}"
    by_point: dict[tuple[str, float], dict[str, dict[str, str]]] = {}
    for r in rows:
        assert int(r["seed"]) == 82031
        key = (r["code"], float(r["p"]))
        by_point.setdefault(key, {})[r["method"]] = r

    expected_points = {
        ("gross", 0.07): 5000,
        ("gross", 0.1): 10000,
        ("gross", 0.12): 5000,
        ("u13", 0.07): 5000,
        ("u13", 0.1): 10000,
        ("u13", 0.12): 5000,
        ("r13", 0.07): 5000,
        ("r13", 0.1): 5000,
        ("r13", 0.12): 5000,
    }
    assert set(by_point.keys()) == set(expected_points.keys())
    for key, n_expected in expected_points.items():
        group = by_point[key]
        assert set(group.keys()) == {
            "PW",
            "Exact-4State-SWT-FP64",
            "Exact-4State-SWT-s8.2",
            "PW-TieBreak-SWT",
            "Marginal-Sum",
        }
        ref = group["PW"]
        for r in group.values():
            assert int(r["N"]) == n_expected
            assert int(r["miss"]) == int(ref["miss"])

    gross_s82 = by_point[("gross", 0.1)]["Exact-4State-SWT-s8.2"]
    assert float(gross_s82["delta_pp"]) == 0.83
    assert float(gross_s82["low_pp"]) > 0.0
    assert int(gross_s82["significant_worse"]) == 1

    u13_s82 = by_point[("u13", 0.1)]["Exact-4State-SWT-s8.2"]
    assert float(u13_s82["hw_reduction"]) < 0.15
    assert float(u13_s82["high_pp"]) > 0.0


def check_wp5(observed_k2_bram: dict[str, float]) -> None:
    rows = load_csv("wp5_lut_budget_7020.csv")
    assert len(rows) == 90, f"Expected 90 rows in wp5, got {len(rows)}"
    by_code: dict[str, list[dict[str, str]]] = {}
    for r in rows:
        by_code.setdefault(r["code"], []).append(r)

    assert set(by_code.keys()) == {"r9", "u9", "gross", "r13", "u13"}
    sum_keys = ("LUT6", "LUTRAM", "FF", "CARRY4", "RAMB18E1", "RAMB36E1", "BRAM36_eq", "DSP48E1")
    for code, items in by_code.items():
        assert len(items) == 18
        modules = [r for r in items if r["module"] != "TOTAL"]
        totals = [r for r in items if r["module"] == "TOTAL"]
        assert len(modules) == 17 and len(totals) == 1
        tot = totals[0]
        for k in sum_keys:
            expected_sum = sum(float(m[k]) for m in modules)
            assert abs(float(tot[k]) - expected_sum) < 1e-9, (
                f"{code} TOTAL {k} mismatch: {tot[k]} != {expected_sum}"
            )
        for r in items:
            for k in sum_keys:
                val = float(r[k])
                assert abs(float(r[f"{k}_lo"]) - 0.75 * val) < 1e-9
                assert abs(float(r[f"{k}_hi"]) - 1.25 * val) < 1e-9
        assert float(tot["BRAM36_eq"]) == observed_k2_bram[code]
        lut6 = int(tot["LUT6"])
        if code == "u13":
            assert lut6 > 39900 and tot["risk"] == "YELLOW"
        else:
            assert lut6 <= 39900 and tot["risk"] == "OK"


def check_live_binaries_and_spot_repro() -> None:
    for width in (192, 320, 448):
        nm_res = subprocess.run(
            ["nm", str(BUILD_DIR / f"gate_{width}")],
            capture_output=True,
            text=True,
            check=True,
        )
        assert "__wrap_malloc" in nm_res.stdout, f"Missing __wrap_malloc in gate_{width}"
        assert "__wrap_binary_matrix_systematize" in nm_res.stdout, (
            f"Missing __wrap_binary_matrix_systematize in gate_{width}"
        )

    spots = [
        ("gross", 192, "128", "0.10", "10000", "10000", "gross_100_0"),
        ("u13", 320, "64", "0.10", "5000", "10000", "u13_100_0"),
    ]
    for code, width, probes, p_str, n3, n4, shard_name in spots:
        cmd = [
            str(BUILD_DIR / f"gate_{width}"),
            str(BUILD_DIR / "matrices" / code / "hx.txt"),
            str(BUILD_DIR / "matrices" / code / "hz.txt"),
            probes,
            p_str,
            "0",
            "1000",
            n3,
            n4,
        ]
        res = subprocess.run(cmd, capture_output=True, check=True)
        stderr_txt = res.stderr.decode("utf-8", errors="replace")
        assert "allocations=0 ge=0" in stderr_txt, f"Unexpected stderr for {code}: {stderr_txt}"
        live_sha = hashlib.sha256(res.stdout).hexdigest()
        saved_sha = sha256_file(BUILD_DIR / "shards" / shard_name)
        assert live_sha == saved_sha, (
            f"Live spot repro mismatch for {shard_name}: {live_sha} != {saved_sha}"
        )


def main() -> int:
    check_integrity_and_boundaries()
    observed_k2 = check_wp1()
    check_wp2()
    check_wp3()
    check_wp4()
    check_wp5(observed_k2)
    check_live_binaries_and_spot_repro()
    print("TASK-001 ACCEPTANCE CHECKS: ALL PASS (Route B automatic ROLLBACK confirmed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
