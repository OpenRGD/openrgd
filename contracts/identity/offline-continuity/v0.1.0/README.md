# CORE-C.2D.5 · Offline Authority & Bounded Continuity

**Candidate · Private synthetic Linux lab · Operational HOLD**

A partition removes the basis for using current authority. No cached
identity, placement, holder proof, approval, role, lease or receipt
carries an effect through this boundary. This candidate can compare one
fixed local source fragment in the original diagnostic session. There
is no generic request, device, file lookup by the presenter, dispatch
callback, outbox, bearer, listener or offline grant.

## Trusted fixture procedure

1. Before loss, an independent local owner selects the exact
   [private policy](schemas/diagnostic-policy.schema.json), original
   [3E inputs](../../holder-proof/v0.1.0/README.md), consumer position,
   one unused private marker directory, two possible marker commitments,
   UTC bounds and [local context](offline_scope.py). Reserve one directory
   per episode outside the affected store. Never select another on error.
2. Construct [Episode](continuity.py) with these inputs. The budget starts
   before any diagnostic. Creating and reopening the [spent marker](offline_store.py)
   consumes the reservation even if the process immediately exits.
3. Call `disconnect()` once. Only `diagnose(fragment)` compares data.
   It takes up to 4,096 original bytes of one preselected fragment.
   `PROVISIONAL_SOURCE_FRAGMENT_MATCH_ONLY` means those bytes match.
   The comparison neither computes a canonical root nor identifies a
   physical instance. Keep the report private. Stop on any failure.
4. Within the original window, `reconnect(read_current)` closes diagnostics.
   Only `HOLD_FRESH_COMPARISON_REQUIRED` permits starting a new comparison.
   Follow 3E's two pairs of `request_pins()` and `run(channels)` with
   one `present(sock, credentials)` between them. The separately trusted
   reader resolves live owner context and current provider evidence for
   each fresh query. No supplied earlier report is accepted.
5. The strongest result is `HOLD_FRESH_COMPARISON_ONLY`. Discard the
   episode. On interruption, explicitly inspect only the externally
   selected marker. There is no resume, retry, renewal or offline approval.
   Separate [3B](../../../../docs/reconciliation/authority-witness/CORE_C_2D3B.md)
   intake remains possible even without the diagnostic process.

The [acceptance matrix and owner boundaries](../../../../docs/reconciliation/identity/CORE_C_2D5.md)
describe the trust assumptions, remaining gates and limitations.
[Status](STATUS.json) stays candidate. No shared wire profile or consumer
dependency is introduced.

## Reproduction

Use the exact PERIPH checkout and dependency lock in the
[Core-C workflow](../../../../.github/workflows/core-c-2d3a3-2d1-failure-surface.yml).
Run from the repository root in an isolated Linux test environment.

```bash
set -e
export PYTHONPATH="$PWD/.upstream/periph"
export CORE_B_SCHEMA="$PWD/contracts/kernel/v0.1.0/schemas/kernel-goal-effect.schema.json"
for suite in policy partition reconnect restart; do
    python "tests_identity/offline_continuity/$suite.py"
    python -O "tests_identity/offline_continuity/$suite.py"
done
```

All credentials, clocks and owner observations in the tests are synthetic.
