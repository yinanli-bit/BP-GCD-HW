#!/usr/bin/env python3
"""Independent black-box acceptance checks for TASK-002C (QBP speedup spike).

Strictly read-only against Codex outputs (experiments/p4_3c, results/p4_3c),
tagged p4-3b-task002b-pass (de9039b), earlier frozen archives, reference/, and
../BP_LCGCD_CProject. Zero imports from experiments/p4_3c/ or experiments/p4_3b/.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "results" / "p4_3c"
P43B_RESULTS = ROOT / "results" / "p4_3b"
P43B_BUILD = ROOT / "build" / "p4_3b"
OLD_REPO = ROOT.parent / "BP_LCGCD_CProject"

TAG = "p4-3b-task002b-pass"
TAG_COMMIT = "de9039bd64692d9b52ee883de29db76c04b057b5"
EXPECTED_GROSS_TRACE_SHA = "08978863e059f2c53ba0bcb46844e181576cad85f976024ba0b61be7af0650b8"

ALLOWED_AGY_MOD_PREFIXES = (
    "AGENTS.md",
    "docs/",
    "literature/",
    "tests/acceptance/",
)
ALLOWED_UNTRACKED_PREFIXES = ALLOWED_AGY_MOD_PREFIXES + (
    "experiments/p4_3c/",
    "results/p4_3c/",
)

EXPECTED_DELIVERABLES = (
    "REBUTTAL_TASK_002C.md",
    "P4_3C_QBP_SPEEDUP_REPORT.md",
    "c1_qbp_speedup_compare.csv",
    "c2_budget_delta_7020.csv",
    "c3_tier1_schedule.json",
    "c4_tier2_schedule.json",
    "c5_ablation.csv",
    "c6_evidence.json",
    "p4_3c.log",
)

# Independently regenerated Q14 soft_rom from PWL knots: round(16384 * log1p(exp(-i/4))).
KNOTS = tuple(round(16384 * math.log1p(math.exp(-i / 4.0))) for i in range(32)) + (0,)


def rne(x: int, shift: int) -> int:
    if shift == 0:
        return x
    mag = abs(x)
    q = mag >> shift
    rem = mag - (q << shift)
    half = 1 << (shift - 1)
    if rem > half or (rem == half and (q & 1)):
        q += 1
    return -q if x < 0 else q


def build_soft_rom() -> tuple[int, ...]:
    table = []
    for d in range(256):
        k, r = divmod(d, 8)
        table.append(KNOTS[k] - rne((KNOTS[k] - KNOTS[k + 1]) * r, 3))
    return tuple(table)


SOFT_ROM = build_soft_rom()


def soft_q14(x: int, y: int) -> int:
    d = abs(x - y)
    corr = 0 if d >= 256 else SOFT_ROM[d]
    return min(x, y) * 512 - corr


def clip(x: int, lim: int) -> int:
    if x < -lim:
        return -lim
    if x > lim:
        return lim
    return x


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def syn_of(h_rows: list[int], word: int) -> int:
    s = 0
    for i, row in enumerate(h_rows):
        if ((word & row).bit_count() & 1):
            s |= 1 << i
    return s


def frozen_xz_layers(h_x: list[int], h_z: list[int], code: str) -> list[set[int]]:
    """Recompute the exact frozen XZ check coloring layer sets."""
    layers: list[set[int]] = []
    m_x = len(h_x)
    for axis_name, h, offset in (("X", h_x, 0), ("Z", h_z, m_x)):
        m = len(h)
        if code == "gross":
            color = [2 * ((i // 6) % 2) + (i % 2) for i in range(m)]
        else:
            color = [-1] * m
            for i in range(m):
                if color[i] != -1:
                    continue
                stack = [i]
                color[i] = 0
                while stack:
                    r = stack.pop()
                    for j, x in enumerate(h):
                        if j != r and (h[r] & x):
                            if color[j] < 0:
                                color[j] = 1 - color[r]
                                stack.append(j)
                            assert color[j] != color[r], (code, axis_name, r, j)
        for col in range(max(color) + 1):
            grp = {offset + i for i, c in enumerate(color) if c == col}
            used = 0
            for r in grp:
                row = h[r - offset]
                assert not (row & used), f"Non-disjoint support in {code} {axis_name} color {col}"
                used |= row
            layers.append(grp)
    expected_n = 8 if code == "gross" else 4
    assert len(layers) == expected_n, (code, len(layers))
    assert set().union(*layers) == set(range(len(h_x) + len(h_z)))
    return layers


def parse_integer_trace(code: str) -> dict:
    path = P43B_BUILD / f"{code}.integer_trace"
    assert path.is_file(), f"Missing frozen trace: {path}"
    data = path.read_bytes()
    if code == "gross":
        digest = hashlib.sha256(data).hexdigest()
        assert digest == EXPECTED_GROSS_TRACE_SHA, (
            f"gross.integer_trace sha256 mismatch: {digest} != {EXPECTED_GROSS_TRACE_SHA}"
        )
    h_axes: list[list[int]] = [[], []]
    frames: list[dict] = []
    for line in data.splitlines():
        parts = line.split()
        tag = parts[0]
        if tag == b"H":
            ax = int(parts[1])
            h_axes[ax].append(int(parts[2], 2))
        elif tag == b"FRAME":
            frames.append(
                {
                    "fid": int(parts[1]),
                    "best": int(parts[2]),
                    "prior": int(parts[7]),
                    "app": [],
                    "stim": [],
                    "pw": [],
                }
            )
        elif tag == b"APP":
            frames[-1]["app"].append([int(v) for v in parts[1:]])
        elif tag == b"IN":
            frames[-1]["stim"].append(
                {
                    "ax": int(parts[1]),
                    "hard": int(parts[2], 2),
                    "syn": int(parts[3], 2),
                    "rho": [int(v) for v in parts[4:]],
                }
            )
        elif tag == b"PW":
            frames[-1]["pw"].append((int(parts[1]), int(parts[2], 2), int(parts[3], 2)))
    assert len(frames) == 24, (code, len(frames))
    # rows_for(axes) in frozen model: measured X checks (axes[1]) followed by Z checks (axes[0])
    h_rows = list(h_axes[1]) + list(h_axes[0])
    n = len(frames[0]["app"][0])
    edges: list[tuple[int, int]] = []
    row_edges: list[list[int]] = [[] for _ in h_rows]
    for i, mask in enumerate(h_rows):
        for j in range(n):
            if (mask >> j) & 1:
                e = len(edges)
                edges.append((i, j))
                row_edges[i].append(e)
    return {
        "code": code,
        "n": n,
        "h_z": h_axes[0],
        "h_x": h_axes[1],
        "h_rows": h_rows,
        "m_x": len(h_axes[1]),
        "m_z": len(h_axes[0]),
        "edges": edges,
        "row_edges": row_edges,
        "frames": frames,
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def check_integrity_and_boundaries() -> dict:
    subprocess.run(
        ["sha256sum", "--check", "--quiet", "reference.sha256", "results.sha256"],
        cwd=ROOT,
        check=True,
    )
    resolved_commit = subprocess.check_output(
        ["git", "rev-parse", f"{TAG}^{{commit}}"], cwd=ROOT, text=True
    ).strip()
    assert resolved_commit == TAG_COMMIT, f"Tag mismatch: {resolved_commit} != {TAG_COMMIT}"

    diff_res = subprocess.run(
        [
            "git",
            "diff",
            TAG,
            "--",
            "experiments/p4_3/",
            "results/p4_3/",
            "experiments/p4_3b/",
            "results/p4_3b/",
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

    if OLD_REPO.exists():
        old_status = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=OLD_REPO, text=True
        ).strip()
        assert old_status == "", f"Read-only old repo dirty:\n{old_status}"

    git_res = subprocess.check_output(
        ["git", "status", "--porcelain", "-uall"], cwd=ROOT, text=True
    )
    for line in git_res.splitlines():
        status = line[:2]
        path = line[3:].strip()
        if status == "??":
            assert any(
                path == p or path.startswith(p) for p in ALLOWED_UNTRACKED_PREFIXES
            ), f"Untracked path outside whitelist: {path}"
        else:
            assert any(
                path == p or path.startswith(p) for p in ALLOWED_AGY_MOD_PREFIXES
            ), f"Modified tracked path outside agy docs: {line}"

    for name in EXPECTED_DELIVERABLES:
        p = RESULTS_DIR / name
        assert p.is_file(), f"Missing deliverable: {p}"

    log_text = (RESULTS_DIR / "p4_3c.log").read_text(encoding="utf-8")
    assert "bash experiments/p4_3c/run_p4_3c.sh exit=0" in log_text
    assert "two binaries, each linked with six allocation/GE guards" in log_text
    assert "allocations=0 ge=0" in log_text
    assert "p4_3 and p4_3b both unchanged including untracked regular files" in log_text

    # Verify SHA-256 of deliverables logged inside p4_3c.log
    logged_hashes: dict[str, str] = {}
    for line in log_text.splitlines():
        parts = line.split()
        if len(parts) == 2 and len(parts[0]) == 64 and parts[1].startswith("results/p4_3c/"):
            logged_hashes[parts[1]] = parts[0]
    for name in EXPECTED_DELIVERABLES:
        if name == "p4_3c.log":
            continue
        rel = f"results/p4_3c/{name}"
        assert rel in logged_hashes, f"Deliverable missing from log hashes: {rel}"
        actual = sha256_file(RESULTS_DIR / name)
        assert actual == logged_hashes[rel], f"Hash mismatch for {rel}: {actual} != {logged_hashes[rel]}"

    ev = json.loads((RESULTS_DIR / "c6_evidence.json").read_text(encoding="utf-8"))
    memo_actual = sha256_file(RESULTS_DIR / "REBUTTAL_TASK_002C.md")
    assert memo_actual == ev["memo_sha256"], "REBUTTAL_TASK_002C.md sha256 mismatch vs c6_evidence.json"

    return {
        "tag": TAG,
        "tag_commit": resolved_commit,
        "deliverables_checked": len(EXPECTED_DELIVERABLES),
        "hashes_matched": len(logged_hashes),
        "memo_sha256": memo_actual,
    }


def check_schedule_ports(
    trace: dict, sched: dict, expect_4tuple: bool = False, check_exit_range: tuple[int, ...] = (1, 2, 3, 4, 5, 6)
) -> dict:
    """Independently verify layer sets, banking, SDP 1R+1W, RAW/WAR, init, and handoff."""
    code = trace["code"]
    n = trace["n"]
    edges = trace["edges"]
    row_edges = trace["row_edges"]
    lanes = sched["lanes"]
    app_bank = sched["APP_bank"]
    app_addr = sched["APP_addr"]
    c2v_bank = sched["C2V_bank"]
    c2v_addr = sched["C2V_addr"]
    init = sched["init"]
    per_iter = sched["per_iter"]
    pad = sched["pad"]
    offset = sched["offset"]
    transfer = sched["transfer"]
    syn_cycles = sched["syndrome"]
    handoff = sched["handoff"]
    stream = sched["stream"]
    layers_meta = sched["layers"]

    assert offset == 4 + (pad - 1) + 11 + 1, (code, offset, pad)
    assert len(app_bank) == n and len(app_addr) == n
    assert len(c2v_bank) == len(edges) and len(c2v_addr) == len(edges)

    # Check unique (bank, addr) bijection for APP and C2V
    app_locs = set(zip(app_bank, app_addr))
    assert len(app_locs) == n, "APP (bank, addr) collision"
    c2v_locs = set(zip(c2v_bank, c2v_addr))
    assert len(c2v_locs) == len(edges), "C2V (bank, addr) collision"

    if expect_4tuple:
        for j in range(n):
            assert app_addr[j] == j // 4, f"4-tuple addr violated at {j}: {app_addr[j]}"
        for w in range((n + 3) // 4):
            grp = [app_bank[j] for j in range(4 * w, min(n, 4 * w + 4))]
            assert len(set(grp)) == len(grp), f"4-tuple bank dup at word {w}: {grp}"
        assert len(handoff) == (n + 3) // 4
        for w, beats in enumerate(handoff):
            assert len(beats) == 1, f"Tier 1 handoff word {w} took {len(beats)} beats"
            assert beats[0] == list(range(4 * w, min(n, 4 * w + 4)))

    # Check frozen XZ color-layer sets preserved
    expected_layers = frozen_xz_layers(trace["h_x"], trace["h_z"], code)
    assert len(layers_meta) == len(expected_layers)
    for lm, exp_set in zip(layers_meta, expected_layers):
        assert set(lm["order"]) == exp_set and len(lm["order"]) == len(exp_set), (
            f"{code} layer {lm['layer']} set changed"
        )

    # Verify stream covers every edge exactly once, 1 row per beat, <= lanes edges/beat
    seen_edges: list[int] = []
    row_beats: dict[int, list[int]] = {}
    prev_t = -1
    for t, row, beat in stream:
        assert t > prev_t, f"Non-monotonic stream tick: {t} <= {prev_t}"
        prev_t = t
        assert 1 <= len(beat) <= lanes, (code, t, len(beat), lanes)
        assert len(beat) <= pad * lanes
        ab_seen = set()
        cb_seen = set()
        for e in beat:
            ri, j = edges[e]
            assert ri == row, f"Edge {e} belongs to row {ri}, not {row}"
            assert app_bank[j] not in ab_seen, f"APP bank collision at tick {t}, row {row}, qubit {j}"
            assert c2v_bank[e] not in cb_seen, f"C2V bank collision at tick {t}, row {row}, edge {e}"
            ab_seen.add(app_bank[j])
            cb_seen.add(c2v_bank[e])
            seen_edges.append(e)
        row_beats.setdefault(row, []).append(t)
    assert sorted(seen_edges) == list(range(len(edges))), "Stream edge coverage mismatch"
    for r, ts in row_beats.items():
        assert len(ts) <= pad, f"Row {r} spans {len(ts)} > pad={pad}"

    # Verify layer drain and per_iter arithmetic
    last_issue = max(t for t, _, _ in stream)
    last_wb = last_issue + offset
    assert last_wb + 1 + syn_cycles == per_iter, (last_wb, syn_cycles, per_iter)
    assert len(stream) == sched["lookup_beats"]
    base_beats = sum(math.ceil(len(re) / lanes) for re in row_edges)
    assert base_beats == sched["base_beats"]
    assert len(stream) - base_beats == sched["bank_stalls"]
    assert per_iter - len(stream) - syn_cycles == sched["layer_drains"]

    # Check SDP 1R+1W, DOA_REG=1 (read_delay=2), RAW/WAR, init, and handoff across all exit iters
    min_raw = None
    for iters in check_exit_range:
        # Collect per-(mem, bank) events as (tick, wr, addr)
        events_by_bank: dict[tuple[str, int], list[tuple[int, int, int]]] = {}

        def add_ev(mem: str, bank: int, addr: int, tick: int, wr: int) -> None:
            events_by_bank.setdefault((mem, bank), []).append((tick, wr, addr))

        # Init writes
        for j in range(n):
            b, a = app_bank[j], app_addr[j]
            assert a < init, f"APP init overflow at j={j}, addr={a}, init={init}"
            add_ev("APP", b, a, a, 1)
        for e in range(len(edges)):
            b, a = c2v_bank[e], c2v_addr[e]
            assert a < init, f"C2V init overflow at e={e}, addr={a}, init={init}"
            add_ev("C2V", b, a, a, 1)

        # Body iterations
        for it in range(iters):
            base = init + it * per_iter
            for t_rel, row, beat in stream:
                ti = base + t_rel
                for e in beat:
                    _, j = edges[e]
                    add_ev("APP", app_bank[j], app_addr[j], ti + 2, 0)
                    add_ev("APP", app_bank[j], app_addr[j], ti + offset, 1)
                    add_ev("C2V", c2v_bank[e], c2v_addr[e], ti + 2, 0)
                    add_ev("C2V", c2v_bank[e], c2v_addr[e], ti + offset, 1)

        # Handoff reads after last syndrome check
        h_start = init + iters * per_iter
        h_tick = h_start
        for w, beats in enumerate(handoff):
            for qs in beats:
                assert len(qs) <= 4
                ab_seen = set()
                for j in qs:
                    assert app_bank[j] not in ab_seen, (
                        f"Handoff APP bank collision at word {w}, tick {h_tick}, j={j}"
                    )
                    ab_seen.add(app_bank[j])
                    add_ev("APP", app_bank[j], app_addr[j], h_tick, 0)
                h_tick += 1
        assert (h_tick - h_start) + 2 == transfer, (h_tick - h_start, transfer)

        # Check every bank chronologically
        for (mem, bank), evs in events_by_bank.items():
            last_write: dict[int, int] = {}
            busy_until: dict[int, int] = {}
            tick_ops: dict[int, tuple[list[int], list[int]]] = {}
            for tick, wr, addr in sorted(evs, key=lambda x: (x[0], -x[1])):
                reads, writes = tick_ops.setdefault(tick, ([], []))
                if wr:
                    writes.append(addr)
                else:
                    reads.append(addr)
            for tick in sorted(tick_ops):
                reads, writes = tick_ops[tick]
                assert len(reads) <= 1 and len(writes) <= 1, (
                    f"Port conflict {mem}[{bank}] t={tick}: R={reads} W={writes}"
                )
                if reads and writes:
                    assert reads[0] != writes[0], (
                        f"Same-cycle same-addr R&W {mem}[{bank}] t={tick} addr={reads[0]}"
                    )
                for a in writes:
                    if a in busy_until and busy_until[a] >= tick:
                        raise AssertionError(
                            f"WAR hazard {mem}[{bank}] addr={a} t={tick} busy_until={busy_until[a]}"
                        )
                    if a in last_write and last_write[a] == tick:
                        raise AssertionError(f"WAW hazard {mem}[{bank}] addr={a} t={tick}")
                    last_write[a] = tick
                for a in reads:
                    if a not in last_write or last_write[a] >= tick:
                        raise AssertionError(
                            f"RAW hazard {mem}[{bank}] addr={a} read_t={tick} last_w={last_write.get(a)}"
                        )
                    if a in busy_until and busy_until[a] >= tick:
                        raise AssertionError(f"Read overlap {mem}[{bank}] addr={a} t={tick}")
                    # Track inter-write-to-read margin only on body reads (t >= init)
                    if tick >= init and tick < h_start:
                        gap = tick - last_write[a]
                        if min_raw is None or gap < min_raw:
                            min_raw = gap
                    busy_until[a] = tick + 2

    # Z marginal overlap check: last Z marginal write tick+3 < next frame init
    n_words = (n + 3) // 4
    last_z_plus3 = (n_words - 1) + 2 + 3
    assert last_z_plus3 < init, f"Z marginal overlap violated: {last_z_plus3} >= {init}"

    return {
        "min_read_after_write": min_raw,
        "last_z_plus3": last_z_plus3,
        "z_margin": init - last_z_plus3,
        "lookup_beats": len(stream),
        "base_beats": base_beats,
        "bank_stalls": len(stream) - base_beats,
        "layer_drains": per_iter - len(stream) - syn_cycles,
    }


def run_negative_controls(traces: dict, t1: dict, t2: dict) -> list[str]:
    passed = []

    def expect_reject(name: str, fn) -> None:
        try:
            fn()
        except AssertionError:
            passed.append(name)
            return
        raise AssertionError(f"Negative control NOT rejected: {name}")

    # 1. Duplicate C2V_bank inside a single beat
    bad = json.loads(json.dumps(t1["gross"]))
    t0, r0, b0 = bad["stream"][0]
    bad["C2V_bank"][b0[1]] = bad["C2V_bank"][b0[0]]
    expect_reject("dup_c2v_bank_in_beat", lambda: check_schedule_ports(traces["gross"], bad, True))

    # 2. Duplicate APP_bank inside a single beat
    bad = json.loads(json.dumps(t1["gross"]))
    t0, r0, b0 = bad["stream"][0]
    _, j0 = traces["gross"]["edges"][b0[0]]
    _, j1 = traces["gross"]["edges"][b0[1]]
    bad["APP_bank"][j1] = bad["APP_bank"][j0]
    expect_reject("dup_app_bank_in_beat", lambda: check_schedule_ports(traces["gross"], bad, False))

    # 3. Remove 1 boundary bubble from Gross Tier 2 tight layer boundary (min_raw=1 -> 0)
    bad = json.loads(json.dumps(t2["gross"]))
    target_start = bad["layers"][1]["start"]
    new_stream = []
    for t, row, beat in bad["stream"]:
        new_stream.append([t - 1 if t >= target_start else t, row, beat])
    bad["stream"] = new_stream
    bad["per_iter"] -= 1
    bad["layer_drains"] -= 1
    expect_reject("missing_1_bubble_tier2_gross", lambda: check_schedule_ports(traces["gross"], bad, False))

    # 4. Advance Gross Tier 1 layer 1+ by 3 cycles (min_raw=3 -> 0 -> RAW hazard)
    bad = json.loads(json.dumps(t1["gross"]))
    target_start = bad["layers"][1]["start"]
    new_stream = []
    for t, row, beat in bad["stream"]:
        new_stream.append([t - 3 if t >= target_start else t, row, beat])
    bad["stream"] = new_stream
    bad["per_iter"] -= 3
    bad["layer_drains"] -= 3
    expect_reject("advance_3_cycles_tier1_gross", lambda: check_schedule_ports(traces["gross"], bad, True))

    # 5. Corrupt 4-tuple APP_bank permutation (handoff conflict)
    bad = json.loads(json.dumps(t1["gross"]))
    bad["APP_bank"][1] = bad["APP_bank"][0]
    expect_reject("corrupt_4tuple_handoff", lambda: check_schedule_ports(traces["gross"], bad, True))

    return passed


def replay_qbp_bit_exact(trace: dict, sched: dict, tmax: int = 6) -> dict:
    """Independent physical-(bank, addr) fixed-point QBP + u8.4 marginal replay."""
    n = trace["n"]
    m_x = trace["m_x"]
    edges = trace["edges"]
    row_edges = trace["row_edges"]
    app_bank = sched["APP_bank"]
    app_addr = sched["APP_addr"]
    c2v_bank = sched["C2V_bank"]
    c2v_addr = sched["C2V_addr"]
    offset = sched["offset"]
    per_iter = sched["per_iter"]
    stream = sched["stream"]

    app_depth = max(app_addr) + 1
    c2v_depth = max(c2v_addr) + 1
    n_banks = sched["lanes"]

    def run_frame(prior: int, syn_x: int, syn_z: int, expect_early: bool) -> tuple[list[list[int]], list[list[int]], int]:
        # Physical banked RAMs: app_ram[bank][addr] = (x, y, z)
        app_ram = [[(prior, prior, prior) for _ in range(app_depth)] for _ in range(n_banks)]
        c2v_ram = [[0 for _ in range(c2v_depth)] for _ in range(n_banks)]
        syndrome = syn_x | (syn_z << m_x)

        exited = 0
        for it in range(1, tmax + 1):
            pending: dict[int, list[tuple[int, int, int, int, int, tuple[int, int, int], int]]] = {}
            fetched: dict[int, list[tuple[int, int, int, int, int, tuple[int, int, int], int]]] = {}
            ptr = 0
            for tick in range(per_iter + 1):
                for ab, aa, cb, ca, post, old_msg in pending.pop(tick, ()):
                    app_ram[ab][aa] = post
                    c2v_ram[cb][ca] = old_msg
                if ptr < len(stream) and stream[ptr][0] + 4 == tick:
                    issue, row, beat = stream[ptr]
                    ptr += 1
                    own = 0 if row < m_x else 2
                    wb = issue + offset
                    for e in beat:
                        _, j = edges[e]
                        ab, aa = app_bank[j], app_addr[j]
                        cb, ca = c2v_bank[e], c2v_addr[e]
                        xyz = app_ram[ab][aa]
                        old_m = c2v_ram[cb][ca]
                        v0 = clip(xyz[0] - (0 if own == 0 else old_m), 4095)
                        v1 = clip(xyz[1] - (0 if own == 1 else old_m), 4095)
                        v2 = clip(xyz[2] - (0 if own == 2 else old_m), 4095)
                        v = (v0, v1, v2)
                        q = soft_q14(v[(own + 1) % 3], v[(own + 2) % 3]) - soft_q14(0, v[own])
                        lam = clip(rne(q, 9), 511)
                        fetched.setdefault(row, []).append((e, ab, aa, cb, ca, xyz, old_m, lam, wb))
                    if len(fetched[row]) == len(row_edges[row]):
                        batch = fetched.pop(row)
                        parity = ((syndrome >> row) + sum(1 for item in batch if item[7] < 0)) & 1
                        for e, ab, aa, cb, ca, xyz, old_m, lam, t_wb in batch:
                            assert t_wb >= tick + 11, (t_wb, tick)
                            mag = min(abs(item[7]) for item in batch if item[0] != e)
                            signed_mag = (-6 if (parity ^ (lam < 0)) else 6) * mag
                            out_m = clip(rne(signed_mag, 3), 511)
                            post = (
                                clip(xyz[0] + (0 if own == 0 else (out_m - old_m)), 4095),
                                clip(xyz[1] + (0 if own == 1 else (out_m - old_m)), 4095),
                                clip(xyz[2] + (0 if own == 2 else (out_m - old_m)), 4095),
                            )
                            pending.setdefault(t_wb, []).append((ab, aa, cb, ca, post, out_m))
            assert not pending and not fetched and ptr == len(stream)
            # Check hard decision syndrome
            hx = 0
            hz = 0
            for j in range(n):
                x, y, z = app_ram[app_bank[j]][app_addr[j]]
                h = min(range(4), key=(0, x, y, z).__getitem__)
                if h in (1, 2):
                    hx |= 1 << j
                if h in (2, 3):
                    hz |= 1 << j
            matched = syn_of(trace["h_z"], hx) == syn_z and syn_of(trace["h_x"], hz) == syn_x
            exited = it
            if matched:
                assert expect_early, f"Unexpected early exit at iter {it}"
                break
            else:
                assert not expect_early, f"Early-exit frame failed to match syndrome"

        # Read back APP in physical order & compute u8.4 marginal
        app_out = [[0] * n for _ in range(3)]
        hard_out = [0, 0]
        rho_out = [[0] * n for _ in range(2)]
        for j in range(n):
            x, y, z = app_ram[app_bank[j]][app_addr[j]]
            app_out[0][j], app_out[1][j], app_out[2][j] = x, y, z
            w = (0, x, y, z)
            low = min(w)
            ws = (w[0] - low, w[1] - low, w[2] - low, w[3] - low)
            for ax in (0, 1):
                d = soft_q14(ws[3 if ax else 1], ws[2]) - soft_q14(ws[0], ws[1 if ax else 3])
                if d < 0:
                    hard_out[ax] |= 1 << j
                rho_out[ax][j] = min(255, rne(abs(d), 10))
        return app_out, hard_out, rho_out, exited

    # Early exit test with zero syndrome
    prior0 = trace["frames"][0]["prior"]
    _, _, _, e_it = run_frame(prior0, 0, 0, True)
    assert e_it == 1

    app_checked = 0
    rho_checked = 0
    for fr in trace["frames"]:
        # stim[0] is axis 0 (Z stabilizer syndrome), stim[1] is axis 1 (X stabilizer syndrome)
        st0, st1 = fr["stim"][0], fr["stim"][1]
        assert st0["ax"] == 0 and st1["ax"] == 1
        app_out, hard_out, rho_out, exited = run_frame(fr["prior"], st1["syn"], st0["syn"], False)
        assert exited == tmax
        assert app_out == fr["app"], f"APP mismatch {trace['code']} frame {fr['fid']}"
        assert hard_out[0] == st0["hard"] and hard_out[1] == st1["hard"], (
            f"Hard mismatch {trace['code']} frame {fr['fid']}"
        )
        assert rho_out[0] == st0["rho"] and rho_out[1] == st1["rho"], (
            f"Rho mismatch {trace['code']} frame {fr['fid']}"
        )
        app_checked += 3 * n
        rho_checked += 2 * n

    return {
        "frames": len(trace["frames"]),
        "early": 1,
        "app_checked": app_checked,
        "rho_checked": rho_checked,
        "bit_exact_mismatch": 0,
    }


def check_csv_and_gates(c1_rows: list[dict[str, str]], c2_rows: list[dict[str, str]], p43b_rows: list[dict[str, str]]) -> dict:
    b_idx = {(r["code"], int(r["K"])): r for r in p43b_rows}
    c1_idx = {(r["code"], r["variant"], int(r["K"])): r for r in c1_rows}
    c2_idx = {(r["code"], r["variant"], int(r["K"])): r for r in c2_rows}
    assert len(c1_rows) == 18 and len(c2_rows) == 18

    # Cross-check Baseline rows against frozen p4_3b
    for code in ("gross", "r9", "r13"):
        for k in (1, 2):
            br = b_idx[(code, k)]
            cr = c1_idx[(code, "Baseline", k)]
            for field in ("init", "per_iter", "transfer", "L_qbp_worst", "L_gcd", "L_e2e_best", "L_e2e_worst", "II_gcd", "II_e2e"):
                b_field = {"init": "L_qbp_init", "per_iter": "L_qbp_per_iter", "transfer": "L_qbp_transfer"}.get(field, field)
                assert int(cr[field]) == int(br[b_field]), (code, k, field, cr[field], br[b_field])
            assert abs(float(cr["L_e2e_avg_p010"]) - float(br["L_e2e_avg"])) < 1e-4

    # Cross-check arithmetic for every row in c1
    for r in c1_rows:
        init = int(r["init"])
        per = int(r["per_iter"])
        tr = int(r["transfer"])
        lgcd = int(r["L_gcd"])
        igcd = int(r["II_gcd"])
        qbp_w = init + 6 * per + tr
        assert int(r["L_qbp_worst"]) == qbp_w
        assert int(r["L_e2e_best"]) == init + per + tr
        assert int(r["L_e2e_worst"]) == qbp_w + lgcd
        assert int(r["II_e2e"]) == max(qbp_w, igcd)
        exp_b = "GCD" if igcd > qbp_w else "QBP"
        assert r["bottleneck"] == exp_b
        assert int(r["throttle_cycles"]) == max(0, igcd - qbp_w)
        avg03 = init + tr + float(r["avg_iter_p003"]) * per + float(r["trigger_rate_p003"]) * lgcd
        avg10 = init + tr + float(r["avg_iter_p010"]) * per + float(r["trigger_rate_p010"]) * lgcd
        assert abs(float(r["L_e2e_avg_p003"]) - avg03) < 1e-4
        assert abs(float(r["L_e2e_avg_p010"]) - avg10) < 1e-4
        assert int(r["conflicts"]) == 0 and int(r["raw_hazards"]) == 0
        assert int(r["bit_exact_mismatch"]) == 0 and int(r["allocations"]) == 0 and int(r["ge"]) == 0

    # Verify Tier 1 adoption gate (PASS all)
    gt1 = c1_idx[("gross", "Tier1", 1)]
    gbase = c1_idx[("gross", "Baseline", 1)]
    gain_qbp = (int(gbase["L_qbp_worst"]) - int(gt1["L_qbp_worst"])) / int(gbase["L_qbp_worst"]) * 100.0
    gain_ii = (int(gbase["II_e2e"]) - int(gt1["II_e2e"])) / int(gbase["II_e2e"]) * 100.0
    assert abs(float(gt1["gain_qbp_pct"]) - gain_qbp) < 1e-3
    assert abs(float(gt1["gain_II_pct"]) - gain_ii) < 1e-3
    assert gain_qbp >= 20.0 and gain_ii >= 20.0
    assert int(gt1["delta_LUT6"]) <= 500 and float(gt1["delta_BRAM36"]) <= 1.0 and int(gt1["delta_DSP48E1"]) == 0
    assert float(gt1["rtl_days_max"]) <= 1.0

    # Verify Tier 2 fails strict high bar
    gt2 = c1_idx[("gross", "Tier2", 1)]
    r9t2 = c1_idx[("r9", "Tier2", 1)]
    r13t2 = c1_idx[("r13", "Tier2", 1)]
    assert gt2["routing_risk"] == "high"
    assert float(gt2["rtl_days_min"]) > 2.0
    assert int(gt2["throttle_cycles"]) == 436
    assert abs(float(r9t2["lane_idle"]) - 0.4) < 1e-6
    assert abs(float(r13t2["lane_idle"]) - (1.0 - 624 / (168 * 6))) < 1e-6
    # Verify c2 budget consistency with c1
    for key, r1 in c1_idx.items():
        r2 = c2_idx[key]
        for f in ("delta_LUT6", "delta_FF", "delta_BRAM36", "delta_DSP48E1", "LUT6", "FF", "BRAM36_eq", "DSP48E1", "routing_risk"):
            assert r1[f] == r2[f], (key, f, r1[f], r2[f])

    return {
        "gross_tier1_gain_qbp_pct": round(gain_qbp, 5),
        "gross_tier1_gain_II_pct": round(gain_ii, 5),
        "gross_tier1_delta_budget": f"+{gt1['delta_LUT6']} LUT6 / +{gt1['delta_FF']} FF / +{gt1['delta_BRAM36']} BRAM36 / +{gt1['delta_DSP48E1']} DSP",
        "gross_tier2_throttle_K1": int(gt2["throttle_cycles"]),
        "surface_tier2_idle": {"r9": float(r9t2["lane_idle"]), "r13": float(r13t2["lane_idle"])},
    }


def main() -> None:
    print("[1/4] Checking integrity, git tag, read-only boundaries, and deliverable SHA-256...")
    binfo = check_integrity_and_boundaries()
    print(f"      OK: tag={binfo['tag']} ({binfo['tag_commit'][:7]}), {binfo['deliverables_checked']} deliverables verified")

    print("[2/4] Independently checking layer sets, SDP 1R+1W, RAW/WAR, init, handoff & 5 negative controls...")
    traces = {c: parse_integer_trace(c) for c in ("gross", "r9", "r13")}
    t1 = json.loads((RESULTS_DIR / "c3_tier1_schedule.json").read_text(encoding="utf-8"))
    t2 = json.loads((RESULTS_DIR / "c4_tier2_schedule.json").read_text(encoding="utf-8"))
    c1_rows = load_csv(RESULTS_DIR / "c1_qbp_speedup_compare.csv")
    c2_rows = load_csv(RESULTS_DIR / "c2_budget_delta_7020.csv")
    p43b_rows = load_csv(P43B_RESULTS / "b1_k1_ports_e2e.csv")
    c1_idx = {(r["code"], r["variant"], int(r["K"])): r for r in c1_rows}

    port_summary = {}
    for variant, table, is_t1 in (("Tier1", t1, True), ("Tier2", t2, False)):
        for code in ("gross", "r9", "r13"):
            res = check_schedule_ports(traces[code], table[code], expect_4tuple=is_t1)
            row = c1_idx[(code, variant, 1)]
            assert res["min_read_after_write"] == int(row["min_read_after_write"]), (code, variant, res, row["min_read_after_write"])
            assert res["last_z_plus3"] == int(row["last_z_plus3"])
            assert res["z_margin"] == int(row["z_margin"])
            assert res["lookup_beats"] == int(row["lookup_beats"])
            assert res["base_beats"] == int(row["base_beats"])
            assert res["bank_stalls"] == int(row["bank_stalls"])
            assert res["layer_drains"] == int(row["layer_drains"])
            port_summary[f"{code}_{variant}"] = res
            print(
                f"      OK {code} {variant}: min_raw={res['min_read_after_write']} "
                f"stalls={res['bank_stalls']} drains={res['layer_drains']} z_margin={res['z_margin']}"
            )

    neg = run_negative_controls(traces, t1, t2)
    assert len(neg) == 5
    print(f"      OK negative controls ({len(neg)}/5 rejected): {', '.join(neg)}")

    print("[3/4] Independent bit-exact physical-bank QBP + u8.4 marginal replay (24+1 frames each)...")
    replay_summary = {}
    for variant, table in (("Tier1", t1), ("Tier2", t2)):
        for code in ("gross", "r9", "r13"):
            res = replay_qbp_bit_exact(traces[code], table[code])
            replay_summary[f"{code}_{variant}"] = res
            print(
                f"      OK {code} {variant}: frames={res['frames']}+{res['early']} "
                f"APP={res['app_checked']} rho={res['rho_checked']} mismatch=0"
            )

    print("[4/4] Verifying CSV cross-checks and Tier 1/Tier 2 adoption/stop-loss gates...")
    ginfo = check_csv_and_gates(c1_rows, c2_rows, p43b_rows)
    print(
        f"      OK Tier 1 PASS: Gross QBP/II -{ginfo['gross_tier1_gain_II_pct']:.2f}%, "
        f"{ginfo['gross_tier1_delta_budget']}"
    )
    print(
        f"      OK Tier 2 REJECT: routing=high, rtl_days=3-5, "
        f"Gross K=1 GCD throttle={ginfo['gross_tier2_throttle_K1']} cyc, "
        f"R9/R13 idle={ginfo['surface_tier2_idle']['r9']*100:.1f}%/{ginfo['surface_tier2_idle']['r13']*100:.1f}%"
    )
    print("TASK-002C BLACK-BOX ACCEPTANCE: PASS (Tier 1 Adopted / Tier 2 Rejected)")


if __name__ == "__main__":
    main()
