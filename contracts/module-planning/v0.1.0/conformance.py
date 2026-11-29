"""Wire conformance; synthetic data only. Manager owns actual resolution."""
from copy import deepcopy
import json
import unittest
from proposal import digest,encode_proposal
from catalog_contract import validate_catalog
from planning_contract import ROOT,PlanningError,checked,decode,validate_lock,validate_discovery,canonical_order,lock_digest,key_record
from planning_fixture import CAT,LID,D,A,B,C,E,fixture_catalog,fixture_host,fixture_policy,fixture_request,fixture_lock

class ContractTests(unittest.TestCase):
    def setUp(self):
        self.graph={A:[B,C],B:[E],C:[E],E:[]}
        self.lock=fixture_lock(self.graph,[A],[E,B,C,A])
    def check(self,r):return validate_lock(encode_proposal(r))
    def test_candidate_flags(self):
        status=json.loads((ROOT/"STATUS.json").read_bytes())
        self.assertEqual(status["maturity"],"candidate")
        for k in ("accepted","normative","runtime_implemented","stable_release_allowed"):
            self.assertIs(status[k],False)
    def test_independent_fixture_is_valid_and_deterministic(self):
        c=fixture_catalog(self.graph);validate_catalog(encode_proposal(c),CAT,LID)
        raw=encode_proposal(self.lock)
        self.assertEqual(validate_lock(raw),self.lock)
        self.assertEqual(lock_digest(raw),digest(raw))
        self.assertEqual(canonical_order(self.graph),[E,B,C,A])
        self.assertEqual(canonical_order(dict(reversed(list(self.graph.items())))),[E,B,C,A])
    def test_root_order_and_duplicates(self):
        for roots in ([key_record(A),key_record(A)],[key_record(C),key_record(A)]):
            with self.subTest(roots=roots),self.assertRaises(PlanningError):
                self.check({**self.lock,"roots":roots})
    def test_missing_transitive_dependency(self):
        r=deepcopy(self.lock);r["releases"].pop(0)
        with self.assertRaisesRegex(PlanningError,"LOCK_DEPENDENCY_MISSING"):self.check(r)
    def test_wrong_topological_order_or_tie_break(self):
        r=deepcopy(self.lock);r["releases"][1],r["releases"][2]=r["releases"][2],r["releases"][1]
        with self.assertRaisesRegex(PlanningError,"LOCK_RELEASE_ORDER"):self.check(r)
    def test_cycle_and_unreachable_entry(self):
        r=deepcopy(self.lock);r["releases"][0]["dependencies"]=[key_record(A)]
        with self.assertRaisesRegex(PlanningError,"DEPENDENCY_CYCLE"):self.check(r)
        r=deepcopy(self.lock);r["releases"][-1]["dependencies"]=[key_record(B)]
        with self.assertRaisesRegex(PlanningError,"LOCK_UNREACHABLE_RELEASE"):self.check(r)
    def test_duplicate_release_and_version_conflict(self):
        for version in ("1.0.0","2.0.0"):
            r=deepcopy(self.lock);extra=deepcopy(r["releases"][0]);extra["module_version"]=version;r["releases"].append(extra)
            with self.subTest(version=version),self.assertRaises(PlanningError):self.check(r)
    def test_scope_mismatch(self):
        r=deepcopy(self.lock);r["catalog_scope"]["checkpoint"]["ledger_id"]="00000000-0000-4000-8000-000000000099"
        with self.assertRaisesRegex(PlanningError,"PLANNING_SCOPE_MISMATCH"):self.check(r)
    def test_no_positive_authority_or_compatibility(self):
        for field in ("installable","grants_authority","publication_committed","host_compatibility_verified","package_dependencies_resolved"):
            with self.subTest(field=field),self.assertRaises(PlanningError):self.check({**self.lock,field:True})
        r=deepcopy(self.lock);r["releases"][0]["artifact_bytes_verified"]=True
        with self.assertRaises(PlanningError):self.check(r)
    def test_exact_input_shapes_and_strict_parser(self):
        for kind,value in (("HostContext",fixture_host()),("PlanningPolicy",fixture_policy(self.graph)),("PlanRequest",fixture_request([A]))):
            self.assertEqual(decode(kind,encode_proposal(value)),value)
            with self.assertRaises(PlanningError):decode(kind,b'{"x":1,"x":2}')
            with self.assertRaises(PlanningError):checked(kind,{**value,"grants_authority":True})
        for version in ("latest","^1.0.0","*"):
            with self.assertRaises(PlanningError):checked("PlanRequest",fixture_request([(A[0],version)]))
    def test_discovery_legacy_unknowns_and_no_invented_metadata(self):
        e={**key_record(A),"display_name":"Example","catalog_state":"LEGACY_CANDIDATE",
           "declaration_sha256":D,"functional_roles":None,"dependencies":None,"artifact":None,
           "local_status":{"compatibility":"unknown","installation":"source_only","integrity":"verified_local",
               "activation":"unknown","execution":"unknown","health":"unknown","binary_sha256":None},
           "installable":False,"grants_authority":False}
        r={"schema_version":"openrgd.module-discovery.v0.1-candidate","source_kind":"LEGACY_LOCAL",
           "catalog_scope":None,"source_sha256":D,"entries":[e],"runtime_evaluated":False,
           "installable":False,"grants_authority":False}
        validate_discovery(encode_proposal(r))
        e["dependencies"]=[]
        with self.assertRaises(PlanningError):validate_discovery(encode_proposal(r))
    def test_preview_does_not_infer_local_state(self):
        c=fixture_catalog({A:[]});a=c["entries"][0]["admission"]
        e={**key_record(A),"display_name":a["display_name"],"catalog_state":"RESERVED_CANDIDATE",
           "declaration_sha256":digest(encode_proposal(a)),"functional_roles":a["functional_roles"],
           "dependencies":a["dependencies"],"artifact":a["artifact"],
           "local_status":{**{k:"unknown" for k in ("compatibility","installation","integrity","activation","execution","health")},
                           "binary_sha256":None},"installable":False,"grants_authority":False}
        scope=self.lock["catalog_scope"]
        r={"schema_version":"openrgd.module-discovery.v0.1-candidate","source_kind":"CATALOG_PREVIEW",
           "catalog_scope":scope,"source_sha256":scope["catalog_sha256"],"entries":[e],
           "runtime_evaluated":False,"installable":False,"grants_authority":False}
        validate_discovery(encode_proposal(r))
        e["local_status"]["installation"]="absent"
        with self.assertRaisesRegex(PlanningError,"PREVIEW_LOCAL_STATE_UNSUPPORTED"):validate_discovery(encode_proposal(r))

if __name__=="__main__":unittest.main(verbosity=2)
