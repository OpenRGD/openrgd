"""Transport-neutral candidate service wire ABI. No local authority or IO."""
from pathlib import Path
from jsonschema import Draft202012Validator
from referencing import Resource
from proposal import parse,digest,encode_proposal,ProposalError
from planning_contract import REGISTRY as PLANNING_REGISTRY,validate_discovery,validate_lock,PlanningError,key

ROOT=Path(__file__).resolve().parent
SCHEMA=parse((ROOT/"schemas/manager-service.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
REGISTRY=PLANNING_REGISTRY.with_resource(SCHEMA["$id"],Resource.from_contents(SCHEMA))
MAX_FRAME=65536
METHODS=("manager.describe","discovery.list","discovery.status","jobs.list","jobs.get","lifecycle.status","planning.preview")
REQUIRED_METHODS=tuple(m for m in METHODS if m!="planning.preview")
ERRORS=("NOT_FOUND","SOURCE_UNAVAILABLE","BACKEND_UNAVAILABLE","PLAN_REJECTED","CATALOG_CHANGED","RESPONSE_LIMIT","INTERNAL_ERROR")

class ABIError(ValueError):pass

def need(ok,code):
    if not ok:raise ABIError(code)

def checked(kind,value):
    val=Draft202012Validator({"$ref":SCHEMA["$id"]+"#/$defs/"+kind},registry=REGISTRY)
    need(val.is_valid(value),"ABI_SHAPE")
    return value

def decode(kind,raw):
    try:
        need(type(raw) is bytes and 0<len(raw)<=MAX_FRAME,"ABI_FRAME_LIMIT")
        return checked(kind,parse(raw))
    except ProposalError as e:raise ABIError("ABI_JSON") from e

def request(request_id,method,params):
    raw=encode_proposal({"schema_version":"openrgd.manager-service-request.v0.1-candidate",
        "abi_version":"0.1.0","request_id":request_id,"method":method,"params":params,
        "grants_authority":False})
    decode("Request",raw)
    return raw

def response(request_raw,instance_id,*,result=None,error=None):
    req=decode("Request",request_raw)
    raw=encode_proposal({"schema_version":"openrgd.manager-service-response.v0.1-candidate",
        "abi_version":"0.1.0","request_id":req["request_id"],"method":req["method"],
        "request_sha256":digest(request_raw),"service_instance_id":instance_id,
        "status":"OK" if error is None else "ERROR","result":result,
        "error":None if error is None else {"code":error},"grants_authority":False})
    validate_response(request_raw,raw)
    return raw

def validate_response(request_raw,response_raw):
    q=decode("Request",request_raw);r=decode("Response",response_raw)
    need(r["request_id"]==q["request_id"] and r["method"]==q["method"]
         and r["request_sha256"]==digest(request_raw),"ABI_REQUEST_BINDING")
    if r["status"]=="ERROR":return r
    result=r["result"];params=q["params"];method=q["method"]
    try:
        if method=="manager.describe":
            need(result["methods"]==sorted(set(result["methods"])) and set(REQUIRED_METHODS)<=set(result["methods"]),
                 "ABI_METHOD_SET")
            sources=result["discovery_sources"]
            need(sources==sorted(set(sources)) and "LEGACY_LOCAL" in sources,"ABI_SOURCE_SET")
            need(("CATALOG_PREVIEW" in sources)==(result["preview_snapshot_sha256"] is not None)
                 and ("planning.preview" in result["methods"])==("CATALOG_PREVIEW" in sources),"ABI_PREVIEW_CAPABILITY")
        elif method in ("discovery.list","discovery.status"):
            need(result["source_kind"]==params["source_kind"],"ABI_DISCOVERY_SOURCE")
            if method=="discovery.list":d=result
            else:
                need(key(result["entry"])==key(params),"ABI_RELEASE_BINDING")
                d={"schema_version":"openrgd.module-discovery.v0.1-candidate",
                   "source_kind":result["source_kind"],"catalog_scope":result["catalog_scope"],
                   "source_sha256":result["source_sha256"],"entries":[result["entry"]],
                   "runtime_evaluated":False,"installable":False,"grants_authority":False}
            validate_discovery(encode_proposal(d))
        elif method=="jobs.list":
            ids=[j["job_id"] for j in result["jobs"]]
            need(ids==sorted(set(ids)) and len(ids)<=params["limit"],"ABI_JOB_PAGE")
            need(params["after_job_id"] is None or all(i>params["after_job_id"] for i in ids),"ABI_JOB_CURSOR")
            nxt=result["next_after_job_id"]
            need(nxt is None or (len(ids)==params["limit"] and nxt==ids[-1]),"ABI_JOB_CURSOR")
        elif method=="jobs.get":
            need(result["job_id"]==params["job_id"],"ABI_JOB_BINDING")
        elif method=="lifecycle.status":
            need(key(result)==key(params),"ABI_RELEASE_BINDING")
        elif method=="planning.preview":
            lock_raw=encode_proposal(result["lock"]);lock=validate_lock(lock_raw)
            need(result["lock_sha256"]==digest(lock_raw)
                 and lock["catalog_scope"]["catalog_sha256"]==params["catalog_sha256"]
                 and lock["plan_request_sha256"]==digest(encode_proposal(params["request"])),"ABI_LOCK_BINDING")
            need(lock["roots"]==sorted(params["request"]["roots"],key=key),"ABI_LOCK_ROOTS")
    except PlanningError as e:raise ABIError("ABI_RESULT_CONTRACT") from e
    return r
