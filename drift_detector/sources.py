# fake bluebikes-ish trip events. from drift_at onwards the scenario kicks in
# fields: trip_minutes, distance_km, rider_type, start_zone, temperature_c (sometimes null)
import json

import numpy as np

ZONES = ["downtown", "campus", "waterfront", "suburbs", "airport"]
ZONE_P = [0.35, 0.25, 0.2, 0.15, 0.05]

SCENARIOS = ["none", "mean_shift", "variance_shift", "category_shift", "null_spike", "schema_change"]


def simulated_stream(n_events=20000, drift_at=10000, scenario="none", seed=0):
    if scenario not in SCENARIOS:
        raise ValueError("unknown scenario: " + scenario)
    rng = np.random.default_rng(seed)
    for i in range(n_events):
        drifted = i >= drift_at
        distance = float(rng.gamma(2.0, 1.2))
        minutes = float(distance * 4.0 + rng.normal(6, 2.5))
        if drifted and scenario == "mean_shift":
            minutes += 4.0  # road closure, every trip slower
        if drifted and scenario == "variance_shift":
            minutes += float(rng.normal(0, 8))  # gps bug, way noisier
        rider = "member" if rng.random() < 0.7 else "casual"
        zone_p = [0.15, 0.2, 0.2, 0.15, 0.3] if drifted and scenario == "category_shift" else ZONE_P
        zone = str(rng.choice(ZONES, p=zone_p))  # new airport station -> mix changes
        null_p = 0.35 if drifted and scenario == "null_spike" else 0.02
        temp = None if rng.random() < null_p else float(rng.normal(12, 6))
        event = {
            "trip_minutes": round(minutes, 2),
            "distance_km": round(distance, 3),
            "rider_type": rider,
            "start_zone": zone,
            "temperature_c": None if temp is None else round(temp, 1),
        }
        if drifted and scenario == "schema_change":
            # upstream app update: distance becomes a string + a new field shows up
            event["distance_km"] = str(event["distance_km"])
            event["app_version"] = "4.2"
        yield event


# NOTE: haven't run this against a real cluster, only the docker-compose redpanda
def kafka_stream(topic, bootstrap_servers="localhost:9092"):
    from kafka import KafkaConsumer
    consumer = KafkaConsumer(
        topic,
        bootstrap_servers=bootstrap_servers,
        value_deserializer=lambda b: json.loads(b.decode("utf-8")),
        auto_offset_reset="earliest",
    )
    for message in consumer:
        yield message.value
