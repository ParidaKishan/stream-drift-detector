# pushes the fake trip events into kafka so the detector can read them live
#   docker compose up -d
#   pip install -r requirements-kafka.txt
#   python scripts/produce_to_kafka.py --scenario category_shift
#   python -m drift_detector --source kafka --topic trips     (other terminal)
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from kafka import KafkaProducer  # noqa: E402

from drift_detector.sources import SCENARIOS, simulated_stream  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--scenario", choices=SCENARIOS, default="mean_shift")
ap.add_argument("--events", type=int, default=20000)
ap.add_argument("--drift-at", type=int, default=10000)
ap.add_argument("--rate", type=int, default=2000)  # events per second (roughly)
ap.add_argument("--topic", default="trips")
ap.add_argument("--bootstrap", default="localhost:9092")
args = ap.parse_args()

prod = KafkaProducer(bootstrap_servers=args.bootstrap, value_serializer=lambda v: json.dumps(v).encode())
for i, ev in enumerate(simulated_stream(args.events, args.drift_at, args.scenario)):
    prod.send(args.topic, ev)
    if i % args.rate == 0:
        time.sleep(1)
prod.flush()
print("sent", args.events, "events to", args.topic)
