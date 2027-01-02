"""Focused detached review tests on existing Core APIs; no robot or private source."""
from __future__ import annotations
import copy
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

import review as R

M="manifest.jsonc"
K="00_core/kernel.jsonc"
D="01_foundation/description.jsonc"
S="rgd_schema.jsonc"
O="02_operation/safety_critical.jsonc"

class Tests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.spec=self.root/"spec"
        self.spec.mkdir()
        self.put(M,{"meta_group":{"integrity_hash_str":"sha256:"+"0"*64,
            "integrity_profile_str":R.source.PROFILE,"rgd_standard_version_semver_str":"0.2.0",
            "kernel_ref_str":K,"rgd_schema_ref_str":S}})
        self.put(K,{"meta_group":{"id":"fixture"},"module_loading_order_list":[D]})
        self.put(S,{"description":"fixture meta-schema"})
        self.put(D,{"joint_topology_map":{"joint_a":{}},"sensors_mounting_map":{},"actuators_topology_map":{}})
        self.put(O,{"example_only":"unqualified template"})
        R.source.canonical.update_manifest_integrity(self.spec)
        self.conformance={"schema_version":"openrgd.source-conformance-profile.v0.1-candidate",
            "profile_id":"org.example.detached-review","profile_version":"0.1.0","standard_version":"0.2.0",
            "rule_profile":"OPENRGD_STATIC_REFERENCE_RULES_V0.1_CANDIDATE",
            "inventory_policy":"EXPLICIT_CLASSIFICATION_REQUIRED",
            "components":[{"path":p,"applicability":"REQUIRED" if p in (M,K,D,S) else "OPTIONAL",
                          "rationale":"Synthetic selected policy"} for p in (M,K,D,S,O)]}
        self.conformance_raw=R.encoded(self.conformance)
        self.archive=self.root/"fixture.zip"
        self.pack()
        self.p={"schema_version":R.VERSION,"profile_id":"org.example.declaration-review","profile_version":"0.1.0",
            "source_archive_sha256":R.source.sha(self.archive.read_bytes()),
            "source_conformance_profile_sha256":R.source.sha(self.conformance_raw),
            "declarations":[self.annotation(D,"source_derived_nominal","declared_applicable"),
                            self.annotation(O,"reference_material","reference_only")]}

    def put(self,path,value):
        f=self.spec/path
        f.parent.mkdir(parents=True,exist_ok=True)
        f.write_bytes(R.encoded(value))

    def pack(self):
        with zipfile.ZipFile(self.archive,"w",zipfile.ZIP_DEFLATED) as z:
            for f in sorted(self.spec.rglob("*")):
                if f.is_file():z.write(f,"fixture/spec/"+f.relative_to(self.spec).as_posix())

    def annotation(self,path,role,app):
        return {"path":path,"raw_sha256":R.source.sha((self.spec/path).read_bytes()),
                "origin":role,"applicability":app,"basis":"Synthetic reviewer attribution"}

    def ref(self,path=D,pointer="/joint_topology_map/joint_a"):
        return {"kind":"source_field","path":path,"pointer":pointer,
                "raw_sha256":R.source.sha((self.spec/path).read_bytes())}

    def call(self,p=None,conformance_raw=None,expected=None):
        raw=R.encoded(self.p if p is None else p)
        return R.review_archive(self.archive,self.conformance_raw if conformance_raw is None else conformance_raw,
                                raw,expected_review_sha256=R.source.sha(raw) if expected is None else expected)

    def test_existing_core_conformance_and_unreviewed(self):
        original=self.archive.read_bytes()
        result=self.call()
        self.assertEqual(self.call(),result)
        self.assertEqual(result["source_conformance"]["source_assessment"]["integrity_status"],"MATCH")
        self.assertTrue(result["source_scoped_checks_pass"])
        self.assertEqual(result["declared_kernel_selection"]["kernel"],"REFERENCES_PRESENT")
        self.assertEqual(result["intended_use_state"],"NOT_DECLARED")
        self.assertEqual(result["functions"],[])
        rows={r["path"]:r for r in result["declarations"]}
        self.assertEqual(rows[O]["origin"],"reference_material")
        self.assertEqual(rows[M]["origin"],"unreviewed")
        self.assertEqual(rows[D]["qualification"],"NOT_ESTABLISHED")
        for field in ("grants_authority","actuation_enabled","profile_governance_accepted","legal_conformity_assessed"):
            self.assertIs(result[field],False)
        self.assertEqual(self.archive.read_bytes(),original)

    def test_legacy_not_resealed_or_promoted(self):
        m=json.loads((self.spec/M).read_bytes())
        m["meta_group"].pop("integrity_profile_str")
        m["meta_group"]["integrity_hash_str"]="legacy-placeholder"
        self.put(M,m);self.pack()
        self.p["source_archive_sha256"]=R.source.sha(self.archive.read_bytes())
        result=self.call()
        self.assertFalse(result["source_scoped_checks_pass"])
        self.assertIsNone(result["source_conformance"]["source_assessment"]["source_index"])
        self.assertEqual(len(result["declarations"]),5)
        self.assertEqual(result["declared_kernel_selection"]["kernel"],"REFERENCES_PRESENT")

    def test_optional_groups_and_exact_field_references(self):
        ref=self.ref()
        self.p["intended_use"]={"tasks":["Fixture inspection"],"excluded_uses":["Other tasks"],
            "operating_modes":[{"id":"review","description":"Documentary mode"}],
            "application_boundary":"Fixture only","environment":"Test fixture",
            "human_interaction":"Not part of this fixture","references":[ref]}
        self.p["safety_functions"]=[{"id":"fixture-function","subjects":[ref],"modes":["review"],
            "trigger":"Declared trigger","safe_state":"Declared target state",
            "response_constraints":[ref],"restart_conditions":"Declared condition","dependencies":[ref]}]
        result=self.call()
        self.assertEqual(result["intended_use_state"],"DECLARED_ONLY")
        self.assertEqual(result["functions"][0]["declaration_state"],"DECLARED_ONLY")
        self.assertEqual(result["functions"][0]["implementation_qualification"],"NOT_ESTABLISHED")
        self.assertTrue(all(x["state"]=="LOCAL_DECLARATION_REFERENCE_MATCH" for x in result["reference_results"]))
        self.assertFalse(result["actuation_enabled"])

    def test_partial_and_unresolved_references(self):
        external={"kind":"owner_record","namespace":"org.example","record_kind":"test-record",
                  "revision":"1","digest_profile":"example-sha256","digest":"sha256:"+"1"*64}
        self.p["safety_functions"]=[{"id":"partial","description":"Review only",
            "subjects":[self.ref(O,"/example_only"),self.ref(D,"/missing"),external,
                        {**self.ref(),"raw_sha256":"sha256:"+"2"*64}]}]
        result=self.call()
        self.assertEqual(result["functions"][0]["declaration_state"],"PARTIAL_OR_UNRESOLVED")
        self.assertIn("trigger",result["functions"][0]["unspecified_fields"])
        self.assertEqual([x["state"] for x in result["reference_results"]],
            ["REFERENCE_ONLY","POINTER_MISSING","OWNER_RESOLUTION_NOT_EXECUTED","TARGET_DIGEST_MISMATCH"])

    def test_explicit_external_pins(self):
        for field in ("source_archive_sha256","source_conformance_profile_sha256"):
            p=copy.deepcopy(self.p);p[field]="sha256:"+"0"*64
            with self.assertRaises(R.ReviewError):self.call(p)
        with self.assertRaisesRegex(R.ReviewError,"REVIEW_PIN_MISMATCH"):
            self.call(expected="sha256:"+"0"*64)
        p=copy.deepcopy(self.p);p["declarations"][0]["raw_sha256"]="sha256:"+"0"*64
        with self.assertRaisesRegex(R.ReviewError,"DECLARATION_PIN_MISMATCH"):self.call(p)

    def test_reference_only_cannot_claim_applicable_or_override_policy(self):
        p=copy.deepcopy(self.p);p["declarations"][1]["applicability"]="declared_applicable"
        with self.assertRaisesRegex(R.ReviewError,"REVIEW_SCHEMA"):self.call(p)
        policy=copy.deepcopy(self.conformance)
        next(x for x in policy["components"] if x["path"]==D)["applicability"]="NOT_APPLICABLE"
        raw=R.encoded(policy);p=copy.deepcopy(self.p);p["source_conformance_profile_sha256"]=R.source.sha(raw)
        with self.assertRaisesRegex(R.ReviewError,"DECLARATION_POLICY_CONFLICT"):self.call(p,raw)

    def test_no_hidden_qualification_or_history_fields(self):
        for fields in ({"actuation_enabled":True},{"chronons":[]},{"legal_conformity":True}):
            with self.assertRaisesRegex(R.ReviewError,"REVIEW_SCHEMA"):self.call({**self.p,**fields})
        p=copy.deepcopy(self.p);p["safety_functions"]=[{"id":"one","description":"fixture","achieved_pl":"D"}]
        with self.assertRaisesRegex(R.ReviewError,"REVIEW_SCHEMA"):self.call(p)
        p=copy.deepcopy(self.p);p["safety_functions"]=[{"id":"one","modes":["missing"]}]
        with self.assertRaisesRegex(R.ReviewError,"UNKNOWN_MODE_REFERENCE"):self.call(p)
        p=copy.deepcopy(self.p);p["declarations"].append(copy.deepcopy(p["declarations"][0]))
        with self.assertRaises(R.ReviewError):self.call(p)

    def test_prior_unresolved_dependency_remains(self):
        self.put(K,{"meta_group":{"id":"fixture"},"module_loading_order_list":[D,"01_foundation/missing.jsonc"]})
        R.source.canonical.update_manifest_integrity(self.spec);self.pack()
        self.p["source_archive_sha256"]=R.source.sha(self.archive.read_bytes())
        r=self.call()
        self.assertFalse(r["source_scoped_checks_pass"])
        self.assertEqual(r["declared_kernel_selection"]["kernel"],"MISSING_MODULES")
        self.assertTrue(any(x["status"]!="RESOLVED" for x in r["source_conformance"]["references"]))
        self.assertFalse(r["grants_authority"])

if __name__=="__main__":
    unittest.main(verbosity=2)
