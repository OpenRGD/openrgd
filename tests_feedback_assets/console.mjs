// Use the original read-only Console parser without a browser or transport.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseVisualStatus } from "../.upstream/console/apps/web/src/lib/visual-status-report.ts";

const [snapshots, coreDelivery] = JSON.parse(readFileSync(0, "utf8"));
assert.throws(() => parseVisualStatus(coreDelivery));
for (const snapshot of snapshots) {
  const view = parseVisualStatus(snapshot);
  const [delivery, voice] = snapshot.reports;
  assert.equal(view.lastVoiceEvent, voice.data.event);
  assert.equal(view.sequence, voice.data.sequence);
  assert.equal(view.desired, delivery.data.desired);
  assert.equal(view.applied, delivery.data.applied);
  assert.equal(view.ack, delivery.data.driver_ack_reported);
  assert.equal(view.freshness, "unknown");
  assert.equal(view.physicalOutputObserved, false);
  assert.throws(() => parseVisualStatus({ ...snapshot, physical_output_observed: true }));
}
const prior = parseVisualStatus(snapshots.at(-1));
assert.equal(prior.ack, true);
assert.notEqual(prior.applied, prior.desired);
console.log("Console accepted", snapshots.length, "status reports and rejected the Core delivery");
