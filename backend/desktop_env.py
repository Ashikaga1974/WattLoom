"""Umgebungs-Anpassungen für die gebündelte Desktop-Version (PyInstaller, siehe launcher.py)."""
import os
import sys


def restore_system_library_path() -> None:
    """Setzt LD_LIBRARY_PATH unter Linux auf den Wert vor dem Programmstart zurück.

    Der PyInstaller-Bootloader lässt die Variable auf die mitgelieferten Bibliotheken zeigen und
    sichert den alten Wert in LD_LIBRARY_PATH_ORIG. Kindprozesse erben sie – xdg-open und der
    Browser würden sonst unsere statt der System-Bibliotheken laden und evtl. nicht starten.
    Für den eigenen Prozess folgenlos: der Loader liest die Variable nur beim Start."""
    if not getattr(sys, "frozen", False) or not sys.platform.startswith("linux"):
        return
    original = os.environ.pop("LD_LIBRARY_PATH_ORIG", None)
    if original:
        os.environ["LD_LIBRARY_PATH"] = original
    else:
        os.environ.pop("LD_LIBRARY_PATH", None)
