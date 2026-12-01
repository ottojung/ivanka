"""Work-conserving dispatch engine shared by assembler-neutral callers.

The caller supplies ordered pending requests and a guarded executor. This
module never infers priorities from assembler names, nor considers a started
or deferred request completed. Capacity admission is separately enforced by
the durable resource pool inside the guarded executor.
"""
from concurrent.futures import ThreadPoolExecutor, wait, FIRST_COMPLETED

from fail_closed_guard.resource_budget import Budget, Request


class Deferred(Exception):
    """Admission did not run this request; it remains pending."""


class Dispatcher:
    def __init__(self, budget, execute):
        if not isinstance(budget, Budget):
            raise ValueError("explicit resource budget required")
        self.budget = budget
        self.execute = execute
        self.inflight = {}
        self.pool = ThreadPoolExecutor(
            max_workers=budget.core_slots + budget.background_slots)
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.closed = True
        # Drain owned work, do not cancel an already-running benchmark.
        self.pool.shutdown(wait=True, cancel_futures=False)

    def dispatch(self, pending):
        """Submit every admissible request, including new core requests.

        Calling again with a newly requested core arm does not wait for a
        background future. Only exact arm identity is used to deduplicate.
        """
        if self.closed:
            raise RuntimeError("dispatcher already closed")
        pending = list(pending)
        if not all(isinstance(r, Request) for r in pending):
            raise ValueError("invalid dispatch request")
        chosen = self.budget.decide(
            [row[0] for row in self.inflight.values()], pending)
        for request in chosen:
            self.inflight[request.key] = (
                request, self.pool.submit(self.execute, request))
        return chosen

    def collect(self, *, timeout=0):
        """Return completed futures; never invent scientific outcomes.

        Deferred admission is an explicit status, not a failed assembly.
        Unexpected errors remain exceptions for the coordinator to audit.
        """
        if not self.inflight:
            return []
        wait([future for _, future in self.inflight.values()],
             timeout=timeout, return_when=FIRST_COMPLETED)
        results = []
        for key, (request, future) in list(self.inflight.items()):
            if not future.done():
                continue
            del self.inflight[key]
            try:
                result = future.result()
            except Deferred as exc:
                results.append((request, "deferred", str(exc)))
            except Exception as exc:
                results.append((request, "error", exc))
            else:
                results.append((request, "finished", result))
        return results
