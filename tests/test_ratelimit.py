from scamshield.ratelimit import RateLimiter


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_blocks_after_limit_and_reports_retry_after():
    clock = FakeClock()
    rl = RateLimiter(limit=3, window=60, clock=clock)
    assert all(rl.check("a")[0] for _ in range(3))
    allowed, retry = rl.check("a")
    assert not allowed and 0 < retry <= 60


def test_window_slides():
    clock = FakeClock()
    rl = RateLimiter(limit=2, window=60, clock=clock)
    rl.check("a")
    rl.check("a")
    assert not rl.check("a")[0]
    clock.t = 61
    assert rl.check("a")[0]


def test_clients_are_independent():
    rl = RateLimiter(limit=1, window=60, clock=FakeClock())
    assert rl.check("a")[0]
    assert rl.check("b")[0]


def test_zero_limit_disables():
    rl = RateLimiter(limit=0)
    assert all(rl.check("a")[0] for _ in range(1000))


def test_stale_keys_are_pruned():
    clock = FakeClock()
    rl = RateLimiter(limit=1, window=10, clock=clock, max_keys=5)
    for i in range(6):
        rl.check(f"k{i}")
    clock.t = 100
    rl.check("fresh")
    assert len(rl._hits) <= 2
