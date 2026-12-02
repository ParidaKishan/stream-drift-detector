# runs every scenario on 30 seeds and writes results/evaluation.md + a boxplot
# seeds 1000-1029 were NOT used while tuning (tuned on 0-9 and 100-129)
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from drift_detector import DriftDetector  # noqa: E402
from drift_detector.sources import simulated_stream  # noqa: E402

N, DRIFT_AT = 20000, 10000
SEEDS = range(1000, 1030)
# the column each scenario messes with
TARGET = {"mean_shift": "trip_minutes", "variance_shift": "trip_minutes",
          "category_shift": "start_zone", "null_spike": "temperature_c",
          "schema_change": "distance_km"}
OUT = ROOT / "results"


def alerts_for(scenario, seed):
    det = DriftDetector()
    out = []
    for ev in simulated_stream(N, DRIFT_AT, scenario, seed):
        out += det.process(ev)
    return out


OUT.mkdir(exist_ok=True)
t0 = time.perf_counter()
table, delays = [], {}
for sc in ["none", *TARGET]:
    fa, d, first = 0, [], []
    for seed in SEEDS:
        al = alerts_for(sc, seed)
        # anything before the drift starts is a false alarm (or anything at all for "none")
        fa += sum(1 for a in al if sc == "none" or a.event_index <= DRIFT_AT)
        if sc == "none":
            continue
        hits = [a for a in al if a.event_index > DRIFT_AT and a.feature == TARGET[sc]]
        if hits:
            d.append(hits[0].event_index - DRIFT_AT)
            first.append(hits[0].test)
    delays[sc] = d
    if sc == "none":
        table.append((sc, "-", "-", "-", "-", fa))
    else:
        most_common = max(set(first), key=first.count) if first else "-"
        table.append((sc, f"{len(d)}/{len(SEEDS)}", f"{statistics.median(d):,.0f}" if d else "-",
                      f"{max(d):,}" if d else "-", most_common, fa))
secs = time.perf_counter() - t0
rate = len(SEEDS) * N * (len(TARGET) + 1) / secs

md = [f"# evaluation\n\n{len(SEEDS)} seeds per scenario (not used for tuning), {N:,} events each, "
      f"drift starts at {DRIFT_AT:,}. ~{rate:,.0f} events/s.\n",
      "| scenario | detected | median delay | worst delay | first test to fire | false alarms |",
      "|---|---|---|---|---|---|"]
md += ["| " + " | ".join(str(x) for x in row) + " |" for row in table]
(OUT / "evaluation.md").write_text("\n".join(md) + "\n")
print("\n".join(md))

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
except ImportError:
    sys.exit()
names = [s for s in TARGET if delays[s]]
fig, ax = plt.subplots(figsize=(8, 4))
ax.boxplot([delays[s] for s in names])
ax.set_xticks(range(1, len(names) + 1), names)
ax.set_ylabel("events until first alert")
ax.set_title("detection delay")
fig.tight_layout()
fig.savefig(OUT / "detection_delay.png", dpi=120)
