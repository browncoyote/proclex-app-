"""Regenerate the Android panel page from the single sources of truth.

core + engine come from proclex.html (the lab); the Meshtastic encoder and UI come from android/panel_src/.
  python3 tools/build_panel.py            write android/app/src/main/assets/index.html
  python3 tools/build_panel.py --check    exit 1 if the committed asset has drifted (used in CI)
"""
import pathlib, sys
root = pathlib.Path(__file__).resolve().parent.parent
lab = (root / "proclex.html").read_text()
core = lab[lab.index("const LEXICON"):lab.index("//#ENGINE")]
engine = lab[lab.index("//#ENGINE"):lab.index("//#ENDENGINE")]
src = root / "android" / "panel_src"
out = (src / "head.html").read_text() + core + "\n" + engine + "\n" + (src / "meshtastic.js").read_text() + "\n" + (src / "panel.js").read_text()
dest = root / "android/app/src/main/assets/index.html"
if "--check" in sys.argv:
    if not dest.exists() or dest.read_text() != out:
        sys.exit("panel asset is stale: run `python3 tools/build_panel.py` and commit the result")
    print("panel asset up to date")
else:
    dest.parent.mkdir(parents=True, exist_ok=True); dest.write_text(out); print(f"wrote {dest} ({len(out)} bytes)")
