import os
import stat
import subprocess
import sys
from pathlib import Path

RADICE = Path(__file__).parent.parent


def test_verifica_crea_archivio_senza_finestre(tmp_path):
    env = {**os.environ, "DISCOTECA_DATI": str(tmp_path)}
    env.pop("QT_QPA_PLATFORM", None)   # niente display: se aprisse una finestra fallirebbe
    r = subprocess.run([sys.executable, "-m", "discoteca", "--verifica"], env=env, cwd=RADICE,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "discoteca.sqlite").exists()
    assert "pronta" in r.stdout


def test_script_di_avvio():
    bat_file = RADICE / "scripts" / "avvia_windows.bat"
    bat = bat_file.read_text(encoding="utf-8")
    mac = RADICE / "scripts" / "avvia_macos.command"
    assert "-m discoteca" in bat and "--verifica" in bat
    assert b"\r\n" in bat_file.read_bytes()            # cmd.exe vuole i ritorni a capo Windows
    assert b"\n" not in bat_file.read_bytes().replace(b"\r\n", b"")
    testo = mac.read_text(encoding="utf-8")
    assert testo.startswith("#!/bin/bash") and "-m discoteca" in testo and "--verifica" in testo
    # Il permesso che conta è quello registrato in git, che arriva al Mac con il download
    # (Windows non ha il permesso "eseguibile" sui file, quindi lì non si può leggerlo dal disco).
    assert_eseguibile(mac)


def test_leggimi():
    t = (RADICE / "LEGGIMI.md").read_text(encoding="utf-8")
    for parola in ("python.org", "token", "Apri", "lettore", "backup", "AppData"):
        assert parola in t, parola


def test_argomenti_sconosciuti_ignorati(tmp_path, monkeypatch):
    # Il Finder di macOS può passare argomenti propri (es. -psn_0_12345) a un'app impacchettata.
    from discoteca.app import main
    monkeypatch.setenv("DISCOTECA_DATI", str(tmp_path))
    assert main(["--verifica", "-psn_0_12345"]) == 0
    assert (tmp_path / "discoteca.sqlite").exists()


def test_script_di_costruzione_macos():
    script = RADICE / "scripts" / "costruisci_macos.command"
    testo = script.read_text(encoding="utf-8")
    assert testo.startswith("#!/bin/bash")
    assert "pyinstaller==6.22.3" in testo and "--verifica" in testo and "pytest" in testo
    assert_eseguibile(script)


def assert_eseguibile(script):
    """Permesso "eseguibile": da git se il progetto è un clone, altrimenti dal disco
    (per esempio dopo "Download ZIP", dove git non c'è)."""
    relativo = script.relative_to(RADICE).as_posix()
    try:
        modo = subprocess.run(["git", "ls-files", "-s", relativo], cwd=RADICE,
                              capture_output=True, text=True).stdout.split()
    except OSError:
        modo = []
    if modo:
        assert modo[0] == "100755"
    else:
        assert script.stat().st_mode & stat.S_IXUSR
