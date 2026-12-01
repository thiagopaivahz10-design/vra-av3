"""Etapa 1 — Importação dos arquivos brutos do VRA e conversão para Parquet.

Lê todos os .csv/.json/.txt de data/raw/, padroniza os NOMES das colunas
(sem alterar valores), concatena e grava data/processed/vra_raw.parquet.
Registra: nº de arquivos, registros, variáveis, tamanho em disco e razão CSV→Parquet.
"""
from __future__ import annotations

import json
import re
import time

import pandas as pd

from . import config as C
from .utils import canonical_columns, ensure_dirs, fmt_mb, log, save_json, save_table

SCRIPT = "ingest.py"
EXTS = {".csv", ".json", ".txt"}


def list_raw_files():
    return sorted(p for p in C.RAW.rglob("*") if p.is_file() and p.suffix.lower() in EXTS)


def _valid(df: pd.DataFrame) -> bool:
    m = set(canonical_columns(df.columns).values())
    return {"partida_prevista", "situacao"} <= m and df.shape[1] >= 6


def read_csv_robust(p) -> pd.DataFrame:
    """Tenta combinações de encoding/separador/linhas de cabeçalho a ignorar."""
    last = None
    for enc in ("utf-8-sig", "latin-1"):
        for sep in (";", ",", "\t"):
            for skip in (0, 1, 2):
                try:
                    df = pd.read_csv(
                        p, sep=sep, encoding=enc, dtype="string", skiprows=skip,
                        on_bad_lines="skip", keep_default_na=False, na_values=[],
                    )
                    if _valid(df):
                        log(f"    leitura: encoding={enc} sep={repr(sep)} skiprows={skip}")
                        return df
                except (UnicodeDecodeError, pd.errors.ParserError, pd.errors.EmptyDataError, ValueError) as e:
                    last = e
    raise ValueError(f"Não consegui interpretar {p.name}: {last}")


def read_json_robust(p) -> pd.DataFrame:
    txt = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            txt = p.read_text(encoding=enc)
            break
        except UnicodeDecodeError:
            continue
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        data = [json.loads(line) for line in txt.splitlines() if line.strip()]
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        data = lists[0] if lists else [data]
    df = pd.DataFrame(data).astype("string").fillna("")
    if not _valid(df):
        raise ValueError(f"JSON {p.name} não tem as colunas esperadas do VRA.")
    return df


def read_file(p) -> pd.DataFrame:
    return read_json_robust(p) if p.suffix.lower() == ".json" else read_csv_robust(p)


def main() -> None:
    ensure_dirs()
    t0 = time.time()
    files = list_raw_files()
    if not files:
        raise SystemExit("Nenhum arquivo em data/raw/. Baixe os arquivos mensais do VRA (veja o README).")

    frames, por_arquivo = [], []
    for p in files:
        log(f"[ingest] {p.name}")
        df = read_file(p)
        n_cols_orig = df.shape[1]
        df = df.rename(columns=canonical_columns(df.columns))
        df = df.loc[:, ~df.columns.duplicated()].copy()
        df["arquivo_origem"] = p.name
        m = re.search(r"(20\d{2})[-_]?(\d{2})", p.name)
        df["periodo_arquivo"] = f"{m.group(1)}-{m.group(2)}" if m else ""
        por_arquivo.append({
            "arquivo": p.name, "registros": len(df), "variaveis_originais": n_cols_orig,
            "tamanho_mb": fmt_mb(p.stat().st_size),
        })
        frames.append(df)

    full = pd.concat(frames, ignore_index=True).astype("string")
    out = C.PROC / "vra_raw.parquet"
    full.to_parquet(out, index=False, compression="snappy")

    tam_raw = sum(p.stat().st_size for p in files)
    resumo = {
        "arquivos_lidos": len(files),
        "registros_brutos": int(len(full)),
        "variaveis_originais_max": int(max(r["variaveis_originais"] for r in por_arquivo)),
        "variaveis_pos_ingestao": int(full.shape[1]),
        "tamanho_total_arquivos_brutos_mb": fmt_mb(tam_raw),
        "tamanho_parquet_mb": fmt_mb(out.stat().st_size),
        "razao_bruto_sobre_parquet": round(tam_raw / out.stat().st_size, 2),
        "periodos": sorted(set(full["periodo_arquivo"].dropna().unique())),
        "segundos": round(time.time() - t0, 1),
    }
    save_table(pd.DataFrame(por_arquivo), "00_arquivos_importados", SCRIPT, "Registros/variáveis/tamanho por arquivo importado")
    save_json(resumo, "00_resumo_ingestao", SCRIPT, "Volume total importado (registros, variáveis, MB)")
    log(json.dumps(resumo, ensure_ascii=False, indent=2))
    if len(full) < 50_000:
        log("ATENÇÃO: menos de 50.000 registros. Baixe mais meses (a atividade prefere > 50.000).")


if __name__ == "__main__":
    main()
