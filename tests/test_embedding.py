import pytest

from agent_eval.embedding import cosine, embed, similarity


def test_identical_text_is_one():
    assert similarity("the quick brown fox", "the quick brown fox") == pytest.approx(1.0)


def test_disjoint_text_is_zero():
    assert similarity("alpha beta", "gamma delta") == 0.0


def test_partial_overlap_between_zero_and_one():
    score = similarity("please process my refund", "i want a refund")
    assert 0.0 < score < 1.0


def test_similarity_is_deterministic():
    a = similarity("reset my password", "how do I reset the password")
    b = similarity("reset my password", "how do I reset the password")
    assert a == b


def test_char_ngram_is_more_forgiving_of_wording():
    expected = "the meeting is scheduled"
    actual = "meeting scheduled"
    lex = similarity(expected, actual, "lexical")
    ngram = similarity(expected, actual, "char_ngram")
    assert ngram >= lex


def test_empty_vectors_cosine_zero():
    assert cosine({}, {"a": 1}) == 0.0
    assert cosine(embed(""), embed("hello")) == 0.0


def test_unknown_method_raises():
    with pytest.raises(ValueError):
        embed("x", "neural-magic")
