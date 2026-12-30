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
