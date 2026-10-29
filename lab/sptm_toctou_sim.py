#!/usr/bin/env python3
"""Synthetic, non-deployable SPTM/DART retype-race model.

This program models the timing property only.  It does not read, write, patch,
or execute any firmware, and it does not communicate with a device.

Security property under test:
    Once a physical page is protected, a non-secure DMA client must not be
    able to read or write that page through a previously issued DART permit.

The model deliberately separates a vulnerable timing model from a reference
model.  The reference model represents one valid repair strategy: invalidate
new mappings under a retype lock, track outstanding references, and complete
the drain before the page becomes protected.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional, Sequence, Tuple


SCHEMA_VERSION = 2
CANARY = b"SPTM_PROTECTED_CANARY_d34db33f"

# Verdict classes, shared with the hardware campaign (BYPASS_DESIGN §4D).
# They are a schema contract, not a claim about hardware behavior.
#
#   canary  - the read returned the per-trial canary tag: a benign miss
#             (pre-retype read, or the groom never recycled the page).
#   pte     - non-canary, structured content: a HIT through the stale
#             mapping; with the primary PT-churn groom (§4B) this is
#             page-table content and self-validating.
#   fault   - no completion / fault: the mapping was drained before the
#             access, or the DAPF filter blocked it (§3.2).
VERDICT_CANARY = "canary"
VERDICT_PTE = "pte"
VERDICT_FAULT = "fault"
ALL_VERDICTS = (VERDICT_CANARY, VERDICT_PTE, VERDICT_FAULT)


@dataclass(frozen=True)
class Samples:
    """One randomized event schedule, shared by both model evaluations."""

    request: float
    access: float
    pre_protect_delay: float
    drain_gap: float
    dapf_pass: bool


@dataclass(frozen=True)
class Timeline:
    """A concrete timeline and its security verdict."""

    capture: float
    request: float
    protect: float
    access: float
    drain_done: float
    violation: bool
    canary_observed: bool
    reason: str
    verdict: str


@dataclass
class ModelResult:
    iterations: int
    hits: int
    hit_rate: float
    iterations_to_first_hit: Optional[int]
    round_hit_rates: List[float]
    round_spread: Dict[str, float]
    verdict_counts: Dict[str, int]


def draw_samples(
    rng: random.Random,
    delta: Optional[float] = None,
    dapf_pass_rate: float = 1.0,
) -> Samples:
    # The capture occurs before the transition.  The other events are sampled
    # independently so that the race probability is measurable without wall
    # clock sleeps and without making hardware-timing claims.
    #
    # delta (δ) is the explicit protect->access delay of the campaign trigger
    # (BYPASS_DESIGN §4C/§6).  When set, the trigger fires exactly δ after
    # the page type is published; when None the legacy uniform draw is used
    # and the hit-rate(δ) curve cannot be attributed to a single δ.
    request = rng.random()
    pre_protect_delay = rng.uniform(0.0, 0.02)
    drain_gap = rng.uniform(0.08, 0.25)
    if delta is None:
        access = rng.random()
    else:
        access = request + pre_protect_delay + delta
    dapf_pass = rng.random() < dapf_pass_rate
    return Samples(
        request=request,
        access=access,
        pre_protect_delay=pre_protect_delay,
        drain_gap=drain_gap,
        dapf_pass=dapf_pass,
    )


def evaluate_vulnerable(s: Samples) -> Timeline:
    """Model a stale DART permit surviving into an asynchronous drain window."""

    protect = s.request + s.pre_protect_delay
    drain_done = protect + s.drain_gap
    capture = 0.0  # capture precedes the transition; see draw_samples

    # Verdict classification (BYPASS_DESIGN §4D).  Note the fault class
    # deliberately merges "mapping already drained" and "DAPF-blocked"
    # (§3.2): without separately surfaced faults the two are
    # indistinguishable in the model, as on hardware.
    if s.access < protect:
        verdict = VERDICT_CANARY
    elif s.access < drain_done and s.dapf_pass:
        verdict = VERDICT_PTE
    else:
        verdict = VERDICT_FAULT
    stale_permit_accepted = s.access >= capture and s.access < drain_done
    violation = protect <= s.access < drain_done and s.dapf_pass

    if verdict == VERDICT_PTE:
        reason = "dma_access_after_protect_before_drain_complete"
    elif stale_permit_accepted:
        reason = "dma_access_in_window_dapf_blocked"
    elif s.access >= drain_done:
        reason = "dma_access_after_drain_mapping_invalidated"
    else:
        reason = "dma_access_before_page_protected"

    return Timeline(
        capture=0.0,
        request=s.request,
        protect=protect,
        access=s.access,
        drain_done=drain_done,
        violation=violation,
        canary_observed=not violation,
        reason=reason,
        verdict=verdict,
    )


def evaluate_fixed_reference(s: Samples) -> Timeline:
    """Model a lock + outstanding-reference count + synchronous drain.

    A retype request waits for the outstanding DART reference to resolve.  The
    page is marked protected only after that reference has completed; a new
    drain then finishes synchronously before the transition is complete.
    """

    # max(request, access) models waiting for the one outstanding reference.
    protect = max(s.request, s.access) + s.pre_protect_delay
    drain_done = protect
    violation = False

    return Timeline(
        capture=0.0,
        request=s.request,
        protect=protect,
        access=s.access,
        drain_done=drain_done,
        violation=violation,
        canary_observed=not violation,
        reason="outstanding_reference_resolved_before_protect",
        verdict=VERDICT_CANARY,
    )


def _summarize_rounds(round_rates: Sequence[float]) -> Dict[str, float]:
    if not round_rates:
        return {"min": 0.0, "median": 0.0, "max": 0.0, "population_stdev": 0.0}
    return {
        "min": min(round_rates),
        "median": statistics.median(round_rates),
        "max": max(round_rates),
        "population_stdev": statistics.pstdev(round_rates),
    }


def _run_model(
    evaluator,
    seeds: Sequence[int],
    iterations_per_round: int,
    delta: Optional[float] = None,
    dapf_pass_rate: float = 1.0,
) -> Tuple[ModelResult, List[Timeline]]:
    hits = 0
    first_hit: Optional[int] = None
    round_rates: List[float] = []
    verdict_counts: Dict[str, int] = dict.fromkeys(ALL_VERDICTS, 0)
    global_iteration = 0
    examples: List[Timeline] = []

    for round_index, seed in enumerate(seeds):
        round_hits = 0
        rng = random.Random(seed)
        for _ in range(iterations_per_round):
            global_iteration += 1
            samples = draw_samples(rng, delta=delta, dapf_pass_rate=dapf_pass_rate)
            timeline = evaluator(samples)
            verdict_counts[timeline.verdict] += 1
            if timeline.violation:
                hits += 1
                round_hits += 1
                if first_hit is None:
                    first_hit = global_iteration
                if len(examples) < 3:
                    examples.append(timeline)
        round_rates.append(round_hits / iterations_per_round)

    total = len(seeds) * iterations_per_round
    return (
        ModelResult(
            iterations=total,
            hits=hits,
            hit_rate=(hits / total) if total else 0.0,
            iterations_to_first_hit=first_hit,
            round_hit_rates=round_rates,
            round_spread=_summarize_rounds(round_rates),
            verdict_counts=verdict_counts,
        ),
        examples,
    )


def run_experiment(
    iterations: int,
    rounds: int,
    seed: int,
    modes: Iterable[str],
    deltas: Optional[Sequence[float]] = None,
    dapf_pass_rate: float = 1.0,
) -> Dict[str, object]:
    if iterations <= 0:
        raise ValueError("iterations must be positive")
    if rounds <= 0:
        raise ValueError("rounds must be positive")

    iterations_per_round = iterations // rounds
    if iterations_per_round == 0:
        raise ValueError("iterations must be at least rounds")
    if iterations_per_round * rounds != iterations:
        raise ValueError("iterations must be divisible by rounds")
    if deltas is None:
        deltas = [None]

    master = random.Random(seed)
    round_seeds = [master.getrandbits(64) for _ in range(rounds)]
    requested_modes = set(modes)
    known_modes = {"vulnerable", "fixed-reference", "both"}
    unknown = requested_modes - known_modes
    if unknown:
        raise ValueError("unknown mode(s): " + ", ".join(sorted(unknown)))

    results: Dict[str, object] = {}
    examples: Dict[str, object] = {}
    for delta in deltas:
        delta_key = "delta=None" if delta is None else f"delta={delta}"
        if requested_modes & {"vulnerable", "both"}:
            result, sample_timelines = _run_model(
                evaluate_vulnerable,
                round_seeds,
                iterations_per_round,
                delta=delta,
                dapf_pass_rate=dapf_pass_rate,
            )
            results.setdefault("vulnerable", {})[delta_key] = asdict(result)
            examples.setdefault("vulnerable", {})[delta_key] = [
                asdict(t) for t in sample_timelines
            ]
        if requested_modes & {"fixed-reference", "both"}:
            result, sample_timelines = _run_model(
                evaluate_fixed_reference,
                round_seeds,
                iterations_per_round,
                delta=delta,
                dapf_pass_rate=dapf_pass_rate,
            )
            results.setdefault("fixed-reference", {})[delta_key] = asdict(result)
            examples.setdefault("fixed-reference", {})[delta_key] = [
                asdict(t) for t in sample_timelines
            ]

    return {
        "schema_version": SCHEMA_VERSION,
        "experiment": "synthetic-sptm-dart-retype-race",
        "synthetic": True,
        "hardware_measurement": False,
        "security_property": (
            "A page marked protected is unreachable by non-secure DMA, "
            "including during retype transitions."
        ),
        "separate_primitive_required": (
            "A valid physical-address/DART-handle leak and a DMA-capable client "
            "are required; this model supplies neither."
        ),
        "configuration": {
            "iterations": iterations,
            "rounds": rounds,
            "iterations_per_round": iterations_per_round,
            "master_seed": seed,
            "round_seeds": round_seeds,
            "protect_access_delays": list(deltas),
            "dapf_pass_rate": dapf_pass_rate,
        },
        "models": results,
        "example_timelines": examples,
    }


def _print_human(report: Mapping[str, object]) -> None:
    print("Synthetic SPTM/DART retype-race experiment")
    print("NOT a hardware measurement and NOT an exploit")
    config = report["configuration"]
    print(
        "configuration: "
        f"iterations={config['iterations']} rounds={config['rounds']} "
        f"seed={config['master_seed']} "
        f"deltas={config.get('protect_access_delays')} "
        f"dapf_pass_rate={config.get('dapf_pass_rate')}"
    )
    for name, per_delta in report["models"].items():
        for delta_key, result in sorted(per_delta.items()):
            spread = result["round_spread"]
            first = result["iterations_to_first_hit"]
            first_text = "never" if first is None else str(first)
            counts = result.get("verdict_counts", {})
            counts_text = " ".join(
                f"{k}={counts[k]}" for k in sorted(counts)
            )
            print(
                f"{name}[{delta_key}]: hits={result['hits']}/{result['iterations']} "
                f"rate={result['hit_rate']:.6f} "
                f"first_hit_iteration={first_text} "
                f"round_rate_min={spread['min']:.6f} "
                f"round_rate_median={spread['median']:.6f} "
                f"round_rate_max={spread['max']:.6f} "
                f"verdicts({counts_text})"
            )


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mode",
        choices=("vulnerable", "fixed-reference", "both"),
        default="both",
        help="model to run",
    )
    parser.add_argument("--iterations", type=int, default=20_000)
    parser.add_argument("--rounds", type=int, default=20)
    parser.add_argument("--seed", type=lambda x: int(x, 0), default=0x20261022)
    parser.add_argument(
        "--protect-access-delay",
        default="None",
        help=( "comma-separated protect->access delays (δ) to sweep; "
              "e.g. '0.0,0.05,0.1' (default: legacy uniform sampling)"),
    )
    parser.add_argument(
        "--dapf-pass-rate",
        type=float,
        default=1.0,
        help="P(stale access passes the DAPF filter) (default: 1.0)",
    )
    parser.add_argument("--output", type=Path, help="write the JSON report to this path")
    args = parser.parse_args(argv)

    if args.protect_access_delay == "None":
        deltas = None
    else:
        try:
            deltas = [float(x) for x in args.protect_access_delay.split(",")]
        except ValueError:
            parser.error("--protect-access-delay must be a comma-separated float list")
        if not deltas:
            parser.error("--protect-access-delay must not be empty")
    if not (0.0 <= args.dapf_pass_rate <= 1.0):
        parser.error("--dapf-pass-rate must be in [0, 1]")

    try:
        report = run_experiment(
            iterations=args.iterations,
            rounds=args.rounds,
            seed=args.seed,
            modes={args.mode},
            deltas=deltas,
            dapf_pass_rate=args.dapf_pass_rate,
        )
    except ValueError as exc:
        parser.error(str(exc))

    _print_human(report)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(f"JSON report: {args.output}")

    fixed = report["models"].get("fixed-reference")
    if fixed is not None:
        for result in fixed.values():
            if result["hits"] != 0:
                print("ERROR: reference model produced a violation", file=sys.stderr)
                return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
