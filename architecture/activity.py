"""Bulk traffic and ring clock enables. No capacitance or power assumptions."""

from schedule import *


def activity():
    rows = []
    for style, name in [("serial", "baseline_ports"), ("stream", "ports")]:
        traces = list(csv.DictReader((OUT / (name + ".csv")).open()))
        for c, v in CODES.items():
            s = Schedule(v["n"], Config(style=style))
            words = {row["name"]: row["width"] for row in s.memory()}
            vol = 0
            for row in traces:
                if row["code"] != c:
                    continue
                bank = row["name"]
                copies = 1 if bank == "tails" else 2
                vol += int(row["requests_axis"]) * words[bank] * copies
            rows.append(
                dict(
                    code=c,
                    style=style,
                    traffic_bits=vol,
                    ring_bit_enables=16 * 13 * s.n * s.n * (1 if s.depth else 2),
                    peak_Gbus_per_axis=s.k * words["G"],
                    peak_riskbus_per_axis=s.m * words["rho"],
                    peak_listbus_per_axis=(s.k + int(s.list_slots > 1)) * words["list"],
                    delay_bits=13 * s.metrics()["delayRW"],
                )
            )
    dump(OUT / "activity.csv", rows)


if __name__ == "__main__":
    activity()
