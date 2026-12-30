# CORE-C.2D.3E · Independent Holder Proof

**Candidate · Private synthetic Linux lab · Operational HOLD**

The only match is `HOLDER_KEY_POSSESSION_ONLY`. A separate signing key
responded to this verifier for one pinned session, state and intent. Every
identity, holder, authority, disclosure, grant and actuation flag stays
false. The result has no validity for a subsequent action.

## Using the private review

1. Independently select the [local policy](schemas/holder-policy.schema.json),
   exact digest, [intent and current dependencies](holder.py). Keep the
   credential mapping and its current status outside the presented data.
   Use [3D](../../root-rotation-recovery/v0.1.0/README.md) history, exact
   consumer selection and a separately pinned statement policy.
2. Construct a [Review](holder_exchange.py). Use `request_pins()` for two
   independently admitted [3A.4](../../authority-witness-reconciliation/v0.1.0/README.md)
   peers and `run(channels)` for the first read. Continue only on
   `HOLD_HOLDER_REQUIRED`.
3. Give `present(sock, credentials)` one preconnected private socket and
   the verifier's protected TLS files. Only the fixture presenter has the
   separate signing key. A pending result still requires a new peer pair.
4. Use new request pins and fresh channels for the final `run`. Check for
   terminal evidence even on presentation failure. Discard the attempt on
   any error. Keep ordinary denial handling independent of this procedure.

See the [acceptance matrix and trust limits](../../../../docs/reconciliation/authority-witness/CORE_C_2D3E.md)
and [candidate flags](STATUS.json). There is no listener, key enrollment
service, offline proof consumption, portable credential or permission API.

## Running the checks

Use the dependency pins and PERIPH checkout in the
[Core-C workflow](../../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml).
From the repository root run

```bash
export PYTHONPATH="$PWD/.upstream/periph"
export CORE_B_SCHEMA="$PWD/contracts/kernel/v0.1.0/schemas/kernel-goal-effect.schema.json"
for suite in policy possession integration; do
    python "tests_identity/holder_proof/$suite.py"
    python -O "tests_identity/holder_proof/$suite.py"
done
```

All signing and TLS material is disposable and synthetic. No external
provider, real operator, Manager operation or physical device is involved.
