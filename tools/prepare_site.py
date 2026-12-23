"""Speed up a site made by `flet publish`.

    flet publish --distpath dist ...
    python tools/prepare_site.py dist

* Packs the pure-Python packages with the app. Otherwise the browser asks PyPI
  for them one by one.
* Compresses Python's standard library, which is published uncompressed, and
  keeps only the icons in use. Together this saves about 8 MB.
* Starts Python while Flutter is still loading (see web/startup.js).
* Shows a page with a preview at once, instead of a blank screen.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from importlib import metadata
from pathlib import Path

import flet_web
from fontTools import subset
from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
FLET = metadata.version("flet")
PURE_PACKAGES = [f"flet=={FLET}", f"flet-camera=={FLET}", f"flet-audio=={FLET}", "repath", "six"]
BINARY_PACKAGES = ["numpy", "msgpack"]  # built for the browser by Pyodide
PYODIDE = Path(flet_web.__file__).parent / "web/pyodide"
ICON_FONT = "assets/fonts/MaterialIcons-Regular.otf"


def pack_app(archive: Path) -> None:
    """Add the pure packages to the app, and leave only the binary ones to download."""
    with tempfile.TemporaryDirectory() as folder:
        app = Path(folder)
        with tarfile.open(archive) as tar:
            tar.extractall(app, filter="data")
        packages = app / "__pypackages__"
        pip = [sys.executable, "-m", "pip", "install", "--quiet", "--no-deps", "--no-compile"]
        subprocess.run([*pip, "--target", str(packages), *PURE_PACKAGES], check=True)
        shutil.rmtree(packages / "bin", ignore_errors=True)
        (app / "requirements.txt").write_text("\n".join(BINARY_PACKAGES) + "\n")
        (app / "pyproject.toml").unlink(missing_ok=True)
        with tarfile.open(archive, "w:gz") as tar:
            for item in sorted(app.iterdir()):
                tar.add(item, item.name, filter=lambda info: None if "__pycache__" in info.name else info)


def compress_standard_library(target: Path) -> None:
    with (
        zipfile.ZipFile(PYODIDE / "python_stdlib.zip") as source,
        zipfile.ZipFile(target, "w") as compressed,
    ):
        for item in source.infolist():
            compressed.writestr(item, source.read(item), zipfile.ZIP_DEFLATED, 9)


def use_own_standard_library(worker: Path) -> None:
    """Point Flet's worker at the compressed copy next to it."""
    code = worker.read_text(encoding="utf-8")
    call = "...pycStdLib(self.pyodideUrl),"
    worker.write_text(
        replace_once(code, call, 'stdLibURL: new URL("python_stdlib.zip", self.location.href).href,'), encoding="utf-8"
    )


def shrink_icons(font_path: Path) -> None:
    """Keep only the icons that views.py uses."""
    used = {
        f"{name.lower()}_baseline"
        for name in re.findall(r"ft\.Icons\.(\w+)", (ROOT / "src/moodtunes/views.py").read_text())
    }
    font = TTFont(font_path)
    glyphs = [name for name in font.getGlyphOrder() if name in used]
    if len(glyphs) != len(used):
        raise SystemExit(f"Missing icons: {used - set(glyphs)}")
    options = subset.Options(glyph_names=True)
    subsetter = subset.Subsetter(options)
    subsetter.populate(glyphs=glyphs)
    subsetter.subset(font)
    font.save(font_path)


def package_urls(pyodide_url: str) -> list[str]:
    """The files that Python will ask for after it starts."""
    lock = json.loads((PYODIDE / "pyodide-lock.json").read_text())
    base = pyodide_url.rsplit("/", 1)[0]
    return [f"{base}/{lock['packages'][name]['file_name']}" for name in ["micropip", *BINARY_PACKAGES]]


def replace_once(text: str, old: str, new: str) -> str:
    if text.count(old) != 1:
        raise SystemExit(f"Flet's page has changed: expected one {old!r}")
    return text.replace(old, new)


def rewrite_page(page: Path) -> None:
    html = page.read_text(encoding="utf-8")
    match = re.search(r'flet\.pyodideUrl="([^"]+)"', html)
    if not match:
        raise SystemExit("Flet's page has changed: the Pyodide address is missing")
    preloads = "".join(
        f'  <link rel="preload" as="fetch" href="{url}" crossorigin>\n'
        for url in ["app.tar.gz", "python_stdlib.zip", *package_urls(match[1])]
    )
    script = '<script src="python.js"></script>'
    html = replace_once(html, script, f'{script}\n  <script src="startup.js"></script>\n{preloads}')
    splash = (ROOT / "web/splash.html").read_text(encoding="utf-8")
    html = replace_once(html, "<body>", f"<body>\n{splash}")
    page.write_text(html, encoding="utf-8")


def main(site: Path) -> None:
    pack_app(site / "app.tar.gz")
    compress_standard_library(site / "python_stdlib.zip")
    use_own_standard_library(site / "python-worker.js")
    shrink_icons(site / ICON_FONT)
    rewrite_page(site / "index.html")
    for name in ("startup.js", "preview.jpg"):
        shutil.copy(ROOT / "web" / name, site)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
