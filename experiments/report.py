"""Render deterministic figures and clock/queue statistics from compact results."""

import csv, json, sys, math
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "architecture"))
from schedule import *
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter
from matplotlib.lines import Line2D


def read(name):
    return list(csv.DictReader((OUT / (name + ".csv")).open()))


cfg = Config(**json.loads((ROOT / "architecture/default.json").read_text()))


def stats():
    rows = []
    for c in CODES:
        for style in ("serial", "stream"):
            s = Schedule(CODES[c]["n"], Config(style=style))
            # Pressure experiment vs finite burst. Clock 0 is the first accepted beat.
            for label, gap in [("ready", s.ii), ("burst", s.I)]:
                free = 0
                waits = []
                services = []
                bill = []
                for j in range(24):
                    arrive = j * gap
                    start = max(arrive, free)
                    free = start + s.ii
                    retire = start + s.lat
                    waits.append(start - arrive)
                    services.append(retire - start)
                    bill.append(retire - arrive)
                assert waits[-1] == 23 * max(0, s.ii - gap)
                rows.append(
                    dict(
                        code=c,
                        style=style,
                        traffic=label,
                        frames=24,
                        arrival_gap=gap,
                        interval=s.ii,
                        load=s.I,
                        marginal_drain=s.load - s.I,
                        output=s.output,
                        service_mean=sum(services) / 24,
                        p95=sorted(services)[math.ceil(0.95 * 23)],
                        p99=sorted(services)[math.ceil(0.99 * 23)],
                        sample_max=max(services),
                        bound=s.lat,
                        wait_mean=sum(waits) / 24,
                        wait_max=max(waits),
                        burst_last=max(bill),
                    )
                )
    dump(OUT / "service.csv", rows)
    for c in ("u13", "r9", "u15"):
        s = Schedule(CODES[c]["n"], cfg)
        print(c, s.lat, s.ii)


