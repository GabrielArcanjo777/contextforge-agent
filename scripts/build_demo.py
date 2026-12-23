#!/usr/bin/env python
"""Monta a demo web em dist/demo: os arquivos de web/ e um zip com o agent/ atual.

Uso: python scripts/build_demo.py
O resultado é sempre igual para o mesmo código. Para publicar, o conteúdo de
dist/demo vai para a raiz da branch gh-pages.
"""
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUTPUT = REPO / "dist" / "demo"
PAGE_FILES = ("index.html", "style.css", "app.js", "worker.js", "fonts/ficha.woff2", "fonts/schibsted-grotesk-latin-wght-normal.woff2", "fonts/OFL.txt",
              *(f"nexus/{name}" for name in ("index.html", "pagina.css", "pagina.js", "rede.js", "arco.woff2", "fio.woff2", "plex.woff2", "app.jpg", "capa.jpg", "OFL.txt")))


def python_files() -> dict[str, Path]:
    files = {f"agent/{path.name}": path for path in (REPO / "agent").glob("*.py")}
    files["bridge.py"] = REPO / "web" / "bridge.py"
    return dict(sorted(files.items()))


def build(output: Path = OUTPUT) -> Path:
    if output.exists():
        shutil.rmtree(output)
    for name in PAGE_FILES:
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / "web" / name, target)
    # o GitHub Pages passa os arquivos pelo Jekyll se este arquivo não existir
    (output / ".nojekyll").touch()
    # data fixa e sem compressão: o zip não muda se o código não mudar
    with zipfile.ZipFile(output / "agent.zip", "w", zipfile.ZIP_STORED) as bundle:
        for name, path in python_files().items():
            entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o644 << 16
            bundle.writestr(entry, path.read_bytes())
    return output


if __name__ == "__main__":
    folder = build()
    size = sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())
    print(f"Demo montada em {folder.relative_to(REPO)} ({size // 1024} KB, {len(python_files())} arquivos Python no agent.zip)")
