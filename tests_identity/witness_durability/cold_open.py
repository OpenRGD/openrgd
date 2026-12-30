"""D.3 test-only reopen in a new interpreter. No signers or live handles."""
from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

from owner_lab import fixtures as c


def reopen(lane, changed):
    """Send only synthetic verification inputs from the independent control."""
    config = {"kind": lane.kind, "changed": changed,
              "pin": lane.new_pin if changed else lane.old_pin}
    if lane.kind == "trust":
        config["pins"] = lane.f.pins.record()
        config["material"] = {k: v.decode() for k, v in asdict(lane.f.material).items()
                              if v is not None}
    else:
        registry = lane.f if lane.kind == "registration" else lane.f.f
        policy = registry.policy_args()
        config.update(registry_id=registry.registry_id,
                      policy=policy["registry_policy_raw"].decode(),
                      policy_pin=policy["expected_registry_policy_sha256"])
        if lane.kind == "ledger":
            selection = lane.f.selection
            config.update(registry_pin=selection.registry_state_sha256,
                          configuration_pin=selection.configuration_sha256)
    command = [sys.executable, "-B"]
    if sys.flags.optimize:
        command.append("-O")
    config["optimized"] = bool(sys.flags.optimize)
    result = subprocess.run([*command, str(Path(__file__).resolve())], cwd=lane.path,
                            input=json.dumps(config).encode(), timeout=30,
                            capture_output=True, close_fds=True)
    lane.case.assertEqual(result.returncode, 0, "fresh interpreter failed to verify the store")
    lane.case.assertEqual(result.stdout, b"verified\n")


def verify(config):
    case = unittest.TestCase()
    case.assertEqual(config["optimized"], bool(sys.flags.optimize))
    path = Path.cwd()
    kind, pin = config["kind"], config["pin"]
    owner = {"trust": c.d, "registration": c.r, "ledger": c.l}[kind]
    if kind == "trust":
        material = c.d.LaneMaterial(**{k: v.encode() for k, v in config["material"].items()})
        handle = c.d.DurableTrustStore.open
        args = dict(pins=c.d.LanePins(**config["pins"]), material=material, expected_state_sha256=pin)
    elif kind == "registration":
        handle = c.r.DurableRegistration.open
        args = dict(registry_id=config["registry_id"], registry_policy_raw=config["policy"].encode(),
                    expected_registry_policy_sha256=config["policy_pin"],
                    expected_state_sha256=pin, utc_bounds=lambda: (100, 101))
    else:
        handle = c.l.CheckpointLedger.open
        selection = c.l.RegistrySelection(path.parent / "registered", config["policy"].encode(),
                                          config["policy_pin"], config["registry_id"],
                                          config["registry_pin"], config["configuration_pin"])
        args = dict(selection=selection, expected_ledger_state_sha256=pin,
                    utc_bounds=lambda: (100, 101))

    # Check actual syncs of these two inodes, excluding the ledger's registry.
    events = []
    state = path / owner.STATE

    class Observe:
        def __getattr__(self, name):
            return getattr(os, name)

        def fsync(self, fd):
            os.fsync(fd)
            for label, item in (("file", state), ("directory", path)):
                if os.path.samestat(os.fstat(fd), item.stat()):
                    events.append(label)

    cleanup = ["directory"] if (path / owner.PENDING).exists() else []
    with patch.object(owner, "os", Observe()), handle(path, **args) as store:
        case.assertEqual(events, cleanup + ["file", "directory"])
        row = store.inspect()
        case.assertEqual(row["ledger_state_sha256" if kind == "ledger" else "state_sha256"], pin)
        for key in ("current_authority_verified", "grants_authority", "actuation_enabled"):
            case.assertIs(row[key], False)
        if kind == "registration":
            case.assertEqual(row["revision"], int(config["changed"]))
        else:
            field = "checkpoint_state" if kind == "trust" else "head_declared_state"
            case.assertEqual(row[field], "REVOKED" if config["changed"] else "ACTIVE")
    case.assertFalse((path / owner.PENDING).exists())


if __name__ == "__main__":
    verify(json.load(sys.stdin))
    print("verified")
