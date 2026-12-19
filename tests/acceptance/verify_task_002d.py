#!/usr/bin/env python3
"""Independent black-box acceptance checks for TASK-002D (Final Pre-RTL Software Closure).

Strictly read-only against Codex outputs (experiments/p4_3d, results/p4_3d, build/p4_3d),
tagged p4-3c-task002c-locked (f61a925), earlier frozen archives, reference/, requirements.lock,
and ../BP_LCGCD_CProject. Zero imports from experiments/p4_3d/.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "results" / "p4_3d"
BUILD_DIR = ROOT / "build" / "p4_3d"
P43B_BUILD = ROOT / "build" / "p4_3b"
OLD_REPO = ROOT.parent / "BP_LCGCD_CProject"

TAG = "p4-3c-task002c-locked"
TAG_COMMIT = "f61a925"

ALLOWED_AGY_MOD_PREFIXES = (
    "AGENTS.md",
    "docs/",
    "literature/",
    "tests/acceptance/",
)
ALLOWED_UNTRACKED_PREFIXES = ALLOWED_AGY_MOD_PREFIXES + (
    "experiments/p4_3d/",
    "results/p4_3d/",
)

EXPECTED_DELIVERABLES = (
    "P4_3D_CLOSURE_REPORT.md",
    "d1_a1_ports_e2e.csv",
    "d1_a1_schedule.json",
    "d1_replay_checks.json",
    "d2_offset_sweep.csv",
    "d2_optimality_cert.json",
    "d3_a4_w16_mfe.csv",
    "d3_baselines_updated.csv",
    "d3_latency_cdf.csv",
    "d3_queueing_rate.csv",
    "d3_relay_bp_check.md",
    "d3_samples.json",
    "d3_sustainable.csv",
    "d4_golden_traces.json",
    "d4_task003_card.json",
    "p4_3d.log",
)

EXPECTED_WRAP_SYMS = (
    "__wrap_malloc",
    "__wrap_calloc",
    "__wrap_realloc",
    "__wrap__Znwm",
    "__wrap__Znam",
    "__wrap_binary_matrix_systematize",
)

# Independently regenerated Q14 soft_rom from PWL knots.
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


SOFT_ROM = tuple(
    KNOTS[d // 8] - rne((KNOTS[d // 8] - KNOTS[d // 8 + 1]) * (d % 8), 3)
    for d in range(256)
)


def soft_q14(x: int, y: int) -> int:
    d = abs(x - y)
    return min(x, y) * 512 - (0 if d >= 256 else SOFT_ROM[d])


def clip(x: int, lim: int) -> int:
    return -lim if x < -lim else (lim if x > lim else x)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def load_csv(name: str) -> list[dict[str, str]]:
    with (RESULTS_DIR / name).open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def syn_of(h_rows: list[int], word: int) -> int:
    s = 0
    for i, row in enumerate(h_rows):
        if (word & row).bit_count() & 1:
            s |= 1 << i
    return s


def frozen_xz_layers(h_x: list[int], h_z: list[int], code: str) -> list[set[int]]:
    layers: list[set[int]] = []
    m_x = len(h_x)
    for h, offset in ((h_x, 0), (h_z, m_x)):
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
                            assert color[j] != color[r]
        for col in range(max(color) + 1):
            grp = {offset + i for i, c in enumerate(color) if c == col}
            used = 0
            for r in grp:
                row = h[r - offset]
                assert not (row & used)
                used |= row
            layers.append(grp)
    assert len(layers) == (8 if code == "gross" else 4)
    return layers


def parse_integer_trace(code: str) -> dict:
    path = BUILD_DIR / f"{code}.integer_trace"
    assert path.is_file(), f"Missing rebuilt golden trace: {path}"
    data = path.read_bytes()
    h_axes: list[list[int]] = [[], []]
    frames: list[dict] = []
    for line in data.splitlines():
        parts = line.split()
        tag = parts[0]
        if tag == b"H":
            h_axes[int(parts[1])].append(int(parts[2], 2))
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


def check_integrity_boundaries_and_golden() -> dict:
    subprocess.run(
        ["sha256sum", "--check", "--quiet", "reference.sha256", "results.sha256"],
        cwd=ROOT,
        check=True,
    )
    resolved = subprocess.check_output(
        ["git", "rev-parse", "--short", f"{TAG}^{{commit}}"], cwd=ROOT, text=True
    ).strip()
    assert resolved == TAG_COMMIT, (resolved, TAG_COMMIT)

    diff_res = subprocess.check_output(
        [
            "git",
            "diff",
            TAG,
            "--",
            "experiments/gate_7020/",
            "results/gate_7020/",
            "experiments/p4_3/",
            "results/p4_3/",
            "experiments/p4_3b/",
            "results/p4_3b/",
            "experiments/p4_3c/",
            "results/p4_3c/",
            "codes/",
            "model/",
            "architecture/",
            "verification/",
            "reference/",
            "CMakeLists.txt",
            "requirements.lock",
        ],
        cwd=ROOT,
        text=True,
    )
    assert not diff_res.strip(), f"Frozen/tagged paths modified:\n{diff_res}"

    if OLD_REPO.exists():
        old_status = subprocess.check_output(
            ["git", "status", "--porcelain"], cwd=OLD_REPO, text=True
        ).strip()
        assert old_status == "", f"Old repo dirty:\n{old_status}"

    git_res = subprocess.check_output(
        ["git", "status", "--porcelain", "-uall"], cwd=ROOT, text=True
    )
    for line in git_res.splitlines():
        status = line[:2]
        path = line[3:].strip()
        if status == "??":
            assert any(
                path == p or path.startswith(p) for p in ALLOWED_UNTRACKED_PREFIXES
            ), f"Untracked outside whitelist: {path}"
        else:
            assert any(
                path == p or path.startswith(p) for p in ALLOWED_AGY_MOD_PREFIXES
            ), f"Modified tracked outside agy docs: {line}"

    for name in EXPECTED_DELIVERABLES:
        assert (RESULTS_DIR / name).is_file(), f"Missing deliverable: {name}"

    log_text = (RESULTS_DIR / "p4_3d.log").read_text(encoding="utf-8")
    assert "bash experiments/p4_3d/run_p4_3d.sh exit=0" in log_text
    assert "all online executables linked with 6 allocation/GE symbol guards" in log_text
    assert "allocations=0 ge=0" in log_text
    assert "frozen dirs including untracked regular files and input digests unchanged" in log_text

    logged_hashes: dict[str, str] = {}
    for line in log_text.splitlines():
        parts = line.split()
        if len(parts) == 2 and len(parts[0]) == 64 and parts[1].startswith("results/p4_3d/"):
            logged_hashes[parts[1]] = parts[0]
    for name in EXPECTED_DELIVERABLES:
        if name == "p4_3d.log":
            continue
        rel = f"results/p4_3d/{name}"
        assert rel in logged_hashes, f"Missing from log hashes: {rel}"
        actual = sha256_file(RESULTS_DIR / name)
        assert actual == logged_hashes[rel], f"SHA-256 mismatch for {rel}"

    # Verify wrap symbols in compiled online binaries
    for exe in ("frozen", "frozen320", "frozen448", "measure", "replay"):
        ep = BUILD_DIR / exe
        assert ep.is_file(), f"Missing binary: {ep}"
        nm_out = subprocess.check_output(["nm", "-g", str(ep)], text=True)
        for sym in EXPECTED_WRAP_SYMS:
            assert f" T {sym}" in nm_out, f"{exe} missing guard {sym}"

    # Verify d4_task003_card references match exact artifact digests
    card = json.loads((RESULTS_DIR / "d4_task003_card.json").read_text(encoding="utf-8"))
    manifest = json.loads((RESULTS_DIR / "d4_golden_traces.json").read_text(encoding="utf-8"))
    sched_sha = sha256_file(RESULTS_DIR / "d1_a1_schedule.json")
    manifest_sha = sha256_file(RESULTS_DIR / "d4_golden_traces.json")
    assert card["schedule_sha256"] == sched_sha
    assert card["golden_manifest_sha256"] == manifest_sha
    assert card["supersedes"] == "results/p4_3b/b4_task003_card.json"
    assert card["single_code_per_bitstream"] is True
    assert card["W"] == 8 and card["candidates"] == 128

    # Verify all 6 golden traces in build/p4_3d/ (and compare against build/p4_3b/ if present)
    all_traces = {}
    all_traces.update(manifest["traces"])
    all_traces.update(manifest["historical_only"])
    assert len(all_traces) == 6
    for code, info in all_traces.items():
        p_d = BUILD_DIR / f"{code}.integer_trace"
        assert p_d.is_file(), f"Missing {p_d}"
        d_sha = sha256_file(p_d)
        assert d_sha == info["sha256"] == info["expected_sha256"], (code, d_sha, info["sha256"])
        assert p_d.stat().st_size == info["bytes"]
        p_b = P43B_BUILD / f"{code}.integer_trace"
        if p_b.is_file():
            assert sha256_file(p_b) == d_sha, f"build/p4_3b mismatch for {code}"

    return {
        "deliverables": len(EXPECTED_DELIVERABLES),
        "hashes_matched": len(logged_hashes),
        "golden_traces_verified": len(all_traces),
        "card_sha256": sha256_file(RESULTS_DIR / "d4_task003_card.json"),
    }


def check_a1_ports(trace: dict, sched: dict, check_exit_range=(1, 2, 3, 4, 5, 6)) -> dict:
    """Independently check A1 first-touch bypass, init=0, SDP 1R+1W, RAW/WAR, and handoff."""
    code = trace["code"]
    n = trace["n"]
    edges = trace["edges"]
    row_edges = trace["row_edges"]
    app_bank = sched["APP_bank"]
    app_addr = sched["APP_addr"]
    c2v_bank = sched["C2V_bank"]
    c2v_addr = sched["C2V_addr"]
    stream = sched["stream"]
    masks = sched["first_touch_masks"]
    layers_meta = sched["layers"]
    handoff = sched["handoff"]
    offset = sched["O"]
    per_iter = sched["per_iter"]
    transfer = sched["transfer"]
    syn_cycles = sched["syndrome"]

    assert sched["init"] == 0 and sched["a1"] is True
    assert len(sched["first_touch"]) == len(edges) and sum(sched["first_touch"]) == n
    assert sched["transfer_if_matched"] == 0
    assert len(masks) == len(stream)
    assert len(set(zip(app_bank, app_addr))) == n
    assert len(set(zip(c2v_bank, c2v_addr))) == len(edges)

    # 4-tuple permutation & single-beat handoff
    for j in range(n):
        assert app_addr[j] == j // 4
    for w in range((n + 3) // 4):
        grp = [app_bank[j] for j in range(4 * w, min(n, 4 * w + 4))]
        assert len(set(grp)) == len(grp)
        assert handoff[w] == [list(range(4 * w, min(n, 4 * w + 4)))]

    # Frozen XZ color layers preserved
    exp_layers = frozen_xz_layers(trace["h_x"], trace["h_z"], code)
    assert len(layers_meta) == len(exp_layers)
    for lm, exp_set in zip(layers_meta, exp_layers):
        assert set(lm["order"]) == exp_set

    # Verify exact first_touch mask assignment in iteration 1
    seen_q = set()
    ft_total = 0
    iter1_app_reads = 0
    for pc, (t, row, beat) in enumerate(stream):
        assert len(beat) <= 4
        m = masks[pc]
        exp_m = 0
        ab_seen, cb_seen = set(), set()
        for e in beat:
            ri, j = edges[e]
            assert ri == row
            assert app_bank[j] not in ab_seen
            assert c2v_bank[e] not in cb_seen
            ab_seen.add(app_bank[j])
            cb_seen.add(c2v_bank[e])
            if j not in seen_q:
                seen_q.add(j)
                exp_m |= 1 << c2v_bank[e]
                ft_total += 1
            else:
                iter1_app_reads += 1
        assert m == exp_m, f"first_touch mask mismatch at {code} pc={pc}: {m} != {exp_m}"
    assert ft_total == n and len(seen_q) == n

    # Check exact timing
    last_issue = max(t for t, _, _ in stream)
    assert last_issue + offset + 1 + syn_cycles == per_iter
    n_words = (n + 3) // 4
    assert n_words + 2 == transfer

    # Check SDP 1R+1W, DOA_REG=1, RAW, WAR across exit templates 1..6 (no init!)
    min_raw = None
    min_war = None
    for iters in check_exit_range:
        events_by_bank: dict[tuple[str, int], list[tuple[int, int, int]]] = {}

        def add(mem: str, bank: int, addr: int, tick: int, wr: int) -> None:
            events_by_bank.setdefault((mem, bank), []).append((tick, wr, addr))

        for it in range(iters):
            base = it * per_iter
            for pc, (t_rel, row, beat) in enumerate(stream):
                ti = base + t_rel
                m = masks[pc]
                for e in beat:
                    _, j = edges[e]
                    is_ft = (it == 0) and bool((m >> c2v_bank[e]) & 1)
                    if not is_ft:
                        add("APP", app_bank[j], app_addr[j], ti + 2, 0)
                    add("APP", app_bank[j], app_addr[j], ti + offset, 1)
                    if it > 0:
                        add("C2V", c2v_bank[e], c2v_addr[e], ti + 2, 0)
                    add("C2V", c2v_bank[e], c2v_addr[e], ti + offset, 1)

        # Triggered frames only do handoff reads
        h_start = iters * per_iter
        for w in range(n_words):
            for j in range(4 * w, min(n, 4 * w + 4)):
                add("APP", app_bank[j], app_addr[j], h_start + w, 0)

        for (mem, bank), evs in events_by_bank.items():
            last_w: dict[int, int] = {}
            pending_r: dict[int, int] = {}
            by_tick: dict[int, tuple[list[int], list[int]]] = {}
            for tick, wr, addr in evs:
                rs, ws = by_tick.setdefault(tick, ([], []))
                (ws if wr else rs).append(addr)
            for tick in sorted(by_tick):
                rs, ws = by_tick[tick]
                assert len(rs) <= 1 and len(ws) <= 1, (mem, bank, tick, rs, ws)
                if rs and ws:
                    assert rs[0] != ws[0], (mem, bank, tick, rs, ws)
                for a in ws:
                    if a in pending_r:
                        if pending_r[a] >= tick:
                            raise AssertionError(f"WAR hazard {mem}[{bank}] addr={a} t={tick}")
                        gap = tick - pending_r[a]
                        if min_war is None or gap < min_war:
                            min_war = gap
                    assert last_w.get(a, -1) != tick
                    last_w[a] = tick
                for a in rs:
                    if a not in last_w or last_w[a] >= tick:
                        raise AssertionError(f"RAW hazard {mem}[{bank}] addr={a} t={tick} last_w={last_w.get(a)}")
                    if a in pending_r and pending_r[a] >= tick:
                        raise AssertionError(f"Read overlap {mem}[{bank}] addr={a} t={tick}")
                    if tick < h_start:
                        gap = tick - last_w[a]
                        if min_raw is None or gap < min_raw:
                            min_raw = gap
                    pending_r[a] = tick + 2

    return {
        "min_raw": min_raw,
        "min_war": min_war,
        "first_round_APP_reads": iter1_app_reads,
        "first_touch_count": ft_total,
    }


def replay_a1_poisoned_ram(trace: dict, sched: dict, tmax: int = 6) -> dict:
    """Poison APP/C2V RAMs with sentinel 777777, NO init clear, carry dirty state across frames."""
    SENTINEL = 777777
    n = trace["n"]
    m_x = trace["m_x"]
    edges = trace["edges"]
    row_edges = trace["row_edges"]
    ab_map, aa_map = sched["APP_bank"], sched["APP_addr"]
    cb_map, ca_map = sched["C2V_bank"], sched["C2V_addr"]
    stream = sched["stream"]
    masks = sched["first_touch_masks"]
    offset = sched["O"]
    per_iter = sched["per_iter"]

    app_ram = [[(SENTINEL, SENTINEL, SENTINEL) for _ in range(max(aa_map) + 1)] for _ in range(4)]
    c2v_ram = [[SENTINEL for _ in range(max(ca_map) + 1)] for _ in range(4)]

    def run_frame(prior: int, syn_x: int, syn_z: int, expect_early: bool):
        syndrome = syn_x | (syn_z << m_x)
        exited = 0
        for it in range(1, tmax + 1):
            pending: dict[int, list] = {}
            fetched: dict[int, list] = {}
            ptr = 0
            for tick in range(per_iter + 1):
                for ab, aa, cb, ca, post, out_m in pending.pop(tick, ()):
                    app_ram[ab][aa] = post
                    c2v_ram[cb][ca] = out_m
                if ptr < len(stream) and stream[ptr][0] + 4 == tick:
                    issue, row, beat = stream[ptr]
                    m = masks[ptr]
                    ptr += 1
                    own = 0 if row < m_x else 2
                    wb = issue + offset
                    for e in beat:
                        _, j = edges[e]
                        ab, aa = ab_map[j], aa_map[j]
                        cb, ca = cb_map[e], ca_map[e]
                        is_ft = (it == 1) and bool((m >> cb) & 1)
                        xyz = (prior, prior, prior) if is_ft else app_ram[ab][aa]
                        old_m = 0 if it == 1 else c2v_ram[cb][ca]
                        assert xyz[0] != SENTINEL and xyz[1] != SENTINEL and xyz[2] != SENTINEL, (
                            f"APP sentinel leaked at {trace['code']} it={it} j={j}"
                        )
                        assert old_m != SENTINEL, (
                            f"C2V sentinel leaked at {trace['code']} it={it} e={e}"
                        )
                        v = (
                            clip(xyz[0] - (0 if own == 0 else old_m), 4095),
                            clip(xyz[1] - (0 if own == 1 else old_m), 4095),
                            clip(xyz[2] - (0 if own == 2 else old_m), 4095),
                        )
                        q = soft_q14(v[(own + 1) % 3], v[(own + 2) % 3]) - soft_q14(0, v[own])
                        lam = clip(rne(q, 9), 511)
                        fetched.setdefault(row, []).append((e, ab, aa, cb, ca, xyz, old_m, lam, wb))
                    if len(fetched[row]) == len(row_edges[row]):
                        batch = fetched.pop(row)
                        parity = ((syndrome >> row) + sum(1 for item in batch if item[7] < 0)) & 1
                        for e, ab, aa, cb, ca, xyz, old_m, lam, t_wb in batch:
                            assert t_wb >= tick + 11
                            mag = min(abs(item[7]) for item in batch if item[0] != e)
                            out_m = clip(rne((-6 if (parity ^ (lam < 0)) else 6) * mag, 3), 511)
                            post = (
                                clip(xyz[0] + (0 if own == 0 else (out_m - old_m)), 4095),
                                clip(xyz[1] + (0 if own == 1 else (out_m - old_m)), 4095),
                                clip(xyz[2] + (0 if own == 2 else (out_m - old_m)), 4095),
                            )
                            pending.setdefault(t_wb, []).append((ab, aa, cb, ca, post, out_m))
            assert not pending and not fetched and ptr == len(stream)
            hx = hz = 0
            for j in range(n):
                x, y, z = app_ram[ab_map[j]][aa_map[j]]
                h = min(range(4), key=(0, x, y, z).__getitem__)
                if h in (1, 2):
                    hx |= 1 << j
                if h in (2, 3):
                    hz |= 1 << j
            matched = syn_of(trace["h_z"], hx) == syn_z and syn_of(trace["h_x"], hz) == syn_x
            exited = it
            if matched:
                assert expect_early
                break
            assert not expect_early

        app_out = [[0] * n for _ in range(3)]
        hard_out = [0, 0]
        rho_out = [[0] * n for _ in range(2)]
        for j in range(n):
            x, y, z = app_ram[ab_map[j]][aa_map[j]]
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

    # Start with early-exit frame directly on poisoned RAM (proves iter-1 covers every site!)
    _, _, _, e_it = run_frame(trace["frames"][0]["prior"], 0, 0, True)
    assert e_it == 1
    for fr in trace["frames"]:
        st0, st1 = fr["stim"][0], fr["stim"][1]
        app_out, hard_out, rho_out, exited = run_frame(fr["prior"], st1["syn"], st0["syn"], False)
        assert exited == tmax
        assert app_out == fr["app"], f"APP mismatch {trace['code']} frame {fr['fid']}"
        assert hard_out[0] == st0["hard"] and hard_out[1] == st1["hard"]
        assert rho_out[0] == st0["rho"] and rho_out[1] == st1["rho"]

    return {"frames": len(trace["frames"]), "early": 1, "mismatch": 0}


def run_negative_controls(trace_g: dict, sched_g: dict) -> list[str]:
    rejected = []

    def must_fail(name: str, fn) -> None:
        try:
            fn()
        except AssertionError:
            rejected.append(name)
            return
        raise AssertionError(f"Negative control NOT rejected: {name}")

    # 1. Drop a first_touch bit
    bad = json.loads(json.dumps(sched_g))
    bad["first_touch_masks"][0] &= ~1
    must_fail("drop_first_touch_bit", lambda: replay_a1_poisoned_ram(trace_g, bad))

    # 2. Add spurious first_touch bit on a 2nd visit
    bad = json.loads(json.dumps(sched_g))
    seen = set()
    for pc, (_, _, beat) in enumerate(bad["stream"]):
        for e in beat:
            _, j = trace_g["edges"][e]
            if j in seen:
                bad["first_touch_masks"][pc] |= 1 << bad["C2V_bank"][e]
                break
        else:
            for e in beat:
                seen.add(trace_g["edges"][e][1])
            continue
        break
    must_fail("spurious_first_touch_bit", lambda: check_a1_ports(trace_g, bad))

    # 3. Advance Gross layer 1+ by 3 cycles (RAW hazard)
    bad = json.loads(json.dumps(sched_g))
    t_start = bad["layers"][1]["start"]
    bad["stream"] = [[t - 3 if t >= t_start else t, r, b] for t, r, b in bad["stream"]]
    bad["per_iter"] -= 3
    must_fail("advance_3_cycles_gross_raw", lambda: check_a1_ports(trace_g, bad))

    return rejected


def check_wpd2_cli_and_certs(traces: dict) -> dict:
    # CLI O=20 A1 test
    out = subprocess.check_output(
        [".venv/bin/python", "-B", "experiments/p4_3d/schedule_opt.py", "--code", "gross", "--offset", "20", "--a1"],
        cwd=ROOT,
        text=True,
    )
    s20 = json.loads(out)
    assert s20["O"] == 20 and s20["per_iter"] == 314
    p20 = check_a1_ports(traces["gross"], s20)
    assert p20["min_raw"] == 1

    # Optimality cert check
    cert = json.loads((RESULTS_DIR / "d2_optimality_cert.json").read_text(encoding="utf-8"))
    exp = {"gross": (0, 311), "r9": (13, 116), "r13": (20, 211)}
    for code, (stalls, per_iter) in exp.items():
        c = cert["codes"][code]
        assert c["timeout"] is False and c["gap"] == 0 and c["optimum_proved"] is True
        assert c["stalls_LB"] == c["stalls_UB"] == stalls
        assert c["per_iter_LB"] == c["per_iter_UB"] == per_iter
        if code in ("r9", "r13"):
            wb = c["witness_bank"]
            n = traces[code]["n"]
            assert len(wb) == n
            for w in range((n + 3) // 4):
                grp = wb[4 * w : min(n, 4 * w + 4)]
                assert len(set(grp)) == len(grp)
            # Recompute stall count from witness_bank
            recomp = 0
            for re_list in traces[code]["row_edges"]:
                cnt = {}
                for e in re_list:
                    b = wb[traces[code]["edges"][e][1]]
                    cnt[b] = cnt.get(b, 0) + 1
                if cnt:
                    recomp += max(cnt.values()) - 1
            assert recomp == stalls, (code, recomp, stalls)

    # Check 21 offset sweep rows
    sw = load_csv("d2_offset_sweep.csv")
    assert len(sw) == 21
    for r in sw:
        assert int(r["conflicts"]) == 0 and int(r["raw_hazards"]) == 0 and int(r["war_hazards"]) == 0
    return {"cli_gross_O20_per_iter": s20["per_iter"], "cli_gross_O20_min_raw": p20["min_raw"]}


def check_wpd3_stats_and_card() -> dict:
    # Check d1 CSV vs d4 card consistency
    d1 = load_csv("d1_a1_ports_e2e.csv")
    card = json.loads((RESULTS_DIR / "d4_task003_card.json").read_text(encoding="utf-8"))
    assert len(d1) == 6
    for r in d1:
        code = r["code"]
        k = int(r["K"])
        c_entry = card["codes"][code] if k == 1 else card["codes"][code]["K2"]
        assert int(r["L_e2e_worst"]) == c_entry["L_e2e_worst"]
        assert int(r["II_e2e"]) == c_entry["II_e2e"]
        assert int(r["conflicts"]) == 0 and int(r["raw_hazards"]) == 0 and int(r["war_hazards"]) == 0
        assert int(r["bit_exact_mismatch"]) == 0 and int(r["allocations"]) == 0 and int(r["ge"]) == 0
        # Verify exact A1 cycle arithmetic
        I = int(r["I"])
        Q = 6 * int(r["per_iter"]) + int(r["transfer"])
        D = I + 3
        H = max(D, int(r["II_gcd"]) - Q)
        assert int(r["L_qbp_worst"]) == Q
        assert int(r["a1_deferral_cycles"]) == D
        assert int(r["post_trigger_hold"]) == H
        assert int(r["cooldown_cycles"]) == H - D
        assert int(r["II_e2e"]) == Q + H

    # A4 W=16 check
    a4 = load_csv("d3_a4_w16_mfe.csv")
    a4_idx = {(r["seed"], float(r["p"]), int(r["W"])): r for r in a4}
    assert float(a4_idx[("82031", 0.1, 16)]["delta_pp"]) == -0.36
    assert float(a4_idx[("82031", 0.1, 16)]["high_pp"]) < 0
    assert int(a4_idx[("943817", 0.1, 8)]["errors"]) == 758
    assert int(a4_idx[("943817", 0.1, 16)]["errors"]) == 722
    assert float(a4_idx[("943817", 0.1, 16)]["delta_pp"]) == -0.36
    assert float(a4_idx[("943817", 0.1, 16)]["high_pp"]) < 0
    assert card["W"] == 8  # Mainline keeps W=8

    # Baselines & TOST check (method - B128)
    bl = load_csv("d3_baselines_updated.csv")
    bl_v = {(r["seed"], float(r["p"]), r["method"]): r for r in bl}
    expected_delta = {
        "Pure-Layered-QBP-T11": 4.32,
        "Pure-Layered-QBP-T14": 3.37,
        "Pure-Layered-QBP-T15": 3.28,
        "BP-qOSD-7": 0.28,
        "BP-qOSD-10": -0.11,
    }
    for m, exp_d in expected_delta.items():
        r = bl_v[("943817", 0.1, m)]
        assert abs(float(r["delta_pp"]) - exp_d) < 1e-6, (m, r["delta_pp"], exp_d)
    assert bl_v[("943817", 0.1, "BP-qOSD-7")]["equivalent_050"] == "False"
    assert bl_v[("943817", 0.1, "BP-qOSD-7")]["equivalent_075"] == "True"
    assert bl_v[("943817", 0.1, "BP-qOSD-10")]["equivalent_050"] == "False"
    assert bl_v[("943817", 0.1, "BP-qOSD-10")]["equivalent_075"] == "True"

    # CDF monotonicity & sustainable CSV
    cdf = load_csv("d3_latency_cdf.csv")
    assert len(cdf) == 16
    for r in cdf:
        vals = [int(r["P50"]), int(r["P90"]), int(r["P99"]), int(r["P99_9"]), int(r["Max"])]
        assert vals == sorted(vals), (r["code"], r["p"], vals)
    sust = load_csv("d3_sustainable.csv")
    assert len(sust) == 128

    relay = (RESULTS_DIR / "d3_relay_bp_check.md").read_text(encoding="utf-8")
    assert "未运行同帧对照" in relay and "2510.21600" in relay

    return {
        "gross_K1_II": card["codes"]["gross"]["II_e2e"],
        "gross_K1_L_worst": card["codes"]["gross"]["L_e2e_worst"],
        "gross_K1_L_avg_p003": card["codes"]["gross"]["L_e2e_avg_p003"],
        "r9_K1_hold": card["codes"]["r9"]["post_trigger_hold"],
        "r13_K1_hold": card["codes"]["r13"]["post_trigger_hold"],
    }


def main() -> None:
    print("[1/4] Checking integrity, git tag, binaries, deliverable SHA-256 & 6 golden traces...")
    info = check_integrity_boundaries_and_golden()
    print(f"      OK: {info['deliverables']} deliverables, {info['golden_traces_verified']} golden traces matched")

    print("[2/4] Independent A1 port/first-touch audit, poisoned-RAM bit-exact replay & 3 negative controls...")
    traces = {c: parse_integer_trace(c) for c in ("gross", "r9", "r13")}
    scheds = json.loads((RESULTS_DIR / "d1_a1_schedule.json").read_text(encoding="utf-8"))
    for c in ("gross", "r9", "r13"):
        p = check_a1_ports(traces[c], scheds[c])
        r = replay_a1_poisoned_ram(traces[c], scheds[c])
        print(
            f"      OK {c}: min_raw={p['min_raw']} min_war={p['min_war']} "
            f"ft={p['first_touch_count']} r1_APP_reads={p['first_round_APP_reads']} "
            f"poisoned_replay={r['frames']}+{r['early']} mismatch=0"
        )
    neg = run_negative_controls(traces["gross"], scheds["gross"])
    assert len(neg) == 3
    print(f"      OK negative controls (3/3 rejected): {', '.join(neg)}")

    print("[3/4] Testing schedule_opt.py CLI (O=20, A1) & optimality witness certificates...")
    cinfo = check_wpd2_cli_and_certs(traces)
    print(
        f"      OK CLI gross O=20: per_iter={cinfo['cli_gross_O20_per_iter']} "
        f"min_raw={cinfo['cli_gross_O20_min_raw']}; gross/r9/r13 gap=0 proved"
    )

    print("[4/4] Cross-checking d4 card, A3 CDF/queue, A4 W=16, A6/N2/N4 TOST & Relay-BP boundary...")
    ginfo = check_wpd3_stats_and_card()
    print(
        f"      OK Gross K=1 II={ginfo['gross_K1_II']} L_worst={ginfo['gross_K1_L_worst']} "
        f"L_avg(p=0.03)={ginfo['gross_K1_L_avg_p003']:.2f}; R9/R13 hold={ginfo['r9_K1_hold']}/{ginfo['r13_K1_hold']}"
    )
    print("TASK-002D BLACK-BOX ACCEPTANCE: PASS (Final Pre-RTL Software Freeze Locked)")


if __name__ == "__main__":
    main()
