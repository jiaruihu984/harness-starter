---
name: benchmark-checklist
description: Seven-question empirical vetting checklist for performance numbers (implements @poteto's Explain the Number principle). Prevents reporting fake speedups caused by warm caches, debug builds, wrong output, or unmeasured paths.
---

# Benchmark Checklist (Explain the Number)

Never report, celebrate, or merge a performance claim until all 7 questions are answered from **real runs**.

## The 7 Mandatory Questions
1. **Limiter**: What physically or logically limits this number (CPU, disk I/O, lock contention, network RTT, allocation), and why is it not 2x faster?
2. **Production Parity**: Did BOTH baseline and candidate run with the same production-representative flags, optimizations, and dataset size?
3. **Physical Plausibility**: Does the claimed throughput/latency stay within physical hardware limits (disk bandwidth, memory bandwidth, core count, network RTT)?
4. **Correctness Parity**: Did BOTH runs produce zero errors and byte-/semantically identical valid outputs?
5. **Alternating Reproducibility**: Did you run alternating A/B/A/B trials (mitigating warm cache & thermal drift) and report **run count, median, and min–max range**?
6. **End-to-End Impact**: Does this micro-benchmark actually matter on the critical path a user waits on?
7. **Work Inside Timed Region**: Did the actual work execute *inside* the measured timer (not hoisted out, cached away, lazily deferred, or dead-code eliminated)?

## Verdict Rules
Emit exactly one verdict:
- **`FASTER`** / **`SLOWER`** / **`NO MEASURABLE DIFFERENCE`**: All 7 questions answered with run evidence, run count, median, range, and named limiter.
- **`INCONCLUSIVE`**: Emit this immediately if you cannot name the limiter, either side ran untuned/unfair, outputs differed, or alternating trials were not run.
