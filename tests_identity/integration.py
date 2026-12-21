"""Cross-review checks using the existing Core ABI and Core-C owner fixtures."""
from pathlib import Path
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "contracts/identity/durable-trust-state/v0.1.0"))
from tests_abi import conformance as abi
import durable_trust as trust


# Reuse the same provider projection class as the durable review.
principal = trust.p.binding
cases = abi.load("identity/principal-binding", principal_binding=principal)
durable = abi.load("identity/durable-trust-state", durable_trust=trust)


class IdentityIntegration(unittest.TestCase):
    def test_exact_life_and_association_do_not_expand_the_workload_profile(self):
        fixture = abi.CommonABI()
        fixture.setUp()
        view = fixture.owner.accept(fixture.bundle)
        _, report = fixture.review()
        self.assertEqual(report["status"], "REFERENCES_LOCALLY_CONSISTENT_UNVERIFIED")
        self.assertIs(report["binding_verified"], False)
        agent, runtime = fixture.bundle["agent"], fixture.bundle["runtime"]
        self.assertEqual(view["runtime_instance_id"], runtime["runtime_instance_id"])
        self.assertEqual(report["source_root"], runtime["source_root"])
        claim = cases.declared(cases.WORK, cases.pair_target(agent, runtime))
        with self.assertRaisesRegex(principal.ReviewError, "^LIFE_BOUND_NOT_SUPPORTED$"):
            cases.compare(claim, cases.projection(cases.WORK), agent_raw=cases.raw(agent),
                          runtime_raw=cases.raw(runtime))

    def test_principal_matches_do_not_replace_a_retained_denial(self):
        for profile in ({}, {"workload": True}, {"workload": True, "agent_runtime": True}):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as tmp:
                f = durable.Fixture(**profile)
                path = Path(tmp).resolve() / "trust"

                def compare():
                    return principal.compare_claim(
                        f.material.claim_raw, f.projection, expected_claim_sha256=f.pins.claim_sha256,
                        agent_raw=f.material.agent_raw, runtime_raw=f.material.runtime_raw,
                    )

                initial = compare()
                self.assertEqual(initial["status"], "MATCHED_DECLARATIONS_ONLY")
                before = f.initialize(path)["state_sha256"]
                revoked = f.successor("REVOKED")
                expected = trust.digest(f.state_bytes(revoked))
                with f.open(path, before) as store:
                    result = f.reconcile(store, revoked, before, projection=None)
                    self.assertEqual(result["state_sha256"], expected)
                # The exact declaration still matches offline after local revocation.
                # A trusted caller supplies the new checkpoint independently on reopen.
                with f.open(path, expected) as store:
                    self.assertEqual(compare(), initial)
                    self.assertEqual(store.inspect()["status"], "LOCAL_TERMINAL_DENIAL_RETAINED")
                    for report in (initial, result, store.inspect()):
                        for flag in ("identity_verified", "current_authority_verified",
                                     "grants_authority", "actuation_enabled"):
                            self.assertIs(report[flag], False)
                    with self.assertRaisesRegex(trust.TrustReviewError, "^TERMINAL_DENIAL$"):
                        f.reconcile(store, f.successor(previous=revoked), expected)
                with f.open(path, expected) as store:
                    self.assertEqual(store.inspect()["checkpoint_state"], "REVOKED")


if __name__ == "__main__":
    unittest.main(verbosity=2)
