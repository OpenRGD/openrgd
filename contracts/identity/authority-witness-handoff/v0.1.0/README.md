# CORE-C.2D.3C.1 · Authority & Witness Rotation Handoff

**Candidate · Private synthetic Linux lab · Operational HOLD**

After the [3C consumer change](../../issuer-status-rotation/v0.1.0/README.md),
move one independent authority and one registered witness to the selected
hierarchy. The first checkpoint under the new key follows the last
checkpoint under the previous key. Its sequence never restarts.

## Owner inputs

The offline reviewer keeps the signed archive, original and target
selections, the two statement policies, and a private copy of the exact
old witness state. The original root quorum signs a separate
[handoff record](handoff.py). The same registrar signs a fresh
[scope acceptance](../../witness-registration/v0.1.0/README.md) for that
record. Signing fixtures exist only in the tests.

1. Prepare `Proposal` and independently pinned `Approval` inputs. Use
   `prepare` offline to review and reproduce the intended positions.
   Retain the source selections, private minimal segments and expected
   `Pins` separately from the owner files.
2. Run the existing 3C consumer comparison and rotation. Verify the
   reopened consumer. Stop if either predecessor was unavailable.
3. Use [handoff_owner.apply](handoff_owner.py) with the selected phase,
   expected pins, conservative UTC bounds and a projection for ACTIVE
   updates. Follow the [recovery table](../../../../docs/reconciliation/authority-witness/CORE_C_2D3C1.md).
   A local result always has `receipt_pair_confirmed` set to false.
4. Give each peer only its own new scope, position and one-query
   authorization. Use a fresh [3A.4 Attempt](../../authority-witness-reconciliation/v0.1.0/README.md)
   with the new policy and a plan for the exact reopened consumer.
   A terminal denial remains on hold even with two acknowledgments.

Only a dedicated single-lane registry is eligible. The witness receives
minimal historical configurations and exact status evidence. It has no
need for the provisioning archive, issuer receipt bytes or identity
claims. Keep all of these inputs private. The lab includes no live
listener, enrollment, change of root or compromise response.

## Running the checks

Use the [Core-C workflow](../../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
with the pinned PERIPH checkout and dependencies. From the repository root run

```bash
export PYTHONPATH="$PWD/.upstream/periph"
export CORE_B_SCHEMA="$PWD/contracts/kernel/v0.1.0/schemas/kernel-goal-effect.schema.json"
for suite in approval agreement recovery; do
    python "tests_identity/authority_witness_handoff/$suite.py"
    python -O "tests_identity/authority_witness_handoff/$suite.py"
done
```
