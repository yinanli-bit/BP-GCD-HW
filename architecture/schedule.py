"""Clocked, data-independent postprocessor schedule. Half-open intervals."""

from dataclasses import dataclass, asdict
from math import ceil
from collections import Counter, defaultdict
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results"
CODES = json.loads((ROOT / "codes/certificates.json").read_text())


def lg(n):
    return (n - 1).bit_length()


def align(n, a):
    return ceil(n / a) * a


def dump(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys(), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


@dataclass(frozen=True)
class Config:
    k: int = 4
    p: int = 16
    score: int = 16
    style: str = "serial"
    arm: str = "C64"
    bits: int = 12
    chunk: int = 16
    ingress: int = 4
    margin: int = 8


class Schedule:
    def __init__(self, n, cfg):
        self.cfg = cfg
        self.n = n
        self.r = r = (n - 1) // 2
        self.f = f = n - r
        self.q = q = 4 if cfg.arm == "Cshort" else 8
        self.m = m = 8 if cfg.arm == "C8" else 16
        self.u = u = 96 if cfg.arm == "CP96" else 64
        self.join = join = not cfg.arm.startswith("CP")
        self.k = k = cfg.k
        self.p = p = cfg.p
        self.s = s = cfg.score
        assert cfg.style in ("serial", "wave", "pipe", "fifo", "stream") and k in (1, 2, 4, 8)
        assert p in (4, 8, 16) and s in (4, 8, 16) and s <= 2 * q
        self.waves = 8 // k
        self.C = C = ceil(n / cfg.chunk)
        self.I = ceil(n / cfg.ingress)
        # Last marginal word -> 2 registered distribution levels -> SRAM
        self.load = self.I + cfg.margin + 2
        # T0 and risk run concurrently. Fold the 16-way bitonic sort over 10 steps.
        self.front = self.load + max(3 + r + 2, f + 4 + 10 if m == 16 else 0) + 2
        # F/G response + 2 route registers + key insertion through 12 cells.
        self.stream = cfg.style == "stream"
        self.B = (n if self.stream else f) + 4 + 12
        self.D = 12 + 3 + n + 3 + 12
        self.batch = 4 + 24 + lg(max(1, p // q)) + 1
        self.J = (12 + 1 + 3 + 8 + 6 if join else 0) + (u // p) * self.batch
        # 1 synchronous read, 2 distribution, 4 XOR, 1 accumulator/pack, 1 fence
        self.E = n + 9
        self.T = self.B + self.D + self.J + self.E
        if cfg.style not in ("serial", "wave"):
            self.T = max(self.B + 12, self.D, self.J, self.E)
        self.anchor = lg(8 * q) + 1
        # read raw[0], raw[1], raw[anchor]. One batch handles the two special pairs.
        self.pre = 3 * C + 3
        self.batches = 16 * q // s
        self.pw = C * self.batches + 3 + lg(cfg.chunk) + 1 + lg(s) + 1
        self.output = C + 3
        self.W = self.anchor + self.pre + self.pw + self.output
        self.tail = self.front + (self.waves - 1) * self.T + self.B + self.D + self.J + self.E
        self.lat = self.tail + self.W
        self.ii = self.lat if cfg.style == "serial" else max(self.waves * self.T, self.front, self.W)
        self.lag = self.D - 15 + self.J  # between D coordinate 0 and E request 0
        # Equal-offset read/write sweeps: only same-address reuse must follow the read.
        self.depth = self.lag // self.T + 1 if cfg.style in ("fifo", "stream") else 0
        self.slots = ceil(self.tail / self.ii)
        self.list_slots = ceil((self.lat - (self.front + self.B + self.D + self.J)) / self.ii)

    def starts(self, w):
        b = self.front + w * self.T
        return b, b + self.B, b + self.B + self.D, b + self.B + self.D + self.J

    def timeline(self):
        rows = []

        def add(w, name, l, h):
            rows.append(dict(wave=w, stage=name, start=l, stop=h, cycles=h - l))

        add("-", "input", 0, self.I)
        add("-", "marginal+fanout", self.I, self.load)
        add("-", "T0||risk", self.load, self.front)
        for w in range(self.waves):
            for t, d, name in zip(
                self.starts(w),
                (self.B, self.D, self.J, self.E),
                ("project+S", "fetch+D", "local", "expand+loss"),
            ):
                add(w, name, t, t + d)
        t = self.tail
        for d, name in zip(
            (self.anchor, self.pre, self.pw, self.output), ("anchor", "preload", "PW", "out")
        ):
            add("-", name, t, t + d)
            t += d
        return rows

    def memory(self):
        """Logical allocation incl. address padding, excluding technology mapping."""
        n, r, f, m, q, k = self.n, self.r, self.f, self.m, self.q, self.k
        b, w, i = self.cfg.bits, self.cfg.chunk, lg(n)
        a = self.slots
        rows = []

        def bank(name, num, depth, width, ports, kind):
            rows.append(
                dict(
                    name=name,
                    banks=num,
                    depth=depth,
                    width=width,
                    ports=ports,
                    type=kind,
                    bits=num * width * depth,
                )
            )

        bank("G", 2 * m, f, align(r, 16), "1R", "ROM")
        if self.stream:
            bank("mask", 2 * m, 1, n, "1R", "ROM")
            bank("maskReg", 2 * k, 1, n, "rotate", "FF")
        if not self.stream or m == 16:
            bank(
                "F",
                2 * m,
                f,
                i,
                "2R" if not self.stream and m == 16 and self.cfg.style != "serial" else "1R",
                "ROM",
            )
        bank("T0", 2, r, align(r, 16), "1R", "ROM")
        bank("tails", 1, self.u // self.p, (9 if self.join else 12) * self.p, "1R", "ROM")
        # B reads one arbitrary rho per active bank, F risk reads every bank.
        # Frame slots are physical banks. D/E share a separate TDP streaming copy.
        if not self.stream or m == 16:
            bank("rho", m * (1 if self.stream else a), self.I, b * self.cfg.ingress, "2R or 1W", "RAM")
        if self.stream and k < 4:
            bank("rhoB", 2 * a, self.I, b * self.cfg.ingress, "1R or 1W", "RAM")
        bank("rhoDE", 2 * a, self.I, b * self.cfg.ingress, "2R or 1W", "RAM")
        bank("hard", 2 * a, 1, n, "taps", "FF")
        bank("v", 2 * a, 1, n, "taps", "FF")
        bank("syndrome", 2, 1, r, "taps", "FF")
        bank("dispatch", 2 * a, 8, lg(m), "taps", "FF")
        bank("list", 2 * k * self.list_slots, self.waves * self.C, q * w, "1R or 1W", "RAM")
        bank("special", 6, self.C, w, "1R or 1W", "RAM")
        bank("loss", 2 * self.list_slots, 8 * q, b + lg(n), "taps", "FF")
        if self.depth:
            bank("delay", 2 * k, self.depth * n, 13, "1R+1W", "RAM")
        rings = {"serial": 1, "wave": 1, "pipe": 3, "fifo": 1, "stream": 1}[self.cfg.style]
        bank("columns", 2 * k * rings, 13, n, "rotate", "FF")
        # B accumulators, v copies, and two-level registered selection of M ROM outputs.
        bank("projection", 2 * k, 2, n, "taps", "FF")
        bank("route", 2 * k, ceil(m / 4) + 1, n + i + b, "taps", "FF")
        bank("Sbuffer", 2 * k, 12, b + 2 * i, "taps", "FF")
        bank("steerMask", 2 * k, 1, 12 * 12 + 12, "taps", "FF")
        bank("SD", 2 * k, 12, 2 * (b + i) + lg(f) + 13, "cells", "FF")
        bank(
            "local", 2 * k, 1, 24 * b + 144 + 12 + self.p * (24 + b + 5) + q * (12 + b + 5), "taps", "FF"
        )
        if self.join:
            bank("table", 2 * k, 8, b + 3 + 4, "taps", "FF")
        if m == 16:
            bank("risk", 2, m, b + lg(f) + lg(m), "taps", "FF")
        bank("expand", 2 * k * q, 1, 12 + w + b + lg(n) + 14, "taps", "FF")
        bank("score", self.s, 1, lg(n + 1) + lg(16 * q) + 3 * w, "taps", "FF")
        return rows

    def metrics(self):
        q, n, r, k, m, p = self.q, self.n, self.r, self.k, self.m, self.p
        mem = Counter()
        for row in self.memory():
            mem[row["type"]] += row["bits"]
        # Structural proxies, not gate counts. Risk sort uses eight compare-exchanges per axis.
        cmpSD = 2 * k * 24
        cmpJ = 2 * k * (p + (8 if self.join else 0))
        cmpRisk = 2 * (8 + m) if m == 16 else 0
        costcmp = cmpSD + cmpJ + cmpRisk + 2 * (8 * q - 1) + self.s
        adds = (
            2 * k * (p + q + (8 + 3 if self.join else 0))
            + self.s * self.cfg.chunk
            + (2 * m if m == 16 else 0)
        )
        # G accesses, risk and selection are simultaneous by axis.
        greads = 16 * (self.f + 12)
        riskreads = 2 * m * self.f if m == 16 else 0
        listen = 2 * self.C * (3 + self.batches + 1)
        rho = (2 * n * self.waves if self.stream else 16 * self.f) + riskreads + 4 * n * self.waves
        return dict(
            **asdict(self.cfg),
            n=n,
            latency=self.lat,
            II=self.ii,
            front=self.front,
            project=self.B,
            selectD=self.D,
            local=self.J,
            expand=self.E,
            period=self.T,
            end=self.W,
            output=self.output,
            waves=self.waves,
            delay_blocks=self.depth,
            rom=mem["ROM"],
            ram=mem["RAM"],
            ff=mem["FF"],
            total=sum(mem.values()),
            key_cmp=costcmp,
            add_units=adds,
            xor_proj=2 * k * n + 2 * r,
            xor_expand=2 * k * q * 12,
            route_mux=2 * k * n * (m - 1),
            fanout=max(m // 2 + 2, k * q, self.p),
            local_probes=16 * self.u,
            local_cmp=16 * (self.u - q + 32 * self.join),
            full=16 * q,
            Greads=greads,
            Freads=(0 if self.stream else greads) + riskreads,
            rhoReads=rho,
            listReads=listen,
            listWrites=2 * self.waves * k * self.C,
            delayRW=4 * 8 * n if self.depth else 0,
            maskReads=16 if self.stream else 0,
            sort_layers=10 if m == 16 else 0,
            pw_layers=lg(self.cfg.chunk) + lg(self.s),
        )