def plots():
    results = read("final")
    study = read("study")
    path = OUT / "figures"
    path.mkdir(exist_ok=True)
    plt.rcParams.update(
        {
            "font.size": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.titleweight": "bold",
            "axes.labelcolor": "#1f3447",
            "text.color": "#1f3447",
            "axes.edgecolor": "#8092a2",
            "axes.axisbelow": True,
        }
    )
    navy = "#143856"
    teal = "#087f80"
    ochre = "#b65a17"

    def save(fig, name):
        fig.savefig(path / (name + ".png"), dpi=180, bbox_inches="tight", facecolor="white")
        plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(10, 7.6), layout="constrained")
    for i, kind in enumerate("ur"):
        axis = axes[0, i]
        for m, col, symbol in [("CorePW", ochre, "s"), ("Stream", teal, "o")]:
            rows = [
                r for r in results if r["method"] == m and r["code"].startswith(kind) and r["p"] == "0.1"
            ]
            x = [int(r["code"][1:]) for r in rows]
            y = [float(r["LER"]) for r in rows]
            axis.plot(x, y, "-" + symbol, color=col, label=m if m == "CorePW" else "Stream = C64")
            axis.fill_between(
                x,
                [float(r["lo95"]) for r in rows],
                [float(r["hi95"]) for r in rows],
                color=col,
                alpha=0.13,
            )
        axis.set(title=kind.upper() + "  /  p = 0.10", xlabel="Distance", xticks=x)
        axis.yaxis.set_major_formatter(PercentFormatter(xmax=1, decimals=1))
        axis.set_ylim(bottom=0)
        axis.grid(axis="y", alpha=0.24)
        axis.legend(frameon=False)
        axis = axes[1, i]
        for dist, col in [(9, navy), (13, teal)]:
            for m, sty in [("CorePW", "--s"), ("Stream", "-o")]:
                rows = sorted(
                    (r for r in results if r["code"] == kind + str(dist) and r["method"] == m),
                    key=lambda r: float(r["p"]),
                )
                axis.semilogy(
                    [float(r["p"]) for r in rows],
                    [float(r["LER"]) for r in rows],
                    sty,
                    color=col,
                    label=str(dist) + "  " + m,
                    ms=4,
                )
        axis.set(xlabel="Depolarization probability", xticks=[0.07, 0.10, 0.12])
        axis.grid(axis="y", alpha=0.24)
        axis.legend(frameon=False, ncol=2, fontsize=8)
    axes[0, 0].set_ylabel("Full-frame LER   /   Wilson 95%")
    axes[1, 0].set_ylabel("Full-frame LER   /   logarithmic")
    fig.suptitle(
        "Independent verification   •   20,000 frames per point", fontsize=14, fontweight="bold"
    )
    save(fig, "ler")
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), layout="constrained")
    palette = {"serial": navy, "wave": "#819eb0", "pipe": "#765697", "fifo": ochre, "stream": teal}
    for axis, c in zip(axes, ["u13", "u15"]):
        for st, color in palette.items():
            rows = [r for r in study if r["code"] == c and r["style"] == st]
            vals = [(int(r["total"]) / 1e6, int(r["II"]), int(r["latency"])) for r in rows]
            axis.scatter(
                [v[0] for v in vals],
                [v[1] for v in vals],
                s=[v[2] / (32 if st == "pipe" else 100) for v in vals],
                color=color,
                marker="+" if st == "pipe" else "o",
                label=st,
                alpha=0.8,
            )
        s = Schedule(CODES[c]["n"], cfg)
        axis.scatter(
            [s.metrics()["total"] / 1e6], [s.ii], s=170, facecolors="none", edgecolors=teal, lw=2
        )
        axis.set(title=c.upper(), xlabel="ROM + RAM + register payload  (Mbit)", yscale="log")
        axis.grid(alpha=0.2)
    axes[0].set_ylabel("Initiation interval  (cycles)")
    axes[0].legend(frameon=False, ncol=2, fontsize=8)
    fig.suptitle(
        "Hardware schedules   •   ring marks default, crosses identify register pipelines", fontsize=13
    )
    save(fig, "cost")
    fig, axes = plt.subplots(2, 1, figsize=(10, 6.4), layout="constrained")
    cols = ["#59798b", "#7762a7", "#087f80", "#bd641e", "#329fba", "#17354e"]
    x = ["R5", "R9", "U9", "R13", "R15", "U13", "U15"]
    ss = [Schedule(CODES[c.lower()]["n"], cfg) for c in x]
    for color, key, title in zip(
        cols,
        ["front", "B", "D", "J", "E", "W"],
        ["Front", "Project + S", "Fetch + D", "Local", "Expand + loss", "PW + out"],
    ):
        axes[0].plot(x, [getattr(s, key) for s in ss], "-o", ms=4, color=color, label=title)
    axes[0].set(
        ylabel="Cycles / invocation", title="Critical work shifts from local scoring to the D scan"
    )
    axes[0].legend(ncol=3, frameon=False, fontsize=9)
    axes[0].grid(axis="y", alpha=0.25)
    s = ss[-2]
    labels = ["Front", "Project + S", "Fetch + D", "Local", "Expand + loss", "PW + out"]
    for j in range(3):
        for y, t in enumerate((0, *s.starts(0), s.tail)):
            duration = (s.front, s.B, s.D, s.J, s.E, s.W)[y]
            for wave in range(2 if y in range(1, 5) else 1):
                left = t + j * s.ii + wave * s.T
                axes[1].barh(
                    y,
                    duration,
                    left=left,
                    height=0.65,
                    color=cols[y],
                    alpha=[1, 0.65, 0.42][j],
                    edgecolor="white",
                )
                axes[1].text(
                    left + duration / 2,
                    y,
                    str(j) + ("ab"[wave] if y in range(1, 5) else ""),
                    ha="center",
                    va="center",
                    color="white" if j < 2 else navy,
                    fontsize=8,
                )
    axes[1].set(
        yticks=range(6),
        yticklabels=labels,
        xlabel="Clock cycle",
        title="U13   /   three frames, two waves each   •   II = 686",
    )
    axes[1].invert_yaxis()
    axes[1].grid(axis="x", alpha=0.2)
    save(fig, "pipeline")


if __name__ == "__main__":
    stats()
    plots()
