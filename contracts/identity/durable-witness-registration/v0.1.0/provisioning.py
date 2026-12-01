"""Private provisioning reviewer only; do not install on witness data path."""
from minimal_configuration import r,c,d,p,need,digest,ref,canonical,common,registry_policy,validate_config,verify_genesis

def compile_configuration(*,registry_policy_raw,expected_registry_policy_sha256,utc_bounds,
                          statement_policy_raw,expected_statement_policy_sha256,pins,material,
                          registration_raw,expected_registration_sha256,acceptance_raw,
                          expected_acceptance_sha256,initial_checkpoint_raw):
    # Actual unchanged 3A.3.1 verification, not a copied acceptance decision.
    book=r.RegistrationBook(registry_policy_raw=registry_policy_raw,
        expected_registry_policy_sha256=expected_registry_policy_sha256,utc_bounds=utc_bounds)
    result=book.register(statement_policy_raw=statement_policy_raw,
        expected_statement_policy_sha256=expected_statement_policy_sha256,pins=pins,material=material,
        registration_raw=registration_raw,expected_registration_sha256=expected_registration_sha256,
        acceptance_raw=acceptance_raw,expected_acceptance_sha256=expected_acceptance_sha256,
        initial_checkpoint_raw=initial_checkpoint_raw)
    need(result["status"]=="REGISTRATION_EVIDENCE_MATCH_ONLY" and
         result["registration_signatures_verified"] is True and result["disclosure_authorized"] is False,
         "PROVISIONING_REVIEW_REQUIRED")
    entry=next(iter(book._entries.values()))
    policy=registry_policy(registry_policy_raw,expected_registry_policy_sha256)
    statement,lane=c._policy(statement_policy_raw,expected_statement_policy_sha256,pins,material)
    cp=d._checkpoint(initial_checkpoint_raw,lane)
    row={**common("MinimalWitnessConfiguration"),"registry_policy_sha256":expected_registry_policy_sha256,
         "witness_ref":policy["witness_ref"],"retention_policy_ref":policy["retention_policy_ref"],
         "statement_policy_sha256":expected_statement_policy_sha256,
         "registration_ref":{"record_id":entry.registration_id,"sha256":entry.registration_sha256},
         "acceptance_ref":{"record_id":entry.acceptance_id,"sha256":entry.acceptance_sha256},
         "trust_domain":lane["domain"],
         **{k:lane[k] for k in ("anchor_ref","hierarchy_ref","receipt_ref","claim_ref")},
         "status_key":lane["status_key"],"scope":statement["witness"],
         "receipt_window":{"start_s":lane["receipt_window"][0],"end_s":lane["receipt_window"][1]},
         "scope_window":{"start_s":entry.start,"end_s":entry.end},
         "genesis_ref":ref(cp,initial_checkpoint_raw),"disclosure":"EXACT_SIGNED_CHECKPOINT_ONLY"}
    raw=canonical(row)
    validate_config(raw,digest(raw),policy,expected_registry_policy_sha256)
    verify_genesis(row,initial_checkpoint_raw)
    # Owner must convey and retain the expected digest independently.
    # This function does not sign it or establish trust in the recipient.
    return raw
