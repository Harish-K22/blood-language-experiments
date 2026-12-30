"""Outbox relay (Python): retry with exponential backoff + jitter, one audit line per attempt.

Mirror of ../blood/main.blood. Written in the most test-friendly Python style: every outside
dependency (transport, clock, sleep, randomness, audit file) arrives through `Deps`.
"""
import os
import sys
import secrets
import time
from dataclasses import dataclass
from typing import Callable


class Refused(Exception):
    pass


class TimedOut(Exception):
    pass


class AuditFailed(Exception):
    pass


@dataclass(frozen=True)
class Job:
    id: int
    body: str


@dataclass(frozen=True)
class Policy:
    max_attempts: int
    base_ms: int
    cap_ms: int


@dataclass(frozen=True)
class Delivered:
    receipt: int
    attempts: int


@dataclass(frozen=True)
class GaveUp:
    attempts: int


@dataclass
class Deps:
    send: Callable[[Job, int], int]
    now_ns: Callable[[], int]
    sleep_ms: Callable[[int], None]
    below: Callable[[int], int]
    append: Callable[[str, str], None]


# snippet:backoff
def backoff_ms(p: Policy, attempt: int) -> int:
    """Delay before attempt + 1: base * 2^(attempt-1), never above cap. Pure."""
    shift = min(attempt - 1, 20)
    return min(p.base_ms << shift, p.cap_ms)
# end-snippet


def _audit(d: Deps, path: str, line: str) -> None:
    try:
        d.append(path, line)
    except OSError as e:
        raise AuditFailed() from e


# snippet:relay
def relay(job: Job, p: Policy, audit_path: str, d: Deps):
    """Sends `job`, retrying with backoff plus jitter; appends one audit line per attempt.
    Nothing in the signature says which of `d`'s members this function really uses."""
    attempt = 1
    while True:
        at = d.now_ns()
        try:
            receipt = d.send(job, attempt)
        except (Refused, TimedOut):
            receipt = None
        if receipt is not None:
            _audit(d, audit_path, f"{at} attempt={attempt} ok receipt={receipt}\n")
            return Delivered(receipt, attempt)
        _audit(d, audit_path, f"{at} attempt={attempt} failed\n")
        if attempt >= p.max_attempts:
            return GaveUp(attempt)
        jitter = d.below(p.base_ms) if p.base_ms >= 1 else 0
        d.sleep_ms(backoff_ms(p, attempt) + jitter)
        attempt += 1
# end-snippet


def local_transport(job: Job, attempt: int) -> int:
    """A stand-in for a real network client: job n needs n % 3 + 1 attempts."""
    if attempt <= job.id % 3:
        raise (Refused(503) if attempt % 2 == 0 else TimedOut())
    return job.id * 100 + attempt


def real_deps() -> Deps:
    def append(path: str, line: str) -> None:
        with open(path, "a", encoding="utf-8") as f:
            f.write(line)

    return Deps(send=local_transport, now_ns=time.monotonic_ns,
                sleep_ms=lambda ms: time.sleep(ms / 1000), below=secrets.randbelow, append=append)


def main() -> int:
    p = Policy(max_attempts=4, base_ms=5, cap_ms=40)
    try:
        for jid in range(4):
            out = relay(Job(jid, "payload"), p, "outbox-audit.log", real_deps())
            print(f"job {jid}: {out}")
        return 0
    except AuditFailed:
        print("audit failed", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
