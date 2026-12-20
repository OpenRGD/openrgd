"""Independent wire fixtures, no transport or authentication claim."""
from copy import deepcopy
import unittest
from proposal import digest,encode_proposal,parse
from planning_fixture import A,B,fixture_lock,fixture_catalog,fixture_request
from planning_contract import catalog_scope
from service_contract import ABIError,METHODS,REQUIRED_METHODS,request,response,validate_response,decode

RID="a"*32
SID="b"*32
D="sha256:"+"c"*64

def job(jid="c"*32):
    return {"schema_version":"openrgd.local-install-job.v0.1-candidate",
            "job_id":jid,"module_id":A[0],"module_version":A[1],"mode":"source_only",
            "plan_sha256":D,"state":"QUEUED","reason":"EXPLICIT_SUBMISSION",
            "event_sequence":1,"receipt_sha256":None,"auto_retry":False,"grants_authority":False}

def life():
    return {"schema_version":"openrgd.local-lifecycle-status.v0.1-candidate",
        "module_id":A[0],"module_version":A[1],"compatibility":"unknown",
        "installation":"present","integrity":"verified_local","activation":"enabled",
        "execution":"unknown","health":"unknown","binary_sha256":D,"run_id":None,
        "execution_scope":"TRUSTED_PASSIVE_ADAPTER_DIRECT_CHILD","provider_binary_execution_verified":False,
        "recovery_required":False,"operational_status":"NOT_ESTABLISHED","auto_start":False,
        "physical_operation_verified":False,"actuation_enabled":False,"grants_authority":False}

def describe():
    return {"schema_version":"openrgd.manager-service-description.v0.1-candidate",
        "abi_version":"0.1.0","maturity":"candidate","mode":"READ_ONLY",
        "methods":sorted(REQUIRED_METHODS),"discovery_sources":["LEGACY_LOCAL"],
        "preview_snapshot_sha256":None,"max_frame_bytes":65536,
        "mutation_supported":False,"auto_retry":False,"grants_authority":False}

def discovery():
    return {"schema_version":"openrgd.module-discovery.v0.1-candidate","source_kind":"LEGACY_LOCAL",
        "catalog_scope":None,"source_sha256":D,"entries":[{
            "module_id":A[0],"module_version":A[1],"display_name":"Example","catalog_state":"LEGACY_CANDIDATE",
            "declaration_sha256":D,"functional_roles":None,"dependencies":None,"artifact":None,
            "local_status":{"compatibility":"unknown","installation":"present","integrity":"verified_local",
                            "activation":"unknown","execution":"unknown","health":"unknown","binary_sha256":D},
            "installable":False,"grants_authority":False}],
        "runtime_evaluated":False,"installable":False,"grants_authority":False}

