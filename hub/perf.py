"""§14.6 performance targets and measurements for Fron Hub. GTK-free.

The only target measurable without COSMIC and without hardware is the local
documentation search (R14-6-004). The remaining targets (cold/warm start, RAM
PSS, idle CPU) require a running COSMIC session and are verified on the target
machine. This module records the targets and exposes the search measurement.
"""

import time


TARGETS = {
    "cold_start_ms": 1000,
    "warm_start_ms": 500,
    "ram_pss_mb": 100,
    "doc_search_ms": 100,
}


def search_latency(index, query, runs=20):
    """Measure median and max latency of one local-doc search in milliseconds."""
    samples = []
    for _ in range(runs):
        start = time.perf_counter()
        index.search(query, limit=4)
        samples.append(time.perf_counter() - start)
    samples.sort()
    return {
        "query": query,
        "runs": runs,
        "median_ms": round(samples[len(samples) // 2] * 1000, 3),
        "max_ms": round(samples[-1] * 1000, 3),
    }


def meets_doc_search(measurement, ceiling_ms=None):
    """True when the measured median is within the §14.6 target (100 ms)."""
    ceiling = TARGETS["doc_search_ms"] if ceiling_ms is None else ceiling_ms
    return measurement["median_ms"] <= ceiling


def offline_first(config):
    """§14.6: the default assistant mode must work without the network."""
    return config.get("mode", "disabled") == "disabled"


def no_daemon(pkgbuild_text):
    """§14.6: the package must not ship a persistent background daemon."""
    return ".service" not in pkgbuild_text