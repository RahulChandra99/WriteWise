# PyInstaller spec for Windows and macOS.  Build with:  pyinstaller WriteWise.spec
import sys

sys.path.insert(0, SPECPATH)  # noqa: F821  (SPECPATH is injected by PyInstaller)
from writewise import __version__  # noqa: E402

IS_MAC = sys.platform == "darwin"
ICON = "build/WriteWise.icns" if IS_MAC else "build/WriteWise.ico"

hidden = ["pynput.keyboard._darwin", "pynput.mouse._darwin"] if IS_MAC else \
         ["pynput.keyboard._win32", "pynput.mouse._win32"]

a = Analysis(
    ["WriteWise.pyw"],
    pathex=["."],
    datas=[("writewise/assets", "writewise/assets")],
    hiddenimports=hidden,
    excludes=["tkinter", "PyQt5", "PyQt6", "PySide2", "matplotlib", "numpy", "pandas", "scipy",
              "IPython", "PySide6.QtWebEngineCore", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtPdf"],
    noarchive=False,
)
pyz = PYZ(a.pure)

if IS_MAC:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="WriteWise", console=False, icon=ICON)
    coll = COLLECT(exe, a.binaries, a.datas, name="WriteWise")
    app = BUNDLE(
        coll,
        name="WriteWise.app",
        icon=ICON,
        bundle_identifier="com.writewise.app",
        version=__version__,
        info_plist={
            "LSUIElement": True,  # menu-bar app, no Dock icon
            "NSHighResolutionCapable": True,
            "NSAppleEventsUsageDescription": "WriteWise reads the text you select so it can improve it.",
            "CFBundleShortVersionString": __version__,
        },
    )
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name="WriteWise", console=False, icon=ICON,
              upx=False, version=None)
