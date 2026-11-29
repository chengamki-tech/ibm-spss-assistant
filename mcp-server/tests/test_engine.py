import pytest
from spss_mcp.spss_engine import SPSSEngine, SPSSError


def test_absent_runtime(monkeypatch):
    monkeypatch.delenv("SPSS_HOME", raising=False)
    monkeypatch.delenv("SPSS_PYTHON", raising=False)
    monkeypatch.setenv("SPSS_AUTODETECT", "0")  # do not find a real install on dev machines
    engine = SPSSEngine()
    assert engine.status()["status"] == "disconnected"
    with pytest.raises(SPSSError, match="SPSS_PYTHON"):
        engine.connect()
    with pytest.raises(SPSSError, match="Not connected"):
        engine.execute("DESCRIPTIVES ALL.")
    engine.disconnect()


def test_real_worker_with_mock_integration(fake_runtime):
    engine = SPSSEngine()
    try:
        assert engine.connect()["status"] == "connected"
        assert "分析 & results" in engine.execute("DESCRIPTIVES ALL.")
        assert engine.get_case_count() == 42
        assert engine.get_variable_info()[0]["label"] == "分數"
        assert engine.execute("EXECUTE.", capture=False) == "[executed]"
        process = engine._proc
    finally:
        engine.disconnect()
    assert process.poll() is not None
    assert process.stdout.closed
    assert not engine.is_connected()


def test_command_error_keeps_worker_and_data(fake_runtime):
    from spss_mcp.spss_engine import SPSSCommandError
    engine = SPSSEngine()
    engine.connect()
    try:
        process = engine._proc
        with pytest.raises(SPSSCommandError, match="mock SPSS failure") as info:
            engine.execute("FAIL.")
        assert "SPSS output" in str(info.value)  # SPSS's own messages are surfaced
        assert engine.is_connected() and engine._proc is process  # no restart, no retry
        assert engine.get_case_count() == 42
    finally:
        engine.disconnect()


def test_session_log_export_and_clear(fake_runtime, tmp_path):
    engine = SPSSEngine()
    engine.connect()
    try:
        with pytest.raises(SPSSError, match="No captured output"):
            engine.export_log(str(tmp_path / "empty.html"), "html")
        engine.execute("DESCRIPTIVES ALL.")
        html = tmp_path / "out.html"
        txt = tmp_path / "out.txt"
        engine.export_log(str(html), "html")
        engine.export_log(str(txt), "txt")
        assert "分析 &amp; results" in html.read_text(encoding="utf-8")
        assert "分析 & results" in txt.read_text(encoding="utf-8")
        with pytest.raises(SPSSError):
            engine.export_log(str(html), "html")  # never overwrites
        assert engine.is_connected()
        assert engine.clear_log() == 1
        assert engine.clear_log() == 0
    finally:
        engine.disconnect()


def test_timeout_reaps_worker(fake_runtime):
    engine = SPSSEngine()
    engine.connect()
    process = engine._proc
    engine._timeout = 0.1
    with pytest.raises(SPSSError, match="timed out"):
        engine.execute("HANG.")
    assert process.poll() is not None
    assert not engine.is_connected()


@pytest.mark.parametrize("value", ["nan", "inf", "0", "-1", "bad", "3601"])
def test_invalid_timeout(fake_runtime, monkeypatch, value):
    monkeypatch.setenv("SPSS_TIMEOUT", value)
    with pytest.raises(SPSSError, match="SPSS_TIMEOUT"):
        SPSSEngine().connect()


def test_worker_import_error(tmp_path, monkeypatch):
    import sys
    (tmp_path / "spss.py").write_text("raise ImportError('mock missing runtime')")
    monkeypatch.setenv("SPSS_PYTHON", sys.executable)
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    with pytest.raises(SPSSError, match="mock missing runtime"):
        SPSSEngine().connect()


def test_startup_timeout(fake_runtime, monkeypatch):
    (fake_runtime / "spss.py").write_text("import time; time.sleep(30)")
    monkeypatch.setenv("SPSS_TIMEOUT", "0.1")
    engine = SPSSEngine()
    with pytest.raises(SPSSError, match="timed out"):
        engine.connect()
    assert not engine.is_connected()


def test_malformed_worker_response(fake_runtime):
    import queue
    engine = SPSSEngine()
    engine._timeout = 0.1
    for payload in ('not json', '[]', '{"ok": "yes"}'):
        engine._responses = queue.Queue()
        engine._responses.put(payload)
        with pytest.raises(SPSSError, match="Invalid"):
            engine._receive()


def _fake_python(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("")
    return path


def test_discovery_precedence(tmp_path, monkeypatch):
    from spss_mcp import spss_engine
    for var in ("SPSS_PYTHON", "SPSS_HOME", "SPSS_AUTODETECT"):
        monkeypatch.delenv(var, raising=False)
    old = _fake_python(tmp_path / "SPSS Statistics" / "27" / "Python3" / "python3")
    new = _fake_python(tmp_path / "SPSS Statistics" / "29" / "Python3" / "bin" / "python3")
    monkeypatch.setitem(spss_engine._INSTALL_GLOBS, "nt", [str(tmp_path / "SPSS Statistics" / "*")])
    monkeypatch.setitem(spss_engine._INSTALL_GLOBS, "darwin", [str(tmp_path / "SPSS Statistics" / "*")])
    monkeypatch.setitem(spss_engine._INSTALL_GLOBS, "linux", [str(tmp_path / "SPSS Statistics" / "*")])
    assert spss_engine.find_spss_python()[0] == new.resolve()  # newest version wins
    monkeypatch.setenv("SPSS_HOME", str(old.parent.parent))
    assert spss_engine.find_spss_python()[0] == old.resolve()
    monkeypatch.setenv("SPSS_PYTHON", str(tmp_path / "missing"))
    assert spss_engine.find_spss_python()[0] is None  # explicit config never falls back
    monkeypatch.delenv("SPSS_PYTHON")
    monkeypatch.delenv("SPSS_HOME")
    monkeypatch.setenv("SPSS_AUTODETECT", "0")
    assert spss_engine.find_spss_python()[0] is None


def test_doctor(fake_runtime, capsys, monkeypatch, tmp_path):
    from spss_mcp.server import doctor
    assert doctor() == 0
    assert "OK" in capsys.readouterr().out
    monkeypatch.setenv("SPSS_PYTHON", str(tmp_path / "missing"))
    assert doctor() == 1
    assert "FAIL" in capsys.readouterr().out


def test_status_reports_interpreter(fake_runtime):
    engine = SPSSEngine()
    engine.connect()
    try:
        assert engine.status()["spss_python"]
    finally:
        engine.disconnect()
