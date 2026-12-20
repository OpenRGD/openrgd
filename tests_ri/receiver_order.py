"""Replay the three-record Chronograf review against RI's fixture port.

Default to strict order. The explicit snapshot option records the exact
discrepancies in frozen RI #22. Neither mode admits a stream.
"""
import argparse
from dataclasses import replace
from itertools import product
import os

import test_live_continuity as ri


def observe(first_source, third_source, third_marker, accepted, offset):
    owner, reader, channel, _ = ri.lab()
    checks = ri.ContinuityTests()
    try:
        one = ri.reserve(owner, 1).ticket
        checks.assertTrue(owner.advance(105))
        two, three = ri.reserve(owner, 2).ticket, ri.reserve(owner, 3).ticket
        checks.assertTrue(owner.advance(200))
        a1, b1 = ri.halves(1)
        a2, b2 = ri.halves(2)
        a3, b3 = ri.halves(3)
        if first_source:
            checks.assertEqual(owner.submit_source(one, replace(a1, ack_status=0)), "PENDING")
        if third_source:
            checks.assertEqual(owner.submit_source(three, a3), "PENDING")
        checks.assertEqual(owner.submit_receiver(one, b1, accepted_ns=150), "PENDING")
        if third_marker:
            checks.assertEqual(owner.submit_receiver(three, b3, accepted_ns=180), "PENDING")
        checks.assertEqual(owner.submit_source(two, a2), "PENDING")
        checks.assertTrue(owner.advance(ri.START + ri.DEFAULT_ASSOCIATION_NS + offset))
        reply = owner.submit_receiver(two, b2, accepted_ns=accepted)
        result = reader.take(channel)
        checks.conservation(owner)
        checks.assertEqual(owner.stats().association_expired, int(offset >= 0))
        if result.status == "DELIVERED":
            checks.assertIs(result.transfer.ticket, two)
            checks.assertEqual(result.transfer.receiver_acceptance_ns, accepted)
            checks.assertEqual(result.pair.original, a2.body)
            checks.assertEqual(result.pair.normalized, b2.normalized)
            checks.assertFalse(result.grants_authority or result.clock_qualified
                               or result.decision_eligible or result.actuation_enabled)
        else:
            checks.no_bytes(result, result.status)
        return reply, result.status, owner.stats().terminal_reason
    finally:
        owner.close()


def review(snapshot):
    lost = ("STREAM_LOST", "STREAM_LOST", "RECEIVER_ORDER_REGRESSION")
    waiting = ("PENDING", "NO_SAMPLE", "NONE")
    released = ("ENQUEUED", "DELIVERED", "NONE")
    regression = set()
    flags = (False, True)
    for case in product(flags, flags, flags, (140, 150, 160), (-1, 0, 1)):
        first, third, marker, tick, offset = case
        actual = observe(*case)
        expected = lost if tick < 150 else (waiting if offset < 0 else released)
        if actual == expected:
            continue
        if expected != lost or actual != released:
            raise SystemExit(f"Unexpected receiver outcome {case} {actual} expected {expected}")
        regression.add(case)
        print(f"CHANGE first_source={first} third_source={third} third_marker={marker} "
              f"accepted={tick} offset={offset} delivered out of order")
    report = (f"Receiver order · {len(regression)}/72 unexpected deliveries · "
              f"{'CHANGE' if regression else 'strict order satisfied'} · live admission HOLD")
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
            print(report, file=summary)
    if snapshot:
        known = set(product(flags, flags, (True,), (140,), (0, 1)))
        if regression != known:
            raise SystemExit("RI #22 observation changed. Review the pin and repeat strict order.")
        print("::warning::Frozen RI #22 · " + report)
    elif regression:
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--characterize-ri-22", action="store_true")
    review(parser.parse_args().characterize_ri_22)
