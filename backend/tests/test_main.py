from argus.__main__ import parsuj_argumenty


def test_domyslne_argumenty():
    a = parsuj_argumenty([])

    assert a.demo is True
    assert a.mozg == "claude"
    assert a.model == "sonnet"
    assert a.port == 8765


def test_wlasne_argumenty():
    a = parsuj_argumenty(["--no-demo", "--mozg", "atrapa", "--model", "opus", "--port", "9000"])

    assert a.demo is False
    assert a.mozg == "atrapa"
    assert a.model == "opus"
    assert a.port == 9000
