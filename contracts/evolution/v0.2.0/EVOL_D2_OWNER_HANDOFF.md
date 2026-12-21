# EVOL-D2 — Life binding owner review and return

**Candidate / review requested / no authority.** Core-C companion [#38](https://github.com/OpenRGD/openrgd/pull/38) exact `4286f632120d94d8f042737fcf5ce92e55adaeb4` defines one optional reference-only association; EVOL consumes it, not a new identity registry. [Review](LIFE_BINDING_RECONCILIATION.md). Prior D.1 #37 and [PERIPH owner return](https://github.com/OpenRGD/openrgd/pull/13#issuecomment-7259822929) preserved.

| Decision | Proposed disposition / requested owner return |
|---|---|
| D2-01 Core-C | Review sidecar versus versioned successor. Confirm exact association/record commitment, accepted as-built head and enrollment subject proof, authenticated receipt, historical lookup and immutable revision rules. No new identity or proof formats frozen by EVOL. |
| D2-02 Core-C + Work | Define which changes require new binding revision, activation or role fence; never infer by slot fraction or source equality. Explicit authority loss/expiry/revocation/custody/clone/restart and receiver-side revalidation. |
| D2-03 COG | Preserve SESSION_SCOPED/null boundary; no direct positive injection. Review future versioned context projection binding exact accepted body/binding + current fence. Use existing close/fence and late-result rejection, no renewed TTL or second Work admission. |
| D2-04 PERIPH / Identity | Confirm issuer-qualified (iss,sub) and workload identity mapping distinct from enrolled physical robot and Life, current scope, revocation and qualified time. Keycloak lab not enrollment service. No provider-specific schema here. |
| D2-05 CAL / History | Separate applicable CAL, original evidence/time and canonical history receipts; pending owner work not cleared by association. |

Please return ACCEPT/CHANGE/HOLD per decision, exact contract/commit/test evidence and remaining gates. Current result exact references only; all positive authority flags false. No runtime, provider, credentials, canonical RGD, Registry, History or actuation changes. GO candidate review; HOLD positive identity/operational integration. D.3 History can proceed offline only.
