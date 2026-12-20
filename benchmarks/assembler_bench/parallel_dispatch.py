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


class FairOrder:
    """Least-served rotation among requests of one priority.

    Capacity admission decides *whether* work can run; this ledger only
    refines the order of otherwise equal requests. A key that stays pending
    across calls (a retry) must not monopolize the engine while an equally
    ranked peer waits. Keys are opaque: prior service counts break ties,
    never names, and the caller's neutral catch-up order breaks exact ties.
    """

    def __init__(self):
        self.served = {}

    def order(self, pending, active=()):
        pending = list(pending)
        # Only keys that can still be dispatched carry fairness history;
        # completed arms are forgotten so a long-lived engine stays bounded.
        keep = {r.key for r in pending} | {r.key for r in active}
        self.served = {key: count for key, count in self.served.items()
                       if key in keep}
        return sorted(pending, key=lambda r: (
            r.priority, self.served.get(r.key, 0)))

    def record(self, chosen):
        for request in chosen:
            self.served[request.key] = self.served.get(request.key, 0) + 1


class Dispatcher:
    def __init__(self, budget, execute):
        if not isinstance(budget, Budget):
            raise ValueError("explicit resource budget required")
        self.budget = budget
        self.execute = execute
        self.inflight = {}
        self.fairness = FairOrder()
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
        active = [row[0] for row in self.inflight.values()]
        chosen = self.budget.decide(
            active, self.fairness.order(pending, active))
        for request in chosen:
            self.inflight[request.key] = (
                request, self.pool.submit(self.execute, request))
            self.fairness.record([request])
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
