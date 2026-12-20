# CORE-CONS-01 · Feedback and visual asset reconciliation

**20 December 2026 · Two independent candidates for review**

Feedback describes what an output device is asked to convey. A visual
asset describes geometry associated with a nominal model link. They share
a review cycle and have separate owners, acceptance criteria and wire formats.

## Provenance

[EXT #69](https://github.com/OpenRGD/openrgd/pull/69) reached [main at b06d55629188](https://github.com/OpenRGD/openrgd/commit/b06d556291883006d530590a12663059c510184e).
All nine post-merge jobs passed across [Core](https://github.com/OpenRGD/openrgd/actions/runs/50677460671),
[Common ABI](https://github.com/OpenRGD/openrgd/actions/runs/50677460727), [Foundation](https://github.com/OpenRGD/openrgd/actions/runs/50677460684)
and [EXT](https://github.com/OpenRGD/openrgd/actions/runs/50677460700). GitHub marked #18 merged.
The stacked #19, #20, #21, #25, #26, #27 and #36 were reconciled after
verification. All nine branches were retained.

| Candidate | Original head in [the inventory](baseline.csv) | Intake | Files |
|---|---|---|---:|
| [Feedback #6](https://github.com/OpenRGD/openrgd/pull/6) | `8de03266b61d4acb6a431ccf6e21ce621ece572b` | [Feedback intake](https://github.com/OpenRGD/openrgd/commit/373cc3c201d8fe089bf79877a116d70757e8da72) | 10 |
| [Visual assets #7](https://github.com/OpenRGD/openrgd/pull/7) | `3e0f79c2b249dc6b27a8fc8747b33de7ab007f5c` | [Asset intake](https://github.com/OpenRGD/openrgd/commit/d319624c50d4b0ffb84de50a769935352714d246) | 6 |

The [intake check](../../../tools/check_feedback_assets_intake.py) verifies both
histories against the same original base. The 16 files keep their exact blob
IDs and modes. The two spaces at the end of lines 3 and 4 of the original
[Feedback RFC](../../../contracts/feedback/v0.1.0/RFC.md) encode Markdown
line breaks. Only that exact incoming blob is exempt from the whitespace
check. All content and mode checks still apply.

## Feedback · R04 and R08

[Voice](https://github.com/OpenRGD/rgd-voice/blob/ccfb4a434e60bc97ecdd0777d59f0c84fe0d2bdd/rgd_voice_lab/visual_feedback.py) produces six lifecycle messages.
[Visual](https://github.com/OpenRGD/rgd-visual-feedback/blob/b359add664a00ab738d571015a07066964ea30f0/src/rgd_visual/voice_events.py) handles those messages and produces a
[passive status report](https://github.com/OpenRGD/rgd-visual-feedback/blob/b359add664a00ab738d571015a07066964ea30f0/docs/VISUAL-RI-01.md).
[Console](https://github.com/OpenRGD/rgd-console/blob/9a3563698ac37470ecd8d50ead7cf0c88857d528/apps/web/src/lib/visual-status-report.ts) reads that report. Core #6
defines a signal, a cue, output capabilities and a delivery report. The
existing IPC and status formats remain in use.

- The delivery schema in Visual's test fixtures matches the integrated Core
  schema byte for byte. It is a negative compatibility check. A legacy event
  lacks the complete signal context. Visual status cannot provide a cue ID,
  robot binding, output zone, effect and confirmed report time.
- The [exchange](../../../tests_feedback_assets/exchange.py) passes packets
  from Voice through Visual's sequence gate into the [Console reader test](../../../tests_feedback_assets/console.mjs).
  The reader accepts all six snapshots and an existing example with
  `desired=speaking` and `applied=idle`. Acknowledgement refers to the last
  applied state. Freshness stays unknown. A Core delivery report and a
  fabricated physical observation are refused as Console status.
- [PERIPH retains the inventory](README.md#r08). The [EXT review](ext-integration.md)
  covers software packaging. Neither provides missing delivery evidence.
  Voice and Visual retain their current interfaces. A future adapter needs
  attributable source data, explicit zone ownership, permissions and
  arbitration. The [promotion criteria](../../../contracts/feedback/v0.1.0/STATUS.json)
  still require a separately reviewed reference flow and physical checks.

## Geometry · R01 and R02

Core #7 provides the [manifest and offline checker](../../../contracts/visual/v0.1.0/README.md).
[EVOL #50](https://github.com/OpenRGD/openrgd/blob/8eb2b8b2fff47d76b6b6d5800b3baaf96b3d8bc4/contracts/evolution/v0.2.0/historical_embodiment.py) already uses that schema, status and
checker. Its `VisualReview` checks the three original file IDs against the
integrated checkout. [#63](https://github.com/OpenRGD/openrgd/pull/63) and [#64](https://github.com/OpenRGD/openrgd/pull/64)
retain responsibility for historical comparison and export. This exchange
invokes the visual review component only.

The tests combine the original empty-scene GLB fixture with the 76 files of the
unchanged [Foundation reference](foundation-integration.md). They use a
synthetic manifest commitment and the exact declared link table. This is
a disposable test archive. It implies no geometry mapping for a real robot.

| Supplied evidence | Observed outcome |
|---|---|
| Matching asset bytes and a missing link name | The archive checks pass. The link stays `LINK_UNRESOLVED`. |
| A declared nominal link | EVOL reports `EXACT_NOMINAL_LINK_DECLARED`. Physical geometry, canonical manifest binding, mesh delivery and rendering remain unverified or disabled. |
| One added newline in the embedded Foundation description and a new archive digest | The standalone asset check passes. EVOL rejects the changed source bytes against the original snapshot. |
| A held geometry digest | EVOL withholds archive inspection. |

The [original reference pilot](https://github.com/OpenRGD/openrgd/pull/7#issuecomment-6437569474)
describes companion geometry. The standalone checker requires the source
description inside the package. Foundation and Forge still need an explicit
source revision, link bindings, units, frames, provenance, usage rights
and a reviewed manifest commitment under [R01](README.md#r01).
The [V1 reference](../../../spec/01_foundation/description.jsonc) names
two USD paths without supplying their bytes. Keep missing assets unresolved.
An asset change alone cannot establish a hardware revision or a new
[Life association](README.md#r02). Media intake and display remain with
[Console #14](https://github.com/OpenRGD/rgd-console/issues/14).

## Reproduce the checks

Use the four exact checkouts, Node 22 and Python dependencies listed in
the [workflow](../../../.github/workflows/feedback-visual-integration.yml).
With full Git history, run `python tools/check_feedback_assets_intake.py <integration-commit>`.
Run `python -B tests_feedback_assets/exchange.py` and
`python -BO tests_feedback_assets/exchange.py` on Python 3.10 and 3.12.

Each pass runs the six Feedback, twelve asset, eight Voice and fifteen
Visual cases plus four exchange cases. Console assertions run inside the
Feedback exchange. The runner rejects skips. It never starts the BLE driver,
dispatches audio, imports a real mesh into the browser or writes to a device.

The original draft requests and maturity gates remain in force. Maintainer
review of this integration is separate from adoption, hardware qualification
and release. Preserve the source branches.