class Tests(unittest.TestCase):
    def ok(self,method,params,result):
        q=request(RID,method,params)
        raw=response(q,SID,result=result)
        self.assertEqual(validate_response(q,raw)["result"],result)
        return q,raw
    def test_describe_and_exact_request_commitment(self):
        q,r=self.ok("manager.describe",{},describe())
        self.assertEqual(parse(r)["request_sha256"],digest(q))
        self.assertEqual(parse(r)["service_instance_id"],SID)
        with self.assertRaisesRegex(ABIError,"ABI_REQUEST_BINDING"):validate_response(q+b" ",r)
    def test_unknown_method_version_mutation_or_extra_params(self):
        for method in ("install","jobs.run","lifecycle.start","execute","unknown"):
            with self.subTest(method=method),self.assertRaises(ABIError):request(RID,method,{})
        q=parse(request(RID,"manager.describe",{}))
        for bad in ({**q,"abi_version":"0.2.0"},{**q,"params":{"prefix":"/private"}},
                    {**q,"grants_authority":True}):
            with self.assertRaises(ABIError):decode("Request",encode_proposal(bad))
    def test_strict_parser_and_size(self):
        for raw in (b'{"x":1,"x":2}',b'x'*65537,b'',b'{"x":NaN}',b'{"x":"\\ud800"}'):
            with self.subTest(raw=raw[:30]),self.assertRaises(ABIError):decode("Request",raw)
    def test_discovery_source_and_exact_item(self):
        d=discovery()
        self.ok("discovery.list",{"source_kind":"LEGACY_LOCAL"},d)
        row={"source_kind":d["source_kind"],"catalog_scope":None,"source_sha256":D,"entry":d["entries"][0]}
        self.ok("discovery.status",{"source_kind":"LEGACY_LOCAL","module_id":A[0],"module_version":A[1]},row)
        with self.assertRaisesRegex(ABIError,"ABI_DISCOVERY_SOURCE"):
            self.ok("discovery.list",{"source_kind":"CATALOG_PREVIEW"},d)
        with self.assertRaisesRegex(ABIError,"ABI_RELEASE_BINDING"):
            self.ok("discovery.status",{"source_kind":"LEGACY_LOCAL","module_id":B[0],"module_version":B[1]},row)
    def test_no_invented_legacy_dependencies(self):
        d=discovery();d["entries"][0]["dependencies"]=[]
        with self.assertRaises(ABIError):self.ok("discovery.list",{"source_kind":"LEGACY_LOCAL"},d)
    def test_job_reason_receipt_binding(self):
        j=job();self.ok("jobs.get",{"job_id":j["job_id"]},j)
        with self.assertRaisesRegex(ABIError,"ABI_JOB_BINDING"):
            self.ok("jobs.get",{"job_id":"d"*32},j)
        for change in ({"state":"SUCCEEDED"},{"reason":"RECEIPT_VERIFIED"},{"receipt_sha256":D},{"auto_retry":True}):
            with self.subTest(change=change),self.assertRaises(ABIError):
                self.ok("jobs.get",{"job_id":j["job_id"]},{**j,**change})
    def test_job_cursor_and_limit(self):
        params={"after_job_id":"b"*32,"limit":2}
        page={"jobs":[job("c"*32),job("d"*32)],"next_after_job_id":"d"*32}
        self.ok("jobs.list",params,page)
        for bad in ({**page,"jobs":list(reversed(page["jobs"]))},{**page,"next_after_job_id":"c"*32},
                    {**page,"jobs":[job("a"*32),job("d"*32)]}):
            with self.assertRaises(ABIError):self.ok("jobs.list",params,bad)
        with self.assertRaises(ABIError):request(RID,"jobs.list",{"after_job_id":None,"limit":33})
    def test_lifecycle_no_probe_or_grant(self):
        params={"module_id":A[0],"module_version":A[1]};l=life()
        self.ok("lifecycle.status",params,l)
        for bad in ({**l,"health":"healthy"},{**l,"actuation_enabled":True},{**l,"execution":"running"},
                    {**l,"recovery_required":True},{**l,"binary_sha256":None}):
            with self.assertRaises(ABIError):self.ok("lifecycle.status",params,bad)
        with self.assertRaises(ABIError):request(RID,"lifecycle.status",{**params,"probe":True})
    def test_preview_lock_commitments(self):
        graph={A:[B],B:[]};lock=fixture_lock(graph,[A],[B,A])
        q=fixture_request([A]);lock["plan_request_sha256"]=digest(encode_proposal(q))
        params={"catalog_sha256":lock["catalog_scope"]["catalog_sha256"],"request":q}
        result={"lock":lock,"lock_sha256":digest(encode_proposal(lock))}
        self.ok("planning.preview",params,result)
        with self.assertRaisesRegex(ABIError,"ABI_LOCK_BINDING"):
            self.ok("planning.preview",params,{**result,"lock_sha256":D})
        with self.assertRaisesRegex(ABIError,"ABI_LOCK_BINDING"):
            self.ok("planning.preview",{**params,"catalog_sha256":D},result)
    def test_describe_optional_preview_consistency(self):
        d=describe();d.update(discovery_sources=["CATALOG_PREVIEW","LEGACY_LOCAL"],preview_snapshot_sha256=D)
        with self.assertRaisesRegex(ABIError,"ABI_PREVIEW_CAPABILITY"):self.ok("manager.describe",{},d)
        d["methods"]=sorted(METHODS);self.ok("manager.describe",{},d)
    def test_error_fixed_shape_and_correlation(self):
        q=request(RID,"manager.describe",{})
        raw=response(q,SID,error="BACKEND_UNAVAILABLE")
        r=validate_response(q,raw);self.assertEqual(r["status"],"ERROR")
        self.assertIsNone(r["result"])
        with self.assertRaises(ABIError):response(q,SID,error="/private/path")
        r["error"]["message"]="secret"
        with self.assertRaises(ABIError):validate_response(q,encode_proposal(r))
    def test_response_method_and_id_swap(self):
        q=request(RID,"manager.describe",{});r=parse(response(q,SID,result=describe()))
        for change in ({"request_id":"e"*32},{"method":"jobs.get"},{"request_sha256":D}):
            with self.assertRaises(ABIError):validate_response(q,encode_proposal({**r,**change}))

if __name__=="__main__":unittest.main(verbosity=2)
