from agent_eval.seeding import (
    make_rng,
    seed_for_case,
    stable_hash,
    stable_hexdigest,
)


def test_stable_hash_is_deterministic_and_nonnegative():
    a = stable_hash("hello")
    b = stable_hash("hello")
    assert a == b
    assert a >= 0
    assert stable_hash("hello") != stable_hash("world")


def test_stable_hexdigest_matches_known_sha256_prefix():
    # SHA-256 of the empty string is well known; guards against algorithm drift.
    assert stable_hexdigest("").startswith("e3b0c44298fc1c14")


def test_seed_for_case_none_global_returns_none():
    assert seed_for_case(None, "case-1") is None


def test_seed_for_case_is_stable_per_case():
    assert seed_for_case(42, "case-1") == seed_for_case(42, "case-1")


def test_seed_for_case_differs_across_cases():
    assert seed_for_case(42, "case-1") != seed_for_case(42, "case-2")


def test_seed_for_case_within_uint32():
    seed = seed_for_case(42, "anything")
    assert seed is not None
    assert 0 <= seed <= 0xFFFFFFFF


def test_make_rng_reproducible():
    r1 = make_rng(7)
    r2 = make_rng(7)
    assert [r1.random() for _ in range(5)] == [r2.random() for _ in range(5)]
