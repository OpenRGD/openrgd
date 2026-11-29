"""Shared planning wire semantics. No resolver policy owner, IO or trust client."""
from pathlib import Path
from heapq import heappush,heappop

from jsonschema import Draft202012Validator
from referencing import Resource
from proposal import parse,digest,encode_proposal,ProposalError
from catalog_contract import REGISTRY as CATALOG_REGISTRY

ROOT=Path(__file__).resolve().parent
SCHEMA=parse((ROOT/"schemas/module-planning.schema.json").read_bytes())
Draft202012Validator.check_schema(SCHEMA)
REGISTRY=CATALOG_REGISTRY.with_resource(SCHEMA["$id"],Resource.from_contents(SCHEMA))

class PlanningError(ValueError):
    """Fixed planning diagnostic; no partial successful lock."""

def require(ok,code):
    if not ok:raise PlanningError(code)

def checked(kind,value):
    validator=Draft202012Validator({"$ref":SCHEMA["$id"]+"#/$defs/"+kind},registry=REGISTRY)
    require(validator.is_valid(value),"PLANNING_SHAPE")
    return value

def decode(kind,raw):
    try:return checked(kind,parse(raw))
    except ProposalError as e:raise PlanningError("PLANNING_JSON") from e

def key(row):return row["module_id"],row["module_version"]

def key_record(k):return {"module_id":k[0],"module_version":k[1]}

def sorted_keys(rows):
    ks=[key(x) for x in rows]
    require(len(ks)==len(set(ks)),"DUPLICATE_RELEASE_KEY")
    return sorted(ks)

def one_version(keys):
    seen={}
    for module,version in keys:
        require(module not in seen or seen[module]==version,"MODULE_VERSION_CONFLICT")
        seen[module]=version

def canonical_order(graph):
    """Lexically tie-broken topological order, dependency before dependent."""
    require(all(d in graph for ds in graph.values() for d in ds),"LOCK_DEPENDENCY_MISSING")
    counts={k:len(ds) for k,ds in graph.items()}
    children={k:[] for k in graph}
    for k,ds in graph.items():
        for d in ds:children[d].append(k)
    ready=[]
    for k,n in counts.items():
        if n==0:heappush(ready,k)
    ordered=[]
    while ready:
        k=heappop(ready);ordered.append(k)
        for child in sorted(children[k]):
            counts[child]-=1
            if counts[child]==0:heappush(ready,child)
    require(len(ordered)==len(graph),"DEPENDENCY_CYCLE")
    return ordered

def catalog_scope(raw,catalog):
    return checked("CatalogScope",{"catalog_id":catalog["catalog_id"],
        "ledger_id":catalog["ledger_id"],"checkpoint":catalog["checkpoint"],
        "catalog_sha256":digest(raw)})

def validate_scope(scope):
    cp=scope["checkpoint"]
    require((scope["catalog_id"],scope["ledger_id"])==(cp["catalog_id"],cp["ledger_id"]),
            "PLANNING_SCOPE_MISMATCH")

def validate_discovery(raw):
    r=decode("DiscoveryReport",raw)
    keys=[key(x) for x in r["entries"]]
    require(keys==sorted(set(keys)),"DISCOVERY_KEYS_INVALID")
    if r["source_kind"]=="CATALOG_PREVIEW":
        validate_scope(r["catalog_scope"])
        require(r["source_sha256"]==r["catalog_scope"]["catalog_sha256"],"DISCOVERY_SCOPE_MISMATCH")
        # No local evidence in this preview profile.
        for entry in r["entries"]:
            require(all(entry["local_status"][k]=="unknown" for k in
                ("compatibility","installation","integrity","activation","execution","health"))
                and entry["local_status"]["binary_sha256"] is None,"PREVIEW_LOCAL_STATE_UNSUPPORTED")
    else:
        allowed={("absent","unknown"),("source_only","verified_local"),
                 ("present","verified_local"),("unknown","mismatch")}
        for entry in r["entries"]:
            s=entry["local_status"]
            require((s["installation"],s["integrity"]) in allowed and
                all(s[k]=="unknown" for k in ("compatibility","activation","execution","health")),
                "LEGACY_STATE_MISMATCH")
            require((s["binary_sha256"] is not None)==(s["installation"]=="present"),"LEGACY_BINARY_STATE_MISMATCH")
    return r

def validate_lock(raw):
    """Independent wire-level closure/order check, not catalog authentication."""
    r=decode("DeploymentLock",raw)
    validate_scope(r["catalog_scope"])
    roots=[key(x) for x in r["roots"]]
    require(roots==sorted(set(roots)),"LOCK_ROOT_ORDER")
    releases=r["releases"];keys=[key(x) for x in releases]
    require(len(keys)==len(set(keys)),"LOCK_DUPLICATE_RELEASE")
    one_version(keys)
    graph={}
    for entry in releases:
        ds=[key(d) for d in entry["dependencies"]]
        require(ds==sorted(set(ds)),"LOCK_DEPENDENCY_ORDER")
        graph[key(entry)]=ds
    require(all(k in graph for k in roots),"LOCK_ROOT_MISSING")
    # Check closure and cycles before reachability, then canonical order.
    ordered=canonical_order(graph)
    # Do not allow unrelated injected releases.
    reached=set();stack=list(roots)
    while stack:
        k=stack.pop()
        if k in reached:continue
        reached.add(k);stack.extend(graph[k])
    require(reached==set(keys),"LOCK_UNREACHABLE_RELEASE")
    require(ordered==keys,"LOCK_RELEASE_ORDER")
    return r

def lock_digest(raw):
    validate_lock(raw)
    return digest(raw)
