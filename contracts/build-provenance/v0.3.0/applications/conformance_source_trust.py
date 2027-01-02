"""Real 4K wheel source correspondence and refusal; no external build."""
import json
import os
from pathlib import Path
import sys
import unittest

import application_source_trust as trust
from proposal import digest, parse
from rebuild import HERE, SELECTION, MATERIALS

WORK=Path(os.environ["APP_WORK"])
SOURCE=Path(sys.argv[1])
PIN=sys.argv[2]
OUT=Path(sys.argv[3])


def inputs():
    source_raw=(HERE/"profile-9-source-selection.json").read_bytes()
    rows=trust.selection(source_raw,PIN)["sources"]
    return dict(source_selection_raw=source_raw,source_selection_sha256=PIN,
        repositories={r["filename"]:SOURCE/r["filename"]/"repo" for r in rows},
        index_observations={r["filename"]:(SOURCE/r["filename"]/"index.json").read_bytes() for r in rows},
        materials=(WORK/"materials.json").read_bytes(),materials_sha256=MATERIALS,
        selection_raw=(HERE/"profile-9.json").read_bytes(),selection_sha256=SELECTION,
        lock=(WORK/"requirements.lock").read_bytes(),
        wheels={p.name:p.read_bytes() for p in (WORK/"wheelhouse").glob("*.whl")})


class SourceTrust(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs=inputs()
        cls.report=trust.review(**cls.inputs)

    def test_exact_sources_and_opaque_held_document(self):
        report=parse(self.report)
        self.assertEqual(len(report["rows"]),7)
        self.assertTrue(all(r["index"]["index_wheel_matched"] for r in report["rows"]))
        for row in report["rows"]:
            self.assertGreater(row["compared_count"],0)
            self.assertFalse(row["publisher_verified"] or row["original_build_verified"] or row["alternative_owner_approval"])
            print("APPLICATION_SOURCE_RESULT",row["filename"],row["matched_count"],row["compared_count"],
                  json.dumps(row["differences"],sort_keys=True),json.dumps(row["notices"],sort_keys=True))
        self.assertTrue(report["held_documents"])
        self.assertIs(report["held_documents_admitted"],False)
        for flag in ("registry_admitted","publication_committed","installable","grants_authority"):
            self.assertIs(report[flag],False)
        OUT.mkdir(parents=True,exist_ok=True)
        (OUT/"source-review.json").write_bytes(self.report)
        (OUT/"source-selection.json").write_bytes(self.inputs["source_selection_raw"])
        for name,raw in self.inputs["index_observations"].items():
            (OUT/(name+".pypi.json")).write_bytes(raw)
        print("APPLICATION_SOURCE_CORRESPONDENCE",report["matched_payloads"],7,digest(self.report))

    def test_wrong_pins_and_index_are_refused(self):
        with self.assertRaisesRegex(ValueError,"SOURCE_TRUST_SELECTION_PIN"):
            trust.review(**dict(self.inputs,source_selection_sha256=digest(b"wrong")))
        row=trust.selection(self.inputs["source_selection_raw"],PIN)["sources"][0]
        raw=self.inputs["index_observations"][row["filename"]]
        doc=json.loads(raw)
        for r in doc["urls"]:
            if r["filename"]==row["filename"]:
                r["digests"]["sha256"]="0"*64
        with self.assertRaisesRegex(ValueError,"SOURCE_TRUST_INDEX_MISMATCH"):
            trust.observe_index(json.dumps(doc).encode(),row,len(self.inputs["wheels"][row["filename"]]))
        with self.assertRaisesRegex(ValueError,"SOURCE_TRUST_SCOPE"):
            trust.review(**dict(self.inputs,repositories={}))


if __name__=="__main__":
    unittest.main(argv=[sys.argv[0]],verbosity=2)
