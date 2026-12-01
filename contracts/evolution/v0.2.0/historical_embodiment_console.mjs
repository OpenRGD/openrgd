/** Test-only cross-repository exchange. No renderer or importer implementation. */
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { resolve, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { createHash } from 'node:crypto';
import test from 'node:test';

const consoleRoot=resolve(process.env.EVOL_CONSOLE_CHECKOUT);
const folder=resolve(process.env.EVOL_EMBODIMENT_DEMO_DIR);
const {nominalBody}=await import(pathToFileURL(join(consoleRoot,'apps/web/src/lib/body-kinematics.ts')).href);
const read=name=>JSON.parse(readFileSync(join(folder,name),'utf8'));
const historical=read('historical-body.json');
const expanded=read('expanded-body.json');
const partial=read('partial-nominal-body.json');
const digest=raw=>'sha256:'+createHash('sha256').update(raw).digest('hex');

test('existing nominalBody consumes exact historical source projection',()=>{
    const b=nominalBody(historical.nominal_preview_input);
    assert.equal(b.state,'nominal');
    assert.equal(b.root,'support');
    assert.equal(b.bones.length,1);
    assert.deepEqual(b.links.find(x=>x.id==='tool_tip').position,[1,0,0]);
    assert.equal(b.physicalPoseVerified,false);
    assert.equal(historical.physical_pose,null);
    assert.equal(historical.nominal_preview_contract.renderer_executed,false);
    writeFileSync(join(folder,'console-nominal-preview.json'),JSON.stringify({
        subject_revision:historical.selected_revision.revision_ref,
        source_root:historical.foundation.expected_source_root,
        owner:'Console nominalBody (actual test-only execution)',
        pose_basis:'MATHEMATICAL_ZERO_NOMINAL_NOT_OBSERVED',
        body:b
    },null,2)+'\n');
});

test('same consumer renders different historical nominal roots independently',()=>{
    const a=nominalBody(historical.nominal_preview_input);
    const b=nominalBody(expanded.nominal_preview_input);
    assert.notEqual(historical.foundation.expected_source_root,expanded.foundation.expected_source_root);
    assert.equal(a.bones.length,1);
    assert.equal(b.bones.length,2);
    assert.equal(b.physicalPoseVerified,false);
});

test('missing source RPY remains an omitted branch in original consumer',()=>{
    const b=nominalBody(partial.nominal_preview_input);
    assert.equal(b.state,'partial');
    assert.equal(b.bones.length,0);
    assert.deepEqual(b.omitted,[{jointId:'axis_a',reason:'missing_transform'}]);
    assert.equal(b.physicalPoseVerified,false);
});

test('archive SHA-256 remains distinct from canonical root and model identity',()=>{
    const raw=readFileSync(join(folder,'reference.rgd'));
    assert.equal(digest(raw),historical.visual.archive_review.archive_raw_sha256);
    assert.notEqual(digest(raw),historical.foundation.expected_source_root);
    assert.equal(historical.nominal_preview_contract.archive_model_id,null);
    assert.equal(historical.console_imported_model_issued,false);
});

// Only the designated Rust job supplies this actual importer output.
if(process.env.CONSOLE_BODY_FIXTURE_JSON){
    test('actual Console Rust importer of exact archive agrees with E.2 adapter and existing TS consumer',()=>{
        const model=JSON.parse(readFileSync(process.env.CONSOLE_BODY_FIXTURE_JSON,'utf8'));
        const raw=readFileSync(join(folder,'reference.rgd'));
        assert.equal(model.source_sha256,digest(raw));
        assert.equal(model.model_id,'rgd-'+digest(raw).slice(7,27));
        assert.equal(model.integrity_state,'canonical_not_verified');
        const preview={
            links:model.links.map(x=>({id:x.id})),
            joints:model.joints.map(x=>({
                id:x.id,joint_type:x.joint_type,parent_link:x.parent_link,child_link:x.child_link,
                origin_xyz_m:x.origin_xyz_m,origin_rpy_rad:x.origin_rpy_rad
            }))
        };
        assert.deepEqual(preview,historical.nominal_preview_input);
        assert.deepEqual(nominalBody(model),nominalBody(historical.nominal_preview_input));
        assert.equal(nominalBody(model).physicalPoseVerified,false);
    });
}
