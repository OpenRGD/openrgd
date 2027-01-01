// Static interoperability check against a trusted offline Console checkout.
// The only input on stdin is the detached report from foundation_review.py.
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {join} from 'node:path';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';

const checkout = process.argv[2];
assert.ok(checkout, 'Pass the local Console source root');
const lib = join(checkout, 'apps/web/src/lib');
// Console #42 at 9fddcfd5437645d09728981fbabc518bcce4c169.
for (const [file, digest] of [
  ['body-kinematics.ts', '8e59f2f3c6dc434e1bc918a685eb429b73dd651c6ee1d8b7950b5a4d6e757ace'],
  ['model-metadata.ts', 'b0ff1749585e64c8098225dccaf137456e9e384c54134ba16200cb80d8cbeeac'],
]) {
  const bytes = readFileSync(join(lib, file));
  assert.equal(createHash('sha256').update(bytes).digest('hex'), digest, 'Different Console source');
}
const {nominalBody} = await import(pathToFileURL(join(lib, 'body-kinematics.ts')).href);
const report = JSON.parse(readFileSync(0, 'utf8'));
assert.equal(report.schema, 'openrgd.foundation.nominal-view.v0.1.0-candidate');
assert.equal(report.authority, 'SOURCE_ONLY');
assert.equal(report.review_required, true);
if (!report.view || report.status !== 'INTERPRETED_NOMINAL') {
  console.log(JSON.stringify({status: report.status, body: 'WITHHELD'}));
  process.exitCode = 2;
} else {
  const body = nominalBody(report.view);
  assert.equal(body.physicalPoseVerified, false);
  assert.equal(body.state, 'nominal');
  assert.equal(body.bones.length, report.coverage.joints);
  assert.equal(body.links.length, report.coverage.links);
  console.log(JSON.stringify({
    status: body.state, links: body.links.length, joints: body.bones.length,
    rpy: report.coverage.origin_rpy_rad, physicalPoseVerified: body.physicalPoseVerified,
    previous: report.source.stored_comparison ?? null,
  }));
}
