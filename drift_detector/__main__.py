# python -m drift_detector --scenario mean_shift
import argparse
import time

from .detector import DriftDetector
from .sinks import AlertStore
from .sources import SCENARIOS, kafka_stream, simulated_stream

ap = argparse.ArgumentParser()
ap.add_argument("--source", choices=["simulated", "kafka"], default="simulated")
ap.add_argument("--scenario", choices=SCENARIOS, default="mean_shift")
ap.add_argument("--events", type=int, default=20000)
ap.add_argument("--drift-at", type=int, default=10000)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--topic", default="trips")
ap.add_argument("--bootstrap", default="localhost:9092")
args = ap.parse_args()

if args.source == "kafka":
    stream, run_id = kafka_stream(args.topic, args.bootstrap), "kafka-" + args.topic
else:
    stream = simulated_stream(args.events, args.drift_at, args.scenario, args.seed)
    run_id = f"sim-{args.scenario}-{args.seed}"

det, store = DriftDetector(), AlertStore()
t0, n = time.perf_counter(), 0
try:
    for ev in stream:
        n += 1
        for a in det.process(ev):
            store.write(run_id, a)
            print(f"[{a.severity.upper():8}] event {a.event_index:>6}  {a.feature:<14} {a.test:<22} {a.detail}")
except KeyboardInterrupt:  # ctrl+c to stop the kafka consumer
    pass
finally:
    store.close()

secs = time.perf_counter() - t0
print(f"\n{n:,} events in {secs:.2f}s ({n / secs:,.0f}/s)")
