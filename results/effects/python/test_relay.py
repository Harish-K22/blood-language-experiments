"""Test suite for relay.py - the same seven checks as ../blood/main_tests.blood."""
import random
import unittest

from relay import (AuditFailed, Deps, Delivered, GaveUp, Job, Policy, Refused, TimedOut, backoff_ms, relay)

JITTER = 0xE220A8397B1DCDAF  # stand-in for the constant stream of Random.Fixed


class World:
    """A fake clock, fake sleep, fake random source, in-memory audit file, scripted transport."""

    def __init__(self, unwritable=False):
        self.t = 0
        self.files = {}
        self.unwritable = unwritable

    def now(self):
        return self.t

    def sleep(self, ms):
        self.t += ms * 1_000_000

    def append(self, path, line):
        if self.unwritable:
            raise OSError("read-only")
        self.files[path] = self.files.get(path, "") + line

    def send(self, job, attempt):
        if attempt <= job.id:
            raise (Refused(503) if attempt % 2 == 0 else TimedOut())
        return job.id * 100 + attempt

    def deps(self):
        return Deps(send=self.send, now_ns=self.now, sleep_ms=self.sleep,
                    below=lambda n: JITTER % n, append=self.append)


POLICY = Policy(max_attempts=4, base_ms=100, cap_ms=1000)


def ms(n):
    return n * 1_000_000


class RelayTests(unittest.TestCase):
    def test_healthy_transport_delivers_first_attempt_without_sleeping(self):
        w = World()
        out = relay(Job(0, "x"), POLICY, "/audit.log", w.deps())
        self.assertEqual(out, Delivered(1, 1))
        self.assertEqual(w.t, 0)
        self.assertEqual(w.files["/audit.log"], "0 attempt=1 ok receipt=1\n")

    def test_two_failures_back_off_100_then_200_plus_jitter_on_the_fake_clock(self):
        w = World()
        j = JITTER % 100
        out = relay(Job(2, "x"), POLICY, "/audit.log", w.deps())
        self.assertEqual(out, Delivered(203, 3))
        self.assertEqual(w.t, ms(300 + 2 * j))
        want = f"0 attempt=1 failed\n{ms(100 + j)} attempt=2 failed\n{ms(300 + 2 * j)} attempt=3 ok receipt=203\n"
        self.assertEqual(w.files["/audit.log"], want)

    def test_gives_up_after_max_attempts_and_sleeps_between_attempts_only(self):
        w = World()
        j = JITTER % 100
        out = relay(Job(9, "x"), POLICY, "/audit.log", w.deps())
        self.assertEqual(out, GaveUp(4))
        self.assertEqual(w.t, ms(100 + 200 + 400 + 3 * j))

    def test_cap_bounds_every_delay(self):
        w = World()
        p = Policy(max_attempts=4, base_ms=400, cap_ms=500)
        relay(Job(9, "x"), p, "/audit.log", w.deps())
        self.assertEqual(w.t, ms(400 + 500 + 500 + 3 * (JITTER % 400)))

    def test_unwritable_audit_trail_fails_the_relay(self):
        w = World(unwritable=True)
        with self.assertRaises(AuditFailed):
            relay(Job(0, "x"), POLICY, "/audit.log", w.deps())

    def test_same_inputs_same_transcript(self):
        def transcript():
            w = World()
            relay(Job(3, "x"), POLICY, "/audit.log", w.deps())
            return w.files["/audit.log"] + f"end={w.t}"
        self.assertEqual(transcript(), transcript())

    def test_property_over_200_seeds(self):
        for seed in range(200):
            r = random.Random(seed)
            base = r.randrange(50) + 1
            cap = base + r.randrange(500)
            mx = r.randrange(8) + 1
            jid = r.randrange(12)
            p = Policy(mx, base, cap)
            w = World()
            out = relay(Job(jid, "x"), p, "/audit.log", w.deps())
            attempts = out.attempts
            self.assertTrue(1 <= attempts <= mx, seed)
            self.assertEqual(len(w.files["/audit.log"].splitlines()), attempts, seed)
            j = JITTER % base
            want = sum(backoff_ms(p, k) + j for k in range(1, attempts))
            self.assertEqual(w.t, ms(want), seed)


if __name__ == "__main__":
    unittest.main()
