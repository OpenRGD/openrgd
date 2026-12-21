/** Exercise the native Console reader on the E.5 export and its actual Rust import. */
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import test from 'node:test';

import {admitComparison, comparisonScope, visibleComparison, EVOL_COMPARISON_COMMIT}
  from '../.native/apps/web/src/lib/evol-comparison.ts';
import {workspaceScope} from '../.native/apps/web/src/lib/workspace-context.ts';
import {nominalBody} from '../.native/apps/web/src/lib/body-kinematics.ts';

// Independent expected bytes from both original #64 jobs in run 47646235221.
const expected = 'sha256:df61c8dd2c0f062571f5fc63abd6d3b9d6985c4c5a7b7a37190bd33322240f80';
const read = name => readFileSync(join(process.env.EVOL_CONSOLE_EXPORT_DIR, name));
const digest = data => 'sha256:' + createHash('sha256').update(data).digest('hex');
const bytes = data => Uint8Array.from(data).buffer;
const raw = read('comparison.json');
const model = JSON.parse(read('imported.json'));
const robot = {id: 'fixture', kind: 'simulated', adapter_id: 'offline', rgd_model_id: model.model_id};
const select = (record = robot, current = model, epoch = 1, revision = 1) =>
  comparisonScope(record, current, 'ready', workspaceScope(record, epoch, revision));
const scope = select();
assert.ok(scope, 'The Rust import must pass the native workspace check');

test('E.5 exact bytes and left archive reach both nominal previews without replacing the model', async () => {
  assert.equal(EVOL_COMPARISON_COMMIT, 'f7788983d1f20320b5e1d2dea353e1acb75099b1');
  assert.equal(read('comparison.sha256').toString().trim(), expected);
  assert.equal(digest(raw), expected);
  assert.equal(scope.digest, digest(read('reference.rgd')));
  const before = structuredClone(model);
  const entry = await admitComparison(bytes(raw), expected, scope);
  const view = visibleComparison(scope, entry);
  assert.equal(entry.rawDigest, expected);
  assert.equal(view.workspace_anchor_side, 'LEFT');
  assert.equal(view.left.archive_raw_sha256, scope.digest);
  assert.notEqual(view.left.source_root, view.right.source_root);
  assert.equal(view.as_known_at_status, 'BLOCKED_OWNER_CHRONOLOGY_AND_ACCESS');
  assert.equal(view.order_basis, 'DECLARATION_LINKAGE_NOT_CHRONOLOGY');
  for (const flag of ['canonical_history_verified', 'physical_pose_verified', 'effective_calibration_verified',
                      'identity_verified', 'access_verified', 'grants_authority', 'live_replay_enabled',
                      'actuation_enabled']) assert.equal(view[flag], false, flag);
  const left = nominalBody(view.left.nominal_preview_input);
  const right = nominalBody(view.right.nominal_preview_input);
  assert.deepEqual(left, nominalBody(model));
  assert.deepEqual([left.state, right.state], ['nominal', 'nominal']);
  assert.deepEqual([left.bones.length, right.bones.length], [1, 2]);
  assert.equal(left.physicalPoseVerified || right.physicalPoseVerified, false);
  assert.deepEqual(model, before);
});

test('selection, registry revision and robot changes hide an admitted entry', async () => {
  const entry = await admitComparison(bytes(raw), expected, scope);
  for (const other of [select(robot, model, 2), select(robot, model, 1, 2),
                       select({...robot, id: 'other'})]) {
    assert.ok(other);
    assert.equal(visibleComparison(other, entry), null);
  }
  assert.equal(visibleComparison(null, entry), null);
  assert.equal(select({...robot, rgd_model_id: null}), null);
  assert.equal(select(robot, null), null);
});

test('the full archive digest and nominal joint origins must both match', async () => {
  // Retain the imported model ID prefix while changing the full archive digest.
  const hash = model.source_sha256;
  const foreign = select(robot, {...model, source_sha256: hash.slice(0, -1) + (hash.endsWith('0') ? '1' : '0')});
  const altered = structuredClone(model);
  altered.joints[0].origin_xyz_m[0] += 1;
  for (const other of [foreign, select(robot, altered)]) {
    assert.ok(other);
    await assert.rejects(admitComparison(bytes(raw), expected, other), /Archivio o topologia/);
  }
});

test('byte changes and inconsistent or authoritative views are rejected separately', async () => {
  const extra = Buffer.concat([raw, Buffer.from('\n')]);
  await assert.rejects(admitComparison(bytes(extra), expected, scope), /Digest/);
  for (const alter of [
    v => { v.body_revisions.reverse(); },
    v => { v.workspace_anchor_side = 'RIGHT'; },
    v => { v.canonical_history_verified = true; },
    v => { v.actuation_enabled = true; },
    v => { v.live_replay_enabled = true; },
  ]) {
    const view = JSON.parse(raw);
    alter(view);
    const changed = Buffer.from(JSON.stringify(view));
    // Give each negative case its own matching digest to reach validation.
    await assert.rejects(admitComparison(bytes(changed), digest(changed), scope),
                         /Vista EVOL non conforme|Archivio o topologia/);
  }
});
