"""Disposable acceptance build only. This module is never imported by the verifier."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import application_admission as admission
from proposal import digest
from provenance import need

HERE = Path(__file__).parent
SELECTION = "sha256:5fae1ea624a722dfdf47f369ba96a090fdc670e6b2610d843ee4f115b924efb0"
MATERIALS = "sha256:1a8c279230a09ae1bcddc038bc7adec41a17ee6ab3a4b3e2671cf6d5157be2e7"


def rebuild(project, label, repo, owner, work, exe):
    row = owner[label]
    _, files = project(repo, row["source"])
    with tempfile.TemporaryDirectory() as tmp:
        for path, data in files.items():
            dest = Path(tmp) / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        subprocess.run([exe, "-IB", "-m", "pip", "wheel", "--no-build-isolation", "--no-deps",
                        "--no-index", "--no-cache-dir", ".", "-w", work / "reference"],
                       cwd=tmp, timeout=90, check=True,
                       env=dict(os.environ, PIP_NO_INDEX="1", SOURCE_DATE_EPOCH="946684800",
                                PYTHONHASHSEED="0", PIP_DISABLE_PIP_VERSION_CHECK="1"))
    return row["filename"]


def main(app, core, work, exe):
    raw = (HERE / "profile-9.json").read_bytes()
    owner = admission.selection(raw, SELECTION)
    lock = (HERE / "profile-9.lock").read_bytes()
    tools = {f.name: f.read_bytes() for f in (work / "tools").iterdir()}
    need({k: digest(v) for k, v in tools.items()} == owner["tool_sha256"], "BUILD_TOOLS")
    need(subprocess.check_output([exe, "-IB", "-c", "import platform;print(platform.python_version())"],
                                 text=True).strip() == owner["python"], "BUILD_PYTHON")
    (work / "reference").mkdir()
    for project, label, repo in ((admission.source.project_application, "application", app),
                                 (admission.project_companion, "companion", core)):
        name = rebuild(project, label, repo, owner, work, exe)
        shutil.copyfile(work / "reference" / name, work / "wheelhouse" / name)
    wheels = {p.name: p.read_bytes() for p in (work / "wheelhouse").iterdir()}
    refs = {p.name: p.read_bytes() for p in (work / "reference").iterdir()}
    report = admission.review(application_repo=app, companion_repo=core, wheels=wheels, lock=lock,
                              reference_wheels=refs, tool_wheels=tools, selection_raw=raw, selection_sha256=SELECTION)
    need(digest(report) == MATERIALS, "APPLICATION_REPRODUCIBILITY")
    (work / "materials.json").write_bytes(report)
    (work / "requirements.lock").write_bytes(lock)
    print("APPLICATION_REBUILD_PASS", digest(report), len(wheels), "wheels")


if __name__ == "__main__":
    main(*(Path(p).absolute() for p in sys.argv[1:]))
