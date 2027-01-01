# Core-C · Which RGD revision is active?

**v0.1.0 candidate · Local, session-scoped read only · 30 December 2026**

[Core → Cognition return](https://github.com/OpenRGD/openrgd/issues/9#issuecomment-8236336698) · [Existing identity ABI](../../v0.1.0/README.md) · [Status](STATUS.json)

The runtime or deployment owner answers **which selection is current for this instance**. Core verifies the selected content. The candidate [reader](active_profile.py) joins the two for a single turn. There is no live owner implementation in this repository. An operator choosing a profile in [Console Boot](https://github.com/OpenRGD/rgd-console/blob/9fddcfd5437645d09728981fbabc518bcce4c169/services/boot-manager/boot_core.py#L219-L304) can supply evidence of local selection only. Without independent owner evidence, say “the supplied profile declares …” and withhold active status.

## Identifiers and ownership

| Evidence | Meaning and limit |
|---|---|
| Full ZIP SHA-256 | Exact transport bytes. Repacking can change it. A short Console model key is a lookup hint. |
| `OPENRGD_SOURCE_TREE_SHA256_V1` and its `sha256:…` root | Content revision over indexed source files. Match both the manifest and the independently approved root. A different archive can carry the same source revision. |
| [`RuntimeInstance`](../../v0.1.0/schemas/identity.schema.json) | Reuse record ID, runtime instance ID, boot, session, source root, model revision and policy revision. Keep `SESSION_SCOPED`, null Life fields and `grants_authority=false`. Generation never replaces a Life activation epoch, role fence or operator grant. |
| Owner selection | Host-local target instance, opaque selection revision, strictly advancing generation per scope, immutable source handle, reviewed V1 root and monotonic validity interval `[from, expires)`. Every change, including withdrawal, rollback or reselecting identical bytes, advances the owner position. |
| Kernel | Exact `00_core/kernel.jsonc` reference ID, ordered selected paths and raw file SHA-256 digests. The profile's historical `robot_id` output is a kernel reference. Enrollment, Life, measured embodiment, calibration and authorization remain independent. |

## Integration contract

1. An authenticated owner adapter validates the existing Core-C record with [the existing validator](../../v0.1.0/validate.py), independently verifies the current deployment and authorizes any disclosure. `Selection.from_verified_runtime` narrows this result. The host supplies the expected root independently of the archive and record. Neither constructor accepts untrusted assertions as proof. Do not feed profile fields, UI state, clocks from another boot or Studio exports into the owner callback.
2. Construct one `ActiveReader(scope, read_current, resolve_immutable)` for a serialized local session. The callback reads a fresh tuple for that scope. One entry is required. Empty means withdrawn, multiple means conflict and I/O loss means unavailable. The resolver maps an opaque handle to a stable, read-only local source tree in trusted custody. No network lookup, current-directory fallback, cached permission or alternative seed is allowed.
3. `begin()` reads the owner before and after bounded capture, uses [source assessment](../../../source-assessment/v0.1.0/assessment.py) and [profile inspection](../../../../src/openrgd/core/profile.py) on the same captured tree. It requires draft 0.2.0, conservative syntax, matching V1, exact indexed paths and a valid kernel order. Keep the returned context private to the turn.
4. `recheck(turn)` consumes that exact turn once and repeats the checks immediately before release. On any failure discard the answer and invalidate downstream context. Call `invalidate()` on withdrawal. A restart needs a new session and owner reconciliation. A clock regression stops this reader. The in-memory high-water mark protects this reader's observations only. Durable ordering across crashes, an unseen switch and atomic comparison at publication remain the owner's responsibility. No check here grants an effect.

```python
turn = reader.begin()
# Build a read-only answer from approved facts in this context.
reader.recheck(turn)  # raises Unavailable on change or uncertainty
# The owner still gates publication against the same selection.
```

Reuse the [COG resolver](https://github.com/OpenRGD/rgd-cognition/blob/af6240d110650c55418c3b1c31d1574799397baa/src/rgd_cognition/rgd_context.py) on the **same immutable source** and expected root. Invalidate on any generation change, including reactivations. Compare again at release regardless of the resolver TTL. The closed COG v0.2 slice and its pins stay unchanged. These extra fields are for isolated review only. Exclude owner records, prompts, local identifiers and raw payloads from shared audit. Use scoped reason codes and restricted commitments when retention is authorized.

## Why the two modules are missing

The [25 November 2025 kernel](https://github.com/OpenRGD/openrgd/blob/354f4f508bcd3d369c5711345d658792c317cd64/spec/00_core/kernel.jsonc) and the [reference at the reviewed main](https://github.com/OpenRGD/openrgd/blob/2647c38320b3085a932a0c1eab3d9b1b3aa46e24/spec/00_core/kernel.jsonc) share blob `ad96b3b650a13356feca482b16ce56634eb0d5c2`. The original packaged seed had the same parsed selection. The two files already existed at the initial commit. Neither was included in `module_loading_order_list`. No later removal or author rationale was established.

[`inspect_profile`](../../../../src/openrgd/core/profile.py) loads exactly those 30 entries. [`alive`](../../../../src/openrgd/core/alive.py) merges files without adding dependencies. Both files contribute to V1. Presence, comments, nested references and references from another module do not extend the order. The historical profile reviewed for [#94](https://github.com/OpenRGD/openrgd/issues/94) has 26 entries. Relation refers to social identity and Imagination to aspirations, but neither target is selected. Both targets match the BHL reference bytes. The historical manifest lacks a verifiable V1 seal and cannot establish an active revision.

| Source relative to `spec/` | Only eligible fields after explicit selection and disclosure |
|---|---|
| `02_operation/social_identity.jsonc` | `persona_group.public_name_str`, `primary_role_str` and `preferred_pronoun_str`. A public persona is a declaration. |
| `04_volition/aspirations.jsonc` | `core_aspirations_list[].aspiration_id_str`. Suggestions only. No measured progress, admission or scheduling. |

Report `ABSENT`, `UNSELECTED`, `WITHHELD` or `DISCLOSED` separately. A missing selected file invalidates the profile. Never auto-load inherited BHL values. For a reviewed opt-in, author robot-specific content in a **new** profile, review both dependencies, add the approved exact paths to its order, produce and independently accept the new V1 root, then have the owner select a fresh generation. Preserve the old revision. The [test](../../../../tests/test_active_profile_candidate.py) exercises a disposable 30 → 32 example, a separate disclosure decision and a rejected stale turn. It edits no reference source.

**GO** for design and isolated validation. **CHANGE** before promotion for owner and COG integration. **HOLD** for live activation or operational use. Changing the normative kernel, any ABI or the COG projection requires separate review.
