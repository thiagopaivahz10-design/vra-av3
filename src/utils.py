"""Funções utilitárias compartilhadas por todas as etapas do pipeline."""
from __future__ import annotations

import json
import re
import unicodedata

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from . import config as C  # noqa: E402

NI_TOKENS = {
    "NAO INFORMADO", "NÃO INFORMADO", "N/I", "NI", "NULL", "NAN", "NA", "N/A",
    "-", "--", "SEM INFORMACAO", "SEM INFORMAÇÃO", "NONE", "NAO DISPONIVEL",
}

DT_FORMATS = [
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M:%S.%f",      # frações de segundo (ex.: 16:45:00.100000000) — presentes no VRA real
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%d/%m/%Y %H:%M:%S.%f",
    "%d/%m/%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%d/%m/%Y",
]

# Regras para padronizar nomes de colunas (ordem importa). Casa por palavras.
COLUMN_RULES = [
    (("codigo", "justificativa"), "codigo_justificativa"),
    (("justificativa",), "justificativa"),
    (("partida", "prevista"), "partida_prevista"),
    (("partida", "real"), "partida_real"),
    (("chegada", "prevista"), "chegada_prevista"),
    (("chegada", "real"), "chegada_real"),
    (("situacao",), "situacao"),
    (("tipo", "linha"), "tipo_linha"),
    (("origem",), "origem"),
    (("destino",), "destino"),
    (("numero", "voo"), "numero_voo"),
    (("empresa",), "empresa"),
    (("autorizacao",), "di"),
    (("codigo", "di"), "di"),
]

DT_COLS = ["partida_prevista", "partida_real", "chegada_prevista", "chegada_real"]


# ----------------------------------------------------------------------------
# Pastas / logs
# ----------------------------------------------------------------------------
def ensure_dirs() -> None:
    for p in (C.RAW, C.PROC, C.TAB, C.FIG, C.REP):
        p.mkdir(parents=True, exist_ok=True)


def log(msg: str) -> None:
    print(msg, flush=True)


def fmt_mb(n_bytes: float) -> float:
    return round(n_bytes / 1024 / 1024, 3)


# ----------------------------------------------------------------------------
# Texto / colunas
# ----------------------------------------------------------------------------
def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c))


def norm_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", strip_accents(s).lower()).strip()


def canonical_columns(cols) -> dict:
    mapping, used = {}, set()
    for c in cols:
        clean = str(c).strip().lstrip("﻿")
        words = set(norm_name(clean).split())
        new = None
        for kws, name in COLUMN_RULES:
            if set(kws) <= words and name not in used:
                new = name
                break
        if new is None:
            new = norm_name(clean).replace(" ", "_") or "col"
        used.add(new)
        mapping[c] = new
    return mapping


def _clean_text(x: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(x).strip().upper())


def normalize_text(s: pd.Series) -> pd.Series:
    """Maiúsculas, sem acentos e sem espaços duplicados (via mapa dos únicos)."""
    s = s.astype("string")
    mapping = {u: _clean_text(u) for u in s.dropna().unique()}
    return s.map(mapping).astype("string")


def empty_and_token_masks(s: pd.Series):
    """Devolve (vazio, token_nao_informado) como máscaras booleanas numpy."""
    up = s.astype("string").str.strip().str.upper().fillna("")
    empty = (up == "").to_numpy(dtype=bool)
    token = up.isin(NI_TOKENS).to_numpy(dtype=bool)
    return empty, token


def canon_situacao(s_norm: pd.Series) -> pd.Series:
    """Padroniza 'Situação Voo' (recebe série já normalizada)."""
    s = s_norm.astype("string")
    out = s.copy()
    nao_real = s.str.contains("NAO REALIZ", na=False).to_numpy(dtype=bool)
    canc = s.str.contains("CANCEL", na=False).to_numpy(dtype=bool)
    real = s.str.contains("REALIZ", na=False).to_numpy(dtype=bool) & ~nao_real & ~canc
    out = out.mask(nao_real, "NAO_REALIZADO")
    out = out.mask(canc, "CANCELADO")
    out = out.mask(real, "REALIZADO")
    empty, token = empty_and_token_masks(s)
    ni = s.isna().to_numpy(dtype=bool) | empty | token
    out = out.mask(ni, "NAO_INFORMADO")
    return out.astype("string")


def parse_datetime(s: pd.Series) -> pd.Series:
    """Converte texto em datetime tentando vários formatos (conta o que falhar)."""
    s = s.astype("string").str.strip()
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    todo = (s.notna() & (s.fillna("") != "")).to_numpy(dtype=bool)
    todo = pd.Series(todo, index=s.index)
    for fmt in DT_FORMATS:
        if not todo.any():
            break
        parsed = pd.to_datetime(s[todo], format=fmt, errors="coerce")
        ok = parsed.notna()
        if ok.any():
            out.loc[parsed.index[ok]] = parsed[ok].astype("datetime64[ns]")
            todo.loc[parsed.index[ok]] = False
    return out.dt.floor("s")  # descarta frações de segundo (irrelevantes para atrasos em minutos)


# ----------------------------------------------------------------------------
# Saídas (tabelas, figuras, json) + manifesto de rastreabilidade
# ----------------------------------------------------------------------------
def _upsert(path, row: dict, key: str) -> None:
    if path.exists():
        df = pd.read_csv(path)
        if key in df.columns:
            df = df[df[key] != row[key]]
        df = pd.concat([df, pd.DataFrame([row])], ignore_index=True) if len(df) else pd.DataFrame([row])
    else:
        df = pd.DataFrame([row])
    df.to_csv(path, index=False, encoding="utf-8-sig")


def register(script: str, path, desc: str) -> None:
    rel = str(path.relative_to(C.ROOT))
    _upsert(C.OUT / "manifesto_resultados.csv", {"arquivo": rel, "gerado_por": script, "descricao": desc}, "arquivo")


def save_table(df: pd.DataFrame, name: str, script: str, desc: str, index: bool = False):
    path = C.TAB / f"{name}.csv"
    df.to_csv(path, index=index, encoding="utf-8-sig")
    register(script, path, desc)
    return path


def save_fig(fig, name: str, script: str, desc: str):
    path = C.FIG / f"{name}.png"
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    register(script, path, desc)
    return path


def _json_default(o):
    if hasattr(o, "item"):
        return o.item()
    return str(o)


def save_json(obj: dict, name: str, script: str, desc: str):
    path = C.REP / f"{name}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, default=_json_default)
    register(script, path, desc)
    return path


def log_sample(nome: str, n_total: int, n_usado: int, motivo: str) -> None:
    _upsert(
        C.REP / "amostras_e_recortes.csv",
        {"analise": nome, "registros_disponiveis": int(n_total), "registros_usados": int(n_usado), "justificativa": motivo},
        "analise",
    )
