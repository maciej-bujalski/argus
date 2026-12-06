from argus import __main__ as glowny
from argus.__main__ import parsuj_argumenty
from argus.mozg import MozgAtrapa, MozgClaude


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


def _podmien_uvicorn(monkeypatch):
    wywolania = []
    import uvicorn

    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: wywolania.append((app, kw)))
    return wywolania


def test_main_slucha_tylko_lokalnie_i_szybko_sie_zamyka(monkeypatch):
    wywolania = _podmien_uvicorn(monkeypatch)

    glowny.main(["--mozg", "atrapa", "--port", "9123"])

    (_, kw), = wywolania
    assert kw["host"] == "127.0.0.1"
    assert kw["port"] == 9123
    assert kw["timeout_graceful_shutdown"] == 2


def test_main_bez_dema_informuje(monkeypatch, capsys):
    _podmien_uvicorn(monkeypatch)

    glowny.main(["--no-demo", "--mozg", "atrapa"])

    assert "etap 2" in capsys.readouterr().out


def test_fabryka_mozgu_wedlug_argumentow():
    swiat = glowny.generuj_swiat_demo()
    atrapa = glowny.zbuduj_fabryke(parsuj_argumenty(["--mozg", "atrapa"]), swiat)()
    claude = glowny.zbuduj_fabryke(parsuj_argumenty(["--model", "opus"]), swiat)()

    assert isinstance(atrapa, MozgAtrapa)
    assert isinstance(claude, MozgClaude)
    assert claude.model == "opus"
    assert claude.wlasciciel == "Ada Nowak"
