"""Stand-ins for the scheduler's thread plumbing, shared by the tests (tests/conftest.py puts tests/ on sys.path)."""
from concurrent.futures import Future


class MockFuture(Future):
    """The future start_scheduler keeps for a loop no test runs: pending (done() and cancelled() False) until
    stop_scheduler cancels it, and add_done_callback works, as start/stop_scheduler and resume_scheduler use it."""
