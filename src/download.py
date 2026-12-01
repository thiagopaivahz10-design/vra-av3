"""(Opcional) Baixa os arquivos listados em data/urls.txt para data/raw/.

Uso:  python -m src.download

Como obter as URLs: na página oficial do VRA (link no README), clique com o
botão direito em cada arquivo mensal e copie o endereço do link; cole um por
linha em data/urls.txt. Se o download automático falhar, baixe manualmente pelo
navegador e salve os arquivos em data/raw/ — o restante do pipeline é igual.
"""
from pathlib import Path
from urllib.parse import urlparse

import requests

from . import config as C
from .utils import ensure_dirs, log


def main() -> None:
    ensure_dirs()
    f = C.ROOT / "data" / "urls.txt"
    if not f.exists():
        raise SystemExit("Crie data/urls.txt com uma URL de arquivo por linha (veja o README).")
    urls = [u.strip() for u in f.read_text(encoding="utf-8").splitlines() if u.strip() and not u.startswith("#")]
    for u in urls:
        name = Path(urlparse(u).path).name or "arquivo_sem_nome"
        dest = C.RAW / name
        if dest.exists():
            log(f"[ok] já existe: {name}")
            continue
        log(f"[baixando] {u}")
        r = requests.get(u, timeout=180)
        r.raise_for_status()
        dest.write_bytes(r.content)
        log(f"[salvo] {dest} ({len(r.content) / 1024 / 1024:.1f} MB)")


if __name__ == "__main__":
    main()
