# CORE-C.2D.3A.4 · Independent current authority and witness reconciliation

**Candidate, synthetic Linux lab only. Operational HOLD.** The [decision and recovery procedure](../../../../docs/reconciliation/authority-witness/CORE_C_2D3A4.md)
describes the three positions, comparison outcomes and remaining limits.

## 3A.5 review

The [adversarial and privacy review](../../../../docs/reconciliation/authority-witness/CORE_C_2D3A5.md)
preserves a terminal observation if comparison later becomes unavailable.
The first peer receives half the remaining I/O budget. A diagnostic can
therefore report both a hold and prior negative evidence. This change
does not authorize a commit when a response is missing.

[PrivateReview](private_review.py) exercises one local, read-only case.
Only missing evidence without a verified terminal observation allows one
manual retry. A local request for independent review freezes the case.
The owner supplies the exact scope. No filing, permission or operational
appeal service is provided. Default object representations omit private
input values. Do not serialize or log the objects themselves.

## 3B ordered terminal replay

The [recovery procedure](../../../../docs/reconciliation/authority-witness/CORE_C_2D3B.md) adds
an optional authority exchange after the initial comparison. Only an
explicit `ReplayPlan` and `ReplayPermit` can recover a terminal gap.
The authority receives an approved copy of the exact signed history.
The witness still supplies only its registered head. The consumer commits
only the terminal denial. Use an ordinary plan to confirm a terminal
position that already survived reopen.

## Inputs and ownership

[peers.py](peers.py) accepts one preconnected private socket per endpoint.
The lab uses PERIPH's [TLS contexts and handshake](https://github.com/OpenRGD/rgd-periph/blob/a17c841a21755aa3c72fc8a4d3137937b52137c8/authorization_candidate/transport.py)
and [bounded canonical frames](https://github.com/OpenRGD/rgd-periph/blob/a17c841a21755aa3c72fc8a4d3137937b52137c8/authorization_candidate/revocation_delivery.py).
There is no listener, route discovery, production key, general signing endpoint or new public wire contract.

- The authority receives a private [D.2](../../durable-trust-state/v0.1.0/README.md)
  position, its exact policy and one response signer. It verifies the original D.1 checkpoint and reads its own pinned store.
- The witness receives a separate [registered ledger](../../witness-checkpoint-ledger/v0.1.0/README.md)
  selection, its pins and its own response signer. It checks the requester scope,
  replays the full history and observes the retained floor under both owner locks.
  Here the local revision equals the sequence because registration starts at one and each append advances by one.
- [reconciliation.py](reconciliation.py) opens the consumer's independently
  selected D.2 position and uses an actual [3A.2 exchange](../../current-witness-statements/v0.1.0/README.md).
  The consumer receives neither response private key. A plan selects one exact checkpoint
  and consumer state digest. Omission requests comparison only.

Each process receives a trusted fixture selection through the local test bootstrap.
The endpoint permit binds its role, both certificate pins, the exact source position,
one policy, one pairwise scope, one challenge digest and a short interval.
A separate target commitment is required to accept a receipt. The endpoint reads
the current permit before source access, before signing, after signing and before
acknowledging a receipt. Missing, changed or expired permissions stop that leg.
The test owner can withhold access even for a registered lane. The synthetic rule
is an explicit lab assumption. It gives no consent or operational disclosure rights.

The only initial query field is the existing StateChallenge encoded as text. It cannot
choose a digest to sign, a lookup path or a desired state. The two response fields
carry the original signed checkpoint and the new role-specific DSSE envelope.
The authority observes its own retained position. The witness observes only its
locally retained floor. Neither refreshes the checkpoint's time window.
The private C.1 evidence and C.2 retained statements stay local. The C.3
zero-disclosure profile and earlier owner implementations are unchanged.

## Running the checks

Use the [Core-C workflow](../../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml)
with its pinned PERIPH checkout and dependencies. From the repository root run

```bash
export PYTHONPATH="$PWD/.upstream/periph"
export CORE_B_SCHEMA="$PWD/contracts/kernel/v0.1.0/schemas/kernel-goal-effect.schema.json"
python contracts/identity/authority-witness-reconciliation/v0.1.0/conformance.py
python -O contracts/identity/authority-witness-reconciliation/v0.1.0/conformance.py
python tests_identity/authority_witness/review_matrix.py
python -O tests_identity/authority_witness/review_matrix.py
for suite in ordered_history propagation recovery; do
    python "tests_identity/revocation_propagation/$suite.py"
    python -O "tests_identity/revocation_propagation/$suite.py"
done
```

[lab.py](lab.py) creates temporary synthetic owners, per-role client and
server certificates, private socket pairs and fresh interpreter processes.
The bootstrap controls the test CA, provisions signed updates and selects
inputs independently of the connection. In the isolated commit and crash
tests it launches all three roles as children. In other tests the test driver
acts as the requester to inject local changes. No real identity data is needed.
[conformance.py](conformance.py) checks received events, fresh recovery and exact
retained files. Only private, minimized status and test outcomes leave the lab.
