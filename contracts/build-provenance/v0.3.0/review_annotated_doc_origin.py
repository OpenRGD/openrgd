"""Verify the independently pinned public annotated-doc publisher proof."""
import json
from pathlib import Path
import sys
from urllib.request import urlopen

from proposal import digest, encode_proposal as encode, parse
import dependency_origin

FILENAME="annotated_doc-0.0.4-py3-none-any.whl"
RAW_PROOF_SHA="sha256:3f8e3311a4180646fbaa823e670b5eb8497c2c548df2926ef8d20744f61dcc1f"
WHEEL_SHA="sha256:571ac1dc6991c450b25a9c2d84a3705e2ae7a53467b5d111c24fa8baabbed320"
# The source repository ID, tag commit and publishing workflow were read
# independently from GitHub, not inferred from the proof's publisher JSON.
PIN=dict(filename=FILENAME, subject=FILENAME, wheel_sha256=WHEEL_SHA,
         repository="fastapi/annotated-doc", repository_id="1079997638",
         revision="a6b2d3869f24c9c04cd7c024e59ccec3e5422a56",
         ref="refs/tags/0.0.4", workflow="publish.yml")


def main():
    directory=Path(sys.argv[1])
    raw=(directory/FILENAME).read_bytes()
    if digest(raw)!=WHEEL_SHA:
        raise ValueError("ANNOTATED_DOC_WHEEL_PIN")
    with urlopen("https://pypi.org/integrity/annotated-doc/0.0.4/"+FILENAME+"/provenance",timeout=20) as response:
        proof=response.read(65537)
    if len(proof)>65536 or digest(proof)!=RAW_PROOF_SHA:
        raise ValueError("ANNOTATED_DOC_PROOF_PIN")
    canonical=encode(parse(proof))
    pin={**PIN,"provenance_sha256":digest(canonical)}
    reviewed=dependency_origin.inspect_publishers({FILENAME:raw},[pin],{FILENAME:canonical})
    if len(reviewed["verified"])!=1 or reviewed["missing"]:
        raise ValueError("ANNOTATED_DOC_ORIGIN_REVIEW")
    # This is deliberately one verified external wheel, never a full closure.
    result=dict(scope="ONE_EXTERNAL_PUBLISHER_REVIEW",publisher=PIN,
                proof_sha256=pin["provenance_sha256"],review=reviewed,
                closure_publishers_verified=False,publication_committed=False,installable=False)
    (directory/"annotated-doc.provenance.json").write_bytes(canonical)
    (directory/"annotated-doc.origin-review.json").write_bytes(encode(result))
    print("PROFILE_ANNOTATED_DOC_PUBLISHER_PASS",json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
