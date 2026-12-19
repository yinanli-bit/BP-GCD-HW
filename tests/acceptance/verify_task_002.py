#!/usr/bin/env python3
"""Independent black-box acceptance checks for TASK-002 (P4-3 software & cycle freeze).

Strictly read-only against Codex's workspace files (experiments/p4_3, results/p4_3,
build/p4_3), TASK-001 archive, reference/, and ../BP_LCGCD_CProject.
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
RESULTS_DIR = ROOT / "results" / "p4_3"
BUILD_DIR = ROOT / "build" / "p4_3"
T1_RESULTS = ROOT / "results" / "gate_7020"
OLD_REPO = ROOT.parent / "BP_LCGCD_CProject"
OLD_OSD_BIN = OLD_REPO / "build" / "p3" / "p3_osd_reference"

ALLOWED_AGY_MOD_PREFIXES = (
    "AGENTS.md",
    "docs/reviews/",
    "docs/tasks/",
    "docs/proposals/",
    "literature/",
    "tests/acceptance/",
)

ALLOWED_UNTRACKED_PREFIXES = ALLOWED_AGY_MOD_PREFIXES + (
    "experiments/gate_7020/",
    "results/gate_7020/",
    "experiments/p4_3/",
    "results/p4_3/",
)

EXPECTED_GROSS_SHA = {
    "hx.txt": "9165775604f7b52ecae8ec282f68bf70cf98131f664fff5c22e737f239ac382a",
    "hz.txt": "dd40e839fa3101e472a09081e0ad2a6b694db8b30c5b1b6f67366c9234a035e9",
}

T1_DELIVERABLES = (
    "wp1_ports_bram.csv",
    "wp2_scan_jfold.csv",
    "wp3_rho_quant.csv",
    "wp4_soft_mfe.csv",
    "wp5_lut_budget_7020.csv",
    "GATE_7020_REPORT.md",
)

T2_DELIVERABLES = (
    "g21_gross_floor.csv",
    "g22_qbp_coloring.csv",
    "g22_qbp_schedule.csv",
    "g23_full_quant.csv",
    "g24_budget_7020_p4_3.csv",
    "g24_memory.csv",
    "g24_ports_e2e_cycles.csv",
    "g24_supplement.csv",
    "g23_lock.json",
    "P4_3_FREEZE_REPORT.md",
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


def check_hash_tail(log_path: Path, base_dir: Path, prefix: str, names: tuple[str, ...]) -> None:
    lines = log_path.read_text(encoding="utf-8").splitlines()
    logged: dict[str, str] = {}
    for line in lines[-20:]:
        parts = line.split()
        if len(parts) == 2 and parts[1].startswith(prefix):
            logged[Path(parts[1]).name] = parts[0]
    for fname in names:
        assert fname in logged, f"{fname} missing from {log_path}"
        actual = sha256_file(base_dir / fname)
        assert actual == logged[fname], (
            f"{fname} SHA mismatch vs {log_path}: {actual} != {logged[fname]}"
        )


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
        if status == "??":
            assert any(
                path == p or path.startswith(p) for p in ALLOWED_UNTRACKED_PREFIXES
            ), f"Untracked path outside allowed directories: {path}"
        else:
            assert any(
                path == p or path.startswith(p) for p in ALLOWED_AGY_MOD_PREFIXES
            ), f"Unexpected modified tracked file outside agy doc dirs: {line}"

    old_res = subprocess.run(
        ["git", "-C", str(OLD_REPO), "status", "--porcelain"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert not old_res.stdout.strip(), f"Read-only old repo dirty: {old_res.stdout}"

    # Verify TASK-001 archive untouched
    check_hash_tail(T1_RESULTS / "gate.log", T1_RESULTS, "results/gate_7020/", T1_DELIVERABLES)

    # Verify Gross matrices SHA256
    for fname, expected in EXPECTED_GROSS_SHA.items():
        actual = sha256_file(BUILD_DIR / "matrices" / "gross" / fname)
        assert actual == expected, f"Gross {fname} SHA mismatch: {actual} != {expected}"

    # Verify TASK-002 deliverables SHA256 vs p4_3.log
    check_hash_tail(RESULTS_DIR / "p4_3.log", RESULTS_DIR, "results/p4_3/", T2_DELIVERABLES)

    # Verify shard manifest SHA256s & counts vs P4_3_FREEZE_REPORT.md §6 table
    report = (RESULTS_DIR / "P4_3_FREEZE_REPORT.md").read_text(encoding="utf-8")
    expected_manifests = {
        "osd": 230,
        "g21": 230,
        "g22": 85,
        "g23A": 100,
        "g23B": 90,
        "g24X": 10,
    }
    for stage, count in expected_manifests.items():
        manifest_path = BUILD_DIR / "shards" / stage / "sha256.txt"
        lines = manifest_path.read_text(encoding="utf-8").splitlines()
        assert len(lines) == count, f"{stage} shard count {len(lines)} != {count}"
        m_sha = sha256_file(manifest_path)
        pat = rf"\|\s*{stage}\s*\|\s*{count}\s*\|\s*{m_sha}\s*\|"
        assert re.search(pat, report), f"Manifest row mismatch for {stage} ({count}, {m_sha})"


def check_gate21() -> None:
    rows = load_csv("g21_gross_floor.csv")
    assert len(rows) == 54, f"Expected 54 rows in g21, got {len(rows)}"
    by_pt: dict[tuple[int, float], dict[str, dict[str, str]]] = {}
    for r in rows:
        key = (int(r["seed"]), float(r["p"]))
        by_pt.setdefault(key, {})[r["method"]] = r

    expected_sizes = {
        (82031, 0.02): 50000,
        (82031, 0.03): 50000,
        (82031, 0.05): 20000,
        (82031, 0.07): 10000,
        (82031, 0.10): 10000,
        (943817, 0.03): 50000,
        (943817, 0.05): 20000,
        (943817, 0.07): 10000,
        (943817, 0.10): 10000,
    }
    assert set(by_pt.keys()) == set(expected_sizes.keys())
    methods = {"B128-FP64", "B128-u8.4", "BP-OSD-0", "BP-qOSD-7", "BP-qOSD-10", "BP-LCOSD"}
    for key, n_exp in expected_sizes.items():
        grp = by_pt[key]
        assert set(grp.keys()) == methods
        ref = grp["BP-qOSD-7"]
        for m, r in grp.items():
            assert int(r["N"]) == n_exp
            assert int(r["trigger"]) == int(ref["trigger"])
            assert r["avg_iter"] == ref["avg_iter"]
            assert int(r["direct"]) == int(ref["direct"])
        b128 = grp["B128-FP64"]
        assert float(b128["low_pp"]) <= 0.0, f"B128-FP64 regressed vs qOSD-7 on {key}"

    # Monotonic LER drop across p on both seeds
    for seed, ps in ((82031, [0.02, 0.03, 0.05, 0.07, 0.10]), (943817, [0.03, 0.05, 0.07, 0.10])):
        lers = [float(by_pt[(seed, p)]["B128-FP64"]["LER"]) for p in ps]
        assert all(a <= b for a, b in zip(lers, lers[1:])), f"Non-monotonic LER for {seed}: {lers}"

    v_010 = by_pt[(943817, 0.10)]
    assert int(v_010["B128-FP64"]["errors"]) == 839
    assert int(v_010["BP-qOSD-7"]["errors"]) == 981
    assert abs(float(v_010["B128-FP64"]["delta_pp"]) - (-1.42)) < 1e-9


def check_gate22() -> None:
    colors = load_csv("g22_qbp_coloring.csv")
    assert len(colors) > 0
    gross_xz_layers = 0
    for r in colors:
        assert int(r["read_delay"]) == 2
        assert int(r["raw_hazards"]) == 0
        assert int(r["conflicts"]) == 0
        if r["code"] == "gross" and r["order"] == "XZ":
            gross_xz_layers += 1
            assert int(r["row_count"]) == 18
    assert gross_xz_layers == 8, f"Expected 8 XZ layers for Gross, got {gross_xz_layers}"

    for code in ("r9", "u9", "r13", "u13"):
        cnt = sum(1 for r in colors if r["code"] == code and r["order"] == "XZ")
        assert cnt == 4, f"Expected 4 XZ layers for {code}, got {cnt}"

    sched = load_csv("g22_qbp_schedule.csv")
    assert len(sched) == 192, f"Expected 192 rows in g22_qbp_schedule.csv, got {len(sched)}"
    assert all(int(r["seed"]) == 82031 for r in sched)
    winners = {r["method"] for r in sched if int(r["winner"]) == 1}
    assert winners == {"Layered-Check-Color-XZ_6_8_6"}, f"Unexpected winners: {winners}"

    w_rows = [r for r in sched if r["method"] == "Layered-Check-Color-XZ_6_8_6"]
    for r in w_rows:
        assert r["gain_ok"] == "True"
        assert r["rot_ok"] == "True"
        assert r["quality_ok"] == "True"
        assert r["hw_ok"] == "True"
    g010 = next(r for r in w_rows if r["code"] == "gross" and float(r["p"]) == 0.10)
    assert float(g010["trigger_change"]) <= -0.20
    assert abs(float(g010["delta_pp"]) - (-0.92)) < 1e-9


def check_gate23() -> None:
    lock = json.loads((RESULTS_DIR / "g23_lock.json").read_text(encoding="utf-8"))
    assert lock["seed"] == 82031
    assert lock["QC_ENABLE"] == 0
    assert lock["plan"] == [1, 6, 8, 6]
    assert lock["qbp"] == [10, 5, 3, 3]
    assert lock["rho"] == "u8.4"

    rows = load_csv("g23_full_quant.csv")
    stage_a = [r for r in rows if r["stage"] == "A"]
    stage_b = [r for r in rows if r["stage"] == "B"]
    assert stage_a and all(int(r["seed"]) == 82031 for r in stage_a)
    assert len(stage_b) == 28, f"Expected 28 Stage B rows, got {len(stage_b)}"
    assert all(int(r["seed"]) == 943817 for r in stage_b)
    for r in stage_b:
        if r["rho"] != "FP64":
            assert (int(r["bits"]), int(r["frac"]), int(r["app_guard"]), int(r["v_guard"])) == (
                10,
                5,
                3,
                3,
            )
            assert int(r["trigger_ok"]) == 1
            assert int(r["ler_ok"]) == 1
            assert int(r["passed"]) == 1
            assert float(r["delta_pp"]) <= 0.15
            assert float(r["low_pp"]) <= 0.0

    supp = load_csv("g24_supplement.csv")
    assert len(supp) == 8, f"Expected 8 supplemental rows, got {len(supp)}"
    assert all(int(r["seed"]) == 82031 and int(r["N"]) == 5000 and float(r["p"]) == 0.10 for r in supp)
    u9_84 = next(r for r in supp if r["code"] == "u9" and r["rho"] == "u8.4")
    assert abs(float(u9_84["delta_pp"]) - 0.18) < 1e-9
    assert int(u9_84["ler_ok"]) == 0 and float(u9_84["low_pp"]) <= 0.0
    u9_127 = next(r for r in supp if r["code"] == "u9" and r["rho"] == "u12.7")
    assert int(u9_127["passed"]) == 1 and abs(float(u9_127["delta_pp"]) - 0.12) < 1e-9


def check_gate24() -> dict[str, float]:
    cyc = load_csv("g24_ports_e2e_cycles.csv")
    configs = {(r["code"], int(r["K"])) for r in cyc}
    expected_cfgs = {
        ("r9", 2),
        ("u9", 2),
        ("gross", 2),
        ("gross", 4),
        ("r13", 2),
        ("u13", 2),
        ("u13", 4),
        ("u15", 4),
    }
    assert configs == expected_cfgs, f"Unexpected (code, K) set: {configs}"
    k2_bram: dict[str, float] = {}
    for r in cyc:
        assert int(r["DOA_REG"]) == 1
        assert int(r["read_delay"]) == 2
        assert int(r["QC_ENABLE"]) == 0
        assert int(r["conflicts"]) == 0
        assert int(r["mismatch"]) == 0
        assert int(r["raw_hazards"]) == 0
        assert int(r["slack_2T"]) > 0
        assert int(r["PW_checked"]) == 3072
        assert int(r["forced_PW"]) == 384
        assert int(r["anchor_checked"]) == 48
        assert int(r["early_checked"]) == 1
        if int(r["K"]) == 2:
            k2_bram[r["code"]] = float(r["bram_total"])

    mem = load_csv("g24_memory.csv")
    assert len(mem) > 0
    for r in mem:
        assert int(r["read_delay"]) == 2
        assert int(r["conflicts"]) == 0
        assert int(r["raw_hazards"]) == 0
        if r["memory"] == "V2C":
            assert int(r["reads"]) == 0 and int(r["writes"]) == 0

    brows = load_csv("g24_budget_7020_p4_3.csv")
    by_code: dict[str, list[dict[str, str]]] = {}
    for r in brows:
        by_code.setdefault(r["code"], []).append(r)
    assert set(by_code.keys()) == {"r9", "u9", "gross", "r13", "u13"}
    sum_keys = ("LUT6", "LUTRAM", "FF", "CARRY4", "RAMB18E1", "RAMB36E1", "BRAM36_eq", "DSP48E1")
    for code, items in by_code.items():
        mods = [r for r in items if r["module"] != "TOTAL"]
        tots = [r for r in items if r["module"] == "TOTAL"]
        assert len(tots) == 1
        tot = tots[0]
        for k in sum_keys:
            exp_sum = sum(float(m[k]) for m in mods)
            assert abs(float(tot[k]) - exp_sum) < 1e-9, f"{code} TOTAL {k} mismatch"
        for r in items:
            for k in sum_keys:
                v = float(r[k])
                assert abs(float(r[f"{k}_lo"]) - 0.75 * v) < 1e-9
                assert abs(float(r[f"{k}_hi"]) - 1.25 * v) < 1e-9
        assert float(tot["BRAM36_eq"]) == k2_bram[code]
        lut6 = int(tot["LUT6"])
        if code == "u13":
            assert tot["risk"] == "YELLOW"
        else:
            assert lut6 < 39900 and float(tot["BRAM36_eq"]) < 84 and tot["risk"] == "OK"
    return k2_bram


def check_live_binaries_and_spot_repro() -> None:
    for prefix in ("float", "fixed"):
        for width in (192, 320, 448):
            nm_res = subprocess.run(
                ["nm", str(BUILD_DIR / f"{prefix}_{width}")],
                capture_output=True,
                text=True,
                check=True,
            )
            assert "__wrap_malloc" in nm_res.stdout, f"Missing __wrap_malloc in {prefix}_{width}"
            assert "__wrap_binary_matrix_systematize" in nm_res.stdout, (
                f"Missing __wrap_binary_matrix_systematize in {prefix}_{width}"
            )

    def verify_cmd(cmd: list[str], stage: str, shard_name: str, check_guard: bool) -> None:
        res = subprocess.run(cmd, cwd=BUILD_DIR, capture_output=True, check=True)
        if check_guard:
            err = res.stderr.decode("utf-8", errors="replace")
            assert "allocations=0 ge=0" in err, f"Guard failed for {stage}/{shard_name}: {err}"
        saved = gzip.decompress((BUILD_DIR / "shards" / stage / shard_name).read_bytes())
        assert sha256_bytes(res.stdout) == sha256_bytes(saved), (
            f"Live spot repro mismatch for {stage}/{shard_name}"
        )

    verify_cmd(
        [
            str(BUILD_DIR / "float_192"),
            str(BUILD_DIR / "matrices" / "gross" / "hx.txt"),
            str(BUILD_DIR / "matrices" / "gross" / "hz.txt"),
            "128",
            "0.1",
            "0",
            "1000",
            "943817",
        ],
        "g21",
        "gross_10_943817_0.gz",
        True,
    )
    verify_cmd(
        [
            str(OLD_OSD_BIN),
            str(BUILD_DIR / "matrices" / "gross" / "hx.txt"),
            str(BUILD_DIR / "matrices" / "gross" / "hz.txt"),
            "0.1",
            "0",
            "1000",
            "943817",
            "0",
        ],
        "osd",
        "gross_10_943817_0.gz",
        False,
    )
    verify_cmd(
        [
            str(BUILD_DIR / "fixed_192"),
            str(BUILD_DIR / "matrices" / "gross" / "hx.txt"),
            str(BUILD_DIR / "matrices" / "gross" / "hz.txt"),
            "128",
            "0.1",
            "0",
            "1000",
            "943817",
            str(BUILD_DIR / "gross.g23B.spec"),
            "-1",
        ],
        "g23B",
        "gross_10_943817_0.gz",
        True,
    )
    verify_cmd(
        [
            str(BUILD_DIR / "fixed_320"),
            str(BUILD_DIR / "matrices" / "u13" / "hx.txt"),
            str(BUILD_DIR / "matrices" / "u13" / "hz.txt"),
            "64",
            "0.1",
            "0",
            "1000",
            "943817",
            str(BUILD_DIR / "u13.g23B.spec"),
            "-1",
        ],
        "g23B",
        "u13_10_943817_0.gz",
        True,
    )


def main() -> int:
    check_integrity_and_boundaries()
    check_gate21()
    check_gate22()
    check_gate23()
    check_gate24()
    check_live_binaries_and_spot_repro()
    print("TASK-002 ACCEPTANCE CHECKS: ALL PASS (Layered XZ_6_8_6 + s10.5+3.3 + u8.4 + DOA_REG=1)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
