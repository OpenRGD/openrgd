"""Synthetic planning records for conformance, NOT authenticated releases."""
from proposal import digest,encode_proposal
from planning_contract import key_record,catalog_scope

CAT="org.example.catalog"
LID="00000000-0000-4000-8000-000000000001"
HOST="org.example.host"
D="sha256:"+"a"*64
A=("org.example.application","1.0.0")
B=("org.example.bridge","1.0.0")
C=("org.example.capture","1.0.0")
E=("org.example.evidence","1.0.0")

def fixture_catalog(graph,states=None):
    states={} if states is None else states
    entries=[];seq=0;last=None
    for k,deps in sorted(graph.items()):
        seq+=1
        sha=digest(encode_proposal({"test_fixture":key_record(k),"event":seq}))
        admission={"schema_version":"openrgd.release-admission-preview.v0.1-candidate",
            "catalog_id":CAT,"ledger_id":LID,**key_record(k),
            "admission_profile":"VERIFIED_WHEEL_REVIEW_PREVIEW",
            **{n:D for n in ("proposal_sha256","manifest_sha256","registry_review_sha256",
                "authority_context_sha256","provenance_review_sha256","builder_policy_sha256",
                "attestation_sha256","inspection_sha256")},
            "reservation_receipt_sha256":sha,"reservation_event_sequence":seq,
            "display_name":k[0],"functional_roles":["observability"],
            "dependencies":[key_record(x) for x in deps],
            "artifact":{"slot_id":"wheel","artifact_kind":"python_wheel","platform_profile":"py3-none-any",
                "media_type":"application/zip","filename":"fixture-1.0.0-py3-none-any.whl",
                "sha256":D,"size_bytes":10},
            "dependency_resolution_verified":False,"host_compatibility_verified":False,
            "runtime_evaluated":False,"publication_committed":False,"installable":False,"grants_authority":False}
        state=states.get(k,"RESERVED_CANDIDATE")
        if state!="RESERVED_CANDIDATE":
            seq+=1;last=digest(encode_proposal({"test_fixture":key_record(k),"event":seq,"state":state}))
        else:last=sha
        entries.append({"admission":admission,"state":state,"release_revision":1 if state=="RESERVED_CANDIDATE" else 2,
                        "state_event_sequence":seq,"state_receipt_sha256":last})
    return {"schema_version":"openrgd.catalog-preview.v0.1-candidate","catalog_id":CAT,"ledger_id":LID,
            "checkpoint":{"schema_version":"openrgd.release-ledger-checkpoint.v0.1-candidate",
                "catalog_id":CAT,"ledger_id":LID,"legacy_catalog_sha256":D,
                "event_sequence":seq,"event_sha256":last,"grants_authority":False},
            "entries":entries,"publication_committed":False,"installable":False,"grants_authority":False}

def fixture_host(**kw):
    return {"schema_version":"openrgd.manager-host-context.v0.1-candidate","host_id":HOST,
            "os":"linux","architecture":"aarch64","python_version":"3.12.0",
            "supported_wheel_tags":["py3-none-any"],"grants_authority":False,**kw}

def fixture_policy(keys,**kw):
    return {"schema_version":"openrgd.module-planning-policy.v0.1-candidate",
            "policy_id":"org.example.review.policy","policy_version":"0.1.0",
            "catalog_id":CAT,"ledger_id":LID,"host_id":HOST,"allow_preview_planning":True,
            "allowed_releases":[key_record(x) for x in keys],"max_modules":16,"grants_authority":False,**kw}

def fixture_request(keys):
    return {"schema_version":"openrgd.module-plan-request.v0.1-candidate",
            "roots":[key_record(x) for x in keys],"grants_authority":False}

def fixture_lock(graph,roots,order):
    # Deliberately independent fixture constructor, not the manager resolver.
    catalog=fixture_catalog(graph)
    by_key={(e["admission"]["module_id"],e["admission"]["module_version"]):e for e in catalog["entries"]}
    releases=[]
    for k in order:
        e=by_key[k];a=e["admission"]
        releases.append({**key_record(k),"admission_sha256":digest(encode_proposal(a)),
            "state_receipt_sha256":e["state_receipt_sha256"],"artifact":a["artifact"],
            "dependencies":[key_record(x) for x in sorted(graph[k])],
            "artifact_profile_check":"DECLARED_WHEEL_TAG_MATCH","host_compatibility_verified":False,
            "artifact_bytes_verified":False,"installable":False,"grants_authority":False})
    return {"schema_version":"openrgd.deployment-lock.v0.1-candidate","plan_profile":"EXACT_PREVIEW_GRAPH_V0.1_CANDIDATE",
        "catalog_scope":catalog_scope(encode_proposal(catalog),catalog),"host_id":HOST,
        "host_context_sha256":D,"planning_policy_sha256":D,"plan_request_sha256":D,
        "roots":[key_record(x) for x in sorted(roots)],"releases":releases,
        "module_dependency_graph_resolved":True,"package_dependencies_resolved":False,
        "host_compatibility_verified":False,"publication_committed":False,"runtime_evaluated":False,
        "installable":False,"grants_authority":False}
