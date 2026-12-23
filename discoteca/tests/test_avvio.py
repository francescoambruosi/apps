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
    # Ambiente e costruzione sul disco interno: una cartella di progetto copiata altrove o su un
    # disco esterno (exFAT) non deve portarsi dietro un ambiente Python rotto.
    assert 'LAVORO="$HOME/Library/Caches/Discoteca-costruzione"' in testo
    assert "--workpath" in testo and "--distpath" in testo and "--specpath" in testo
    # PyInstaller chiamato tramite Python, mai tramite lo script con il percorso scritto dentro.
    assert "-m PyInstaller" in testo and "bin/pyinstaller" not in testo
    assert "rm -rf \"$AMBIENTE\"" in testo
    # Si installa, si collauda e si costruisce dalla copia sul disco interno.
    assert '"$SORGENTE[dev]"' in testo and '"$SORGENTE/packaging/discoteca_avvio.py"' in testo
    assert '"$PROGETTO[dev]"' not in testo
    # "Premi Invio" senza tastiera (avvio da un altro programma) non è un errore di costruzione.
    attese = [r for r in testo.splitlines() if "read -r -p" in r]
    assert attese and all("|| true" in r for r in attese), attese
    assert_eseguibile(script)


def test_script_di_costruzione_ricrea_ambiente_rotto(tmp_path):
    """Il controllo dell'ambiente, estratto dallo script, scarta un ambiente copiato da altrove."""
    testo = (RADICE / "scripts" / "costruisci_macos.command").read_text(encoding="utf-8")
    inizio = testo.index("# --- controllo ambiente")
    fine = testo.index("# --- fine controllo ambiente")
    controllo = testo[inizio:fine]
    ambiente = tmp_path / "venv"
    (ambiente / "bin").mkdir(parents=True)
    # Un "python" che dichiara di vivere in un'altra cartella, come un ambiente copiato.
    finto = ambiente / "bin" / "python"
    finto.write_text("#!/bin/sh\necho /Users/altro/apps-main 2/venv\n")
    finto.chmod(0o755)
    esito = subprocess.run(["bash", "-c", f'AMBIENTE="{ambiente}"\n{controllo}\necho FINE'],
                           capture_output=True, text=True)
    assert esito.returncode == 0, esito.stderr
    assert "ricreo" in esito.stdout.lower()
    assert not ambiente.exists()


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


def test_script_di_costruzione_copia_sorgenti_senza_file_nascosti(tmp_path):
    """Su un disco exFAT macOS crea file "._*": la copia per la costruzione li deve escludere,
    insieme a cartelle generate e file personali."""
    testo = (RADICE / "scripts" / "costruisci_macos.command").read_text(encoding="utf-8")
    copia = testo[testo.index("# --- copia sorgenti"):testo.index("# --- fine copia sorgenti")]
    progetto = tmp_path / "progetto"
    for f in ["pyproject.toml", "src/discoteca/app.py", "tests/test_x.py", "scripts/a.command"]:
        (progetto / f).parent.mkdir(parents=True, exist_ok=True)
        (progetto / f).write_text("x")
    (progetto / "scripts/a.command").chmod(0o755)
    for f in ["._pyproject.toml", "src/._discoteca", ".DS_Store", "build/x", "dist/x",
              ".venv-costruzione/x", "Discoteca-macOS.zip", "collezione.csv", "note.docx",
              ".git", ".pytest_cache/x", "src/discoteca/__pycache__/x.pyc",
              "src/discoteca.egg-info/PKG-INFO"]:
        (progetto / f).parent.mkdir(parents=True, exist_ok=True)
        (progetto / f).write_text("x")
    sorgente = tmp_path / "lavoro" / "sorgente"
    sorgente.mkdir(parents=True)
    (sorgente / "vecchio.txt").write_text("resto di una costruzione precedente")
    esito = subprocess.run(
        ["bash", "-c", f'PROGETTO="{progetto}"\nSORGENTE="{sorgente}"\n{copia}'],
        capture_output=True, text=True)
    assert esito.returncode == 0, esito.stderr
    copiati = sorted(x.relative_to(sorgente).as_posix() for x in sorgente.rglob("*") if x.is_file())
    assert copiati == ["pyproject.toml", "scripts/a.command", "src/discoteca/app.py", "tests/test_x.py"]
    assert (sorgente / "scripts/a.command").stat().st_mode & stat.S_IXUSR
