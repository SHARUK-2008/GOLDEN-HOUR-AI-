"""30-Case Paired Evidence Benchmark (Item 7 Specification).

Compares 30 IDENTICAL simulated critical crash scenarios three ways:
  1. sequential               — one hospital request at a time
  2. recovery_no_backup       — parallel requests + expiry/recovery, NO warm backup
  3. recovery_with_warm_backup — parallel requests + expiry/recovery + 1 warm backup

Measures: unresolved cases, time to confirmed suitable hospital (median & P90),
and total hospital requests sent. Reports ALL outcomes transparently, including
trade-offs where warm backup sends MORE requests.

ASSUMPTIONS (clearly stated — synthetic simulation, NOT clinical outcomes):
- Each case has 3 fictional suitable hospitals (SIM-A, SIM-B, SIM-C).
- SIM-A silence/timeout probability: 40% (timeout = 45s demo timer).
- SIM-B reply time: uniform 12–42s; limited (cannot accept) probability: 30%.
- SIM-C reply time: uniform 16–44s; accepts unless unavailable (15% probability).
- Mid-trip withdrawal of the confirmed primary hospital: 30% probability.
- Reconfirmation time of an ALREADY-primed warm backup: uniform 8–18s.
- Re-search time when NO warm backup exists after withdrawal: 25s search + reply.
- Horizon cutoff: 120 simulated seconds (cases not confirmed by 120s = unresolved).
- Note: Warm backup is NEVER a reserved bed; it must reconfirm before a human confirms it.
"""

from __future__ import annotations

import json
import random
from pathlib import Path


def pct(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round((p / 100.0) * (len(s) - 1)))))
    return round(s[idx], 1)


def simulate_one_case(seed: int, mode: str, horizon_s: float = 120.0) -> dict:
    rng = random.Random(seed)
    a_silent = rng.random() < 0.40
    a_reply_s = rng.uniform(15, 38)
    b_limited = rng.random() < 0.30
    b_reply_s = rng.uniform(12, 42)
    c_unavail = rng.random() < 0.15
    c_reply_s = rng.uniform(16, 44)
    primary_withdraws = rng.random() < 0.30
    backup_reconfirm_s = rng.uniform(8, 18)
    backup_accepts_standby = rng.random() < 0.80

    requests_sent = 0
    t = 0.0
    confirmed = False

    if mode == "sequential":
        # Tries A, then B, then C strictly one at a time.
        requests_sent += 1
        if a_silent:
            t += 45.0
        else:
            t += a_reply_s
            confirmed = True

        if not confirmed:
            requests_sent += 1
            t += b_reply_s
            if not b_limited:
                confirmed = True

        if not confirmed:
            requests_sent += 1
            t += c_reply_s
            if not c_unavail:
                confirmed = True

        if confirmed and primary_withdraws:
            confirmed = False
            requests_sent += 1
            t += 25.0 + c_reply_s
            if not c_unavail:
                confirmed = True

    elif mode == "recovery_no_backup":
        # Parallel requests to A, B, C; on withdrawal, searches again from scratch.
        requests_sent += 3
        replies = []
        if not a_silent:
            replies.append(("A", a_reply_s))
        if not b_limited:
            replies.append(("B", b_reply_s))
        if not c_unavail:
            replies.append(("C", c_reply_s))
        replies.sort(key=lambda x: x[1])
        if replies:
            primary_id, t = replies[0]
            confirmed = True
            if primary_withdraws:
                confirmed = False
                # No warm backup: fresh search + new request round
                alts = [x for x in replies[1:] if x[0] != primary_id]
                requests_sent += max(1, len(alts))
                t += 25.0 + (rng.uniform(15, 38) if alts else 45.0)
                if alts:
                    confirmed = True

    else:
        # recovery_with_warm_backup: parallel + 1 standby request after confirm.
        requests_sent += 3
        replies = []
        if not a_silent:
            replies.append(("A", a_reply_s))
        if not b_limited:
            replies.append(("B", b_reply_s))
        if not c_unavail:
            replies.append(("C", c_reply_s))
        replies.sort(key=lambda x: x[1])
        if replies:
            primary_id, t = replies[0]
            confirmed = True
            alts = [x for x in replies[1:] if x[0] != primary_id]
            has_warm_backup = False
            if alts:
                requests_sent += 1  # Warm backup standby request (adds request cost!)
                has_warm_backup = backup_accepts_standby
            if primary_withdraws:
                confirmed = False
                if has_warm_backup:
                    requests_sent += 1  # Reconfirm request (NEVER auto-switches!)
                    t += backup_reconfirm_s
                    confirmed = True
                elif alts:
                    requests_sent += 1
                    t += 25.0 + rng.uniform(15, 38)
                    confirmed = True

    resolved = confirmed and (t <= horizon_s)
    return {
        "confirmed_time_s": round(min(t, horizon_s), 1),
        "resolved": resolved,
        "requests_sent": requests_sent,
    }


def run(n_cases: int = 30, master_seed: int = 20261230) -> dict:
    master = random.Random(master_seed)
    case_seeds = [master.randint(0, 10**9) for _ in range(n_cases)]

    results = {}
    for mode in ("sequential", "recovery_no_backup", "recovery_with_warm_backup"):
        rows = [simulate_one_case(s, mode) for s in case_seeds]
        times = [r["confirmed_time_s"] for r in rows]
        results[mode] = {
            "n_cases": n_cases,
            "unresolved_cases": sum(1 for r in rows if not r["resolved"]),
            "unresolved_pct": round(100.0 * sum(1 for r in rows if not r["resolved"]) / n_cases, 1),
            "time_to_confirmed_median_s": pct(times, 50),
            "time_to_confirmed_p90_s": pct(times, 90),
            "total_requests_sent": sum(r["requests_sent"] for r in rows),
            "avg_requests_per_case": round(sum(r["requests_sent"] for r in rows) / n_cases, 2),
        }

    return {
        "label": "SYNTHETIC SIMULATION ONLY (30 identical seeded cases) — NOT clinical outcomes",
        "assumptions": [
            "3 fictional hospitals (SIM-A, SIM-B, SIM-C); horizon = 120s",
            "SIM-A silent: 40% | SIM-B limited: 30% | SIM-C unavailable: 15%",
            "Mid-trip withdrawal of confirmed primary: 30%",
            "Warm backup accepts standby: 80% | reconfirm time: 8–18s | no-backup re-search: +25s + reply",
            "Warm backup is NOT a reserved bed; every destination change requires human confirmation.",
        ],
        "seed": master_seed,
        "results": results,
    }


if __name__ == "__main__":
    data = run(30)
    print(json.dumps(data, indent=2))
    out_path = Path(__file__).resolve().parent / "benchmark_results.json"
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
