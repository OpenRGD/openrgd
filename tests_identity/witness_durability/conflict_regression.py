"""Run the unchanged D.1 and D.3 cases applicable to the 3A.3.3 ledger.

The workflow runs the entire D.4 set first in the pinned #77 worktree.
Two earlier restart cases and one composition case intentionally describe
volatile-only conflict handling. Their new expectations are exercised in
conflict_recovery.py and conflict_process.py.
"""
import unittest

import characterization as d1
import restart_exchange
import restart_history


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite([
        d1.InventoryTests("test_inventory_and_all_gates_inert"),
        d1.OwnerFailureTests("test_legitimate_registry_extension_cannot_silently_migrate_ledger"),
        d1.OwnerFailureTests("test_new_path_can_duplicate_lane_but_not_establish_current_authority"),
    ])
    for cls, historical in (
        (d1.CompositionTests, "test_volatile_conflict_reopen_private_conformance_is_not_recovery"),
        (restart_history.History, "test_terminal_history_survives_old_active_replay"),
        (restart_exchange.RestartExchange, "test_unrecorded_conflict_returns_to_unknown"),
    ):
        names = loader.getTestCaseNames(cls)
        names.remove(historical)
        suite.addTests(cls(name) for name in names)
    if suite.countTestCases() != 26:
        raise ValueError("Unexpected regression inventory")
    return suite


if __name__ == "__main__":
    unittest.main(verbosity=2)
