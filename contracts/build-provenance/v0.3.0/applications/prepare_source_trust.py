"""Online preparation of fixed public evidence; no code checkout or execution."""
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote
from urllib.request import urlopen

from application_source_trust import selection, MAX_INDEX
from packaging.utils import parse_wheel_filename
from proposal import digest


def main():
    path, pin, dest = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    owner = selection(path.read_bytes(), pin)
    dest.mkdir()
    env = {"PATH":os.defpath, "LANG":"C", "HOME":str(dest),
           "GIT_CONFIG_NOSYSTEM":"1", "GIT_CONFIG_GLOBAL":os.devnull,
           "GIT_TERMINAL_PROMPT":"0", "GIT_ALLOW_PROTOCOL":"https"}
    for row in owner["sources"]:
        filename = row["filename"]
        repo = dest / filename / "repo"
        repo.parent.mkdir()
        def git(*args):
            return subprocess.check_output(["git", *args], env=env, timeout=90, stderr=subprocess.PIPE)
        git("init","--bare",str(repo))
        git("-C",str(repo),"fetch","--no-tags","--depth=1","https://github.com/"+row["repository"]+".git",
            "refs/tags/"+row["tag"])
        actual=git("-C",str(repo),"rev-parse","FETCH_HEAD^{commit}").decode().strip()
        if actual!=row["commit"]:
            raise ValueError("Selected upstream tag moved: "+row["repository"])
        name, version, _, _ = parse_wheel_filename(filename)
        url="https://pypi.org/pypi/"+quote(str(name),safe="")+"/"+quote(str(version),safe="")+"/json"
        with urlopen(url,timeout=20) as response:
            raw=response.read(MAX_INDEX+1)
        if not 0<len(raw)<=MAX_INDEX:
            raise ValueError("PyPI observation limit")
        (repo.parent/"index.json").write_bytes(raw)
        print("SOURCE_TRUST_INPUT",filename,actual,digest(raw))


if __name__=="__main__":
    main()
