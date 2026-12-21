# EVOL-0.2C.2 — Structural Dependency Graph

**Candidate / non-normative / offline / non-actuating.** Stacked on #30 at `f4c222336db445b0886db031dea3298c668ea7f8`. Reuses the actual C.1 resolver and the exact independently checked-out Core-CAL-01C `06fd57f37b7dd810734873608e694e105258e0e0` (#24). No new canonical parser, hash, schema, physical binding or calibration authority.

## Purpose and exact input

`StructuralDependencyGraph(core_checkout).assess(bundle, profile_raw, revision, assertion=None, after=None, catalog_slots=())` produces a local diagnostic projection of declared nominal relationships plus scoped as-built references. Single snapshot or valid same-root before/assertion/after transition. Uses the C.1 admission rules, actual Core bounded snapshot and raw document binding helper; one stable outer private copy for resolution and graph extraction. Core internally makes its existing bounded copies. Original input is not reopened or changed. Source root, independent profile hash, resolution hash, exact revision/record digests and rule profile bind the graph digest. The nested C.1/Core review is preserved; the digest is a local JSON commitment, not an interoperable signature or proof of authenticity. Consumers must recompute from trusted inputs; no arbitrary graph upload as authority.

## Typed graph and directions

Nodes are namespace-qualified, nominal source scoped by the exact graph context. BEFORE, AFTER and SNAPSHOT slot nodes are separate, with exact record provenance. Every edge records a source pointer and raw source digest or EVOL record digest. Every endpoint exists in the graph. The following directions mean **potential review traversal**, not physical causality, a certified dependency or a motion/calibration gate.

| Family | Rules |
|---|---|
| Structural | parent link -> joint -> child link; slot -> declared link/joint |
| Spatial | slot -> nominal mount link (association only) |
| Actuation | actuator <-> driven joint; joint -> mapping; actuator -> HAL driver; model -> actuator/mapping, control profile -> mapping, QoS -> driver and slot -> model (association only) |
| Perception | nominal parent link -> sensor -> HAL sensor driver; slot -> declared sensor |
| Physical | link -> explicitly declared inertial, collision and contact property groups |

The joint connectivity and sensor parent fields are read as explicit legacy Foundation references against the C.1 nominal link table; actuator, mapping and HAL edges consume the exact typed Core-CAL-01B reference occurrences, not a new resolution rule for those relationships. The property groups are nonempty declared objects/lists only, not numerical/geometry validation. No automatic slot-to-actuator mapping, frame equivalence or root-to-all-links edge. Catalog selection remains externally scoped per C.1; no generic model type is inferred. Missing/invalid/excluded documents, namespaces, refs, properties and unresolved slot targets produce diagnostic gaps, not fabricated nodes or edges. Optional/absent groups are gaps in this projection, not necessarily defects in the model or normative requirements.

A shared component catalog, control profile or QoS does not imply a dependency between installed units. Associations are explicitly non-traversable. A mount frame association does not mean its parent link moved. The directed graph may contain cycles or disconnected assemblies: bounded iterative deterministic BFS with visited nodes, no tree/one-motor/one-joint assumption. One shortest witness per reachable node (seed, distance, previous edge); no ranking or exhaustive path enumeration. Bound 4096 nodes, 8192 edges, 4096 gaps, 256 items per nominal namespace; exhaustion or binding failure blocks the whole projection rather than returning misleading partial success.

## Preliminary review reachability

With a valid transition, seed corresponding before/after slot nodes for reported completed, failed or unknown work and typed inventory corrections; not-attempted work does not seed traversal. A reported repair included alongside other changes can seed even without its own slot delta. An attempted slot absent from both snapshots is a gap. Corrections retain a distinct reason; not a physical intervention. Unchanged declared slot context is not a new observation. Single snapshots have no impact seeds. Reports without a successor are not yet an input to this API; support them explicitly before C.3 can claim full assessment coverage.

`SCOPED_GRAPH_AVAILABLE` means only the implemented projection was built without recorded gaps and upstream scoped review is clear. `REVIEW_REQUIRED` can contain a usable graph with explicit gaps and inherited findings. `BLOCKED` returns no graph or candidate nodes. **Every report is incomplete with respect to physical dependencies**; unreached does not mean unaffected. Global omissions are enumerated even when the implemented subset is clear: actual connectivity, upstream loads/coupled dynamics, closed-chain transforms, power/compute/firmware/bus, soft materials and wear, fusion/perception pipeline, calibration dependencies, global mass/collision/safety and cross-model/catalog coverage. No safe carry-forward of calibration or authorization. No physical readiness or verified identity from source resolution.

## Usage and conformance

From the EVOL checkout with the exact reviewed Core checkout (see FOUNDATION_RESOLVER.md):

```sh
python contracts/evolution/v0.2.0/structural_graph.py \
 --core-checkout /path/to/reviewed-core --bundle /path/to/project \
 --profile /path/to/external-profile.json --catalog-slot slot-a \
 before.json mutation.json after.json
```

JSON local diagnostic output; exit 0 for SCOPED_GRAPH_AVAILABLE, 2 for blocked/negative/rejected. No authority from CLI exit. Tests use real Core-CAL code and actual historical reference, plus synthetic independent assemblies, cyclic declarations, sensor-only systems, malformed/missing relations, partial reports and candidate reachability. Dedicated CI reruns C.1, lifecycle and Core-CAL suites. No new Rust CAL execution.

## Owner questions before C.3

Foundation should review link/frame namespace completeness, non-tree/coupled joints and the declared vs inferred edge semantics. Calibration must own the versioned map between graph candidates and exact measurement/calibration scopes, including extrinsics/intrinsics, joint corrections, HAL/firmware, uncertainty and dependencies that remain unmodeled. A changed slot with no resolved targets, an intervention without a new inventory snapshot, or missing dependency coverage must never yield an unaffected claim. Agree on actual calibration applicability and safe review scope with Calibration/Safety, not an EVOL-issued certificate. Preserve exact old/new roots for C.4. This is a prepared owner-return note, not owner acceptance or deployed integration.

No changes to existing contracts, canonical spec/mirror, runtime, Calibration, Identity, History, Registry, hardware or other branches.
