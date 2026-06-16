from openclaw.sessions import InMemorySessions

# Plain strings stand in for ModelMessage objects; the store does not inspect them.


def test_get_unknown_user_returns_empty():
    s = InMemorySessions()
    assert s.get(1) == []


def test_set_then_get_roundtrip():
    s = InMemorySessions()
    s.set(1, ["a", "b"])
    assert s.get(1) == ["a", "b"]


def test_users_are_isolated():
    s = InMemorySessions()
    s.set(1, ["u1"])
    s.set(2, ["u2"])
    assert s.get(1) == ["u1"]
    assert s.get(2) == ["u2"]


def test_history_trimmed_to_max():
    s = InMemorySessions(max_messages=2)
    s.set(1, ["a", "b", "c", "d"])
    assert s.get(1) == ["c", "d"]
