# drift detector
# first `reference_size` events = baseline. after that every event goes through:
#   schema check -> cusum (numeric cols) -> every 250 events: PSI + KS / chi2 + null rate
# TODO: reference is frozen, won't handle seasonality (weekday vs weekend etc)
from collections import deque
from dataclasses import asdict, dataclass, field

import numpy as np

from . import stats


@dataclass
class DetectorConfig:
    reference_size: int = 2000  # first 2k events = "normal"
    window_size: int = 1000
    check_every: int = 250
    psi_moderate: float = 0.10  # only counts if p-value agrees
    psi_major: float = 0.25
    p_value: float = 0.001
    null_rate_min_change: float = 0.05
    # cusum - tuned on seeds 0-9 and 100-129, see scripts/evaluate.py
    cusum_batch: int = 25
    cusum_k: float = 0.75  # was 0.25 then 0.5, both false alarmed
    cusum_h: float = 10.0
    cooldown_events: int = 1000  # otherwise one incident = 40 alerts


@dataclass
class Alert:
    event_index: int
    feature: str
    test: str
    severity: str  # warning / critical
    value: float
    detail: str = ""

    def to_dict(self):
        return asdict(self)


@dataclass
class _FeatureState:
    kind: str  # numeric / categorical
    reference: list = field(default_factory=list)
    ref_nulls: int = 0
    window: deque = None
    window_nulls: deque = None
    cusum: stats.Cusum = None


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


class DriftDetector:
    def __init__(self, config=None):
        self.config = config or DetectorConfig()
        self.n = 0
        self.schema = None
        self.features = {}
        self._last_alert = {}

    # ---------- public API ----------

    def process(self, event):
        self.n += 1
        alerts = []
        if self.n <= self.config.reference_size:
            self._add_to_reference(event)
            if self.n == self.config.reference_size:
                self._freeze_reference()
            return alerts

        alerts += self._check_schema(event)
        for name, state in self.features.items():
            value = event.get(name)
            is_null = value is None
            state.window_nulls.append(1 if is_null else 0)
            if is_null:
                continue
            if state.kind == "numeric":
                if not _is_number(value):
                    continue  # wrong type: already reported by the schema check, keep stats clean
                direction = state.cusum.update(value)
                if direction:
                    alerts += self._emit(name, "cusum", "warning", 1.0, f"mean {direction}")
            state.window.append(value)

        window_full = len(next(iter(self.features.values())).window_nulls) >= self.config.window_size
        if window_full and self.n % self.config.check_every == 0:
            alerts += self._window_tests()
        return alerts

    # ---------- reference ----------

    def _add_to_reference(self, event):
        if self.schema is None:
            self.schema = {k: type(v).__name__ for k, v in event.items() if v is not None}
            for k, v in event.items():
                kind = "numeric" if _is_number(v) else "categorical"
                self.features[k] = _FeatureState(kind=kind)
        for name, state in self.features.items():
            value = event.get(name)
            if value is None:
                state.ref_nulls += 1
            else:
                state.reference.append(value)

    def _freeze_reference(self):
        size = self.config.window_size
        for state in self.features.values():
            state.window = deque(maxlen=size)
            state.window_nulls = deque(maxlen=size)
            if state.kind == "numeric":
                ref = np.asarray(state.reference, dtype=float)
                state.cusum = stats.Cusum(ref.mean(), ref.std(), self.config.cusum_k,
                                          self.config.cusum_h, self.config.cusum_batch)

    # ---------- checks ----------

    def _check_schema(self, event):
        alerts = []
        expected = set(self.schema)
        present = {k for k, v in event.items() if v is not None}
        for missing in expected - set(event):
            alerts += self._emit(missing, "schema_missing_field", "critical", 1.0,
                                 "field no longer sent")
        for extra in set(event) - expected:
            alerts += self._emit(extra, "schema_new_field", "warning", 1.0,
                                 "field not in reference schema")
        for name in present & expected:
            actual = type(event[name]).__name__
            if actual != self.schema[name] and {actual, self.schema[name]} != {"int", "float"}:
                alerts += self._emit(name, "schema_type_change", "critical", 1.0,
                                     f"{self.schema[name]} -> {actual}")
        return alerts

    def _window_tests(self):
        cfg = self.config
        alerts = []
        for name, state in self.features.items():
            current = list(state.window)
            if len(current) >= 50:
                if state.kind == "numeric":
                    psi = stats.psi_numeric(state.reference, current)
                    p = stats.ks_pvalue(state.reference, current)
                    test = "psi_ks"
                else:
                    psi = stats.psi_categorical(state.reference, current)
                    p = stats.chi_square_pvalue(state.reference, current)
                    test = "psi_chi2"
                if psi >= cfg.psi_major:
                    alerts += self._emit(name, test, "critical", psi, f"PSI={psi:.3f}, p={p:.2g}")
                elif psi >= cfg.psi_moderate and p < cfg.p_value:
                    alerts += self._emit(name, test, "warning", psi, f"PSI={psi:.3f}, p={p:.2g}")

            ref_n = len(state.reference) + state.ref_nulls
            cur_n = len(state.window_nulls)
            cur_nulls = sum(state.window_nulls)
            change = cur_nulls / cur_n - state.ref_nulls / ref_n
            if abs(change) >= cfg.null_rate_min_change:
                p = stats.null_rate_pvalue(state.ref_nulls, ref_n, cur_nulls, cur_n)
                if p < cfg.p_value:
                    alerts += self._emit(name, "null_rate", "critical" if abs(change) >= 0.2 else "warning",
                                         change, f"null rate changed by {change:+.1%}")
        return alerts

    def _emit(self, feature, test, severity, value, detail):
        key = (feature, test)
        last = self._last_alert.get(key)
        if last is not None and self.n - last < self.config.cooldown_events:
            return []
        self._last_alert[key] = self.n
        return [Alert(self.n, feature, test, severity, round(float(value), 4), detail)]
