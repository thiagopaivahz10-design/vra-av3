"""Etapa 2 — Auditoria de qualidade da base BRUTA (antes de qualquer tratamento).

Gera evidências dos problemas reais: vazios/"não informado", duplicatas,
datas não convertidas, categorias inconsistentes, incoerências lógicas e outliers.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from . import config as C
from .utils import (DT_COLS, canon_situacao, empty_and_token_masks, ensure_dirs, log,
                    normalize_text, parse_datetime, save_fig, save_json, save_table)

SCRIPT = "audit.py"


def _desc(x: pd.Series) -> dict:
    x = x.dropna()
    if x.empty:
        return {}
    q1, q3 = x.quantile(.25), x.quantile(.75)
    iqr = q3 - q1
    return {
        "n": int(len(x)), "media": x.mean(), "mediana": x.median(), "desvio": x.std(),
        "min": x.min(), "p1": x.quantile(.01), "p99": x.quantile(.99), "max": x.max(),
        "assimetria": x.skew(), "curtose_excesso": x.kurt(),
        "outliers_iqr_sup": int((x > q3 + 1.5 * iqr).sum()), "outliers_iqr_inf": int((x < q1 - 1.5 * iqr).sum()),
        "acima_24h": int((x > C.ATRASO_MAX_MIN).sum()), "abaixo_limite_adiant": int((x < C.ADIANTAMENTO_MAX_MIN).sum()),
    }


def main() -> None:
    ensure_dirs()
    sns.set_theme(style="whitegrid")
    df = pd.read_parquet(C.PROC / "vra_raw.parquet")
    meta = [c for c in ("arquivo_origem", "periodo_arquivo") if c in df.columns]
    cols = [c for c in df.columns if c not in meta]
    n = len(df)
    res: dict = {"registros": n, "variaveis": len(cols)}

    # 1) Vazios e tokens "não informado" --------------------------------------
    rows = []
    for c in cols:
        e, t = empty_and_token_masks(df[c])
        rows.append({"coluna": c, "vazios": int(e.sum()), "tokens_nao_informado": int(t.sum()),
                     "pct_vazios": round(100 * e.mean(), 3), "pct_tokens": round(100 * t.mean(), 3),
                     "valores_unicos": int(df[c].nunique())})
    t_nulos = pd.DataFrame(rows)
    save_table(t_nulos, "01_auditoria_vazios_tokens", SCRIPT, "Vazios e tokens 'não informado' por coluna (base bruta)")

    # 2) Duplicatas -----------------------------------------------------------
    res["duplicatas_linha_inteira"] = int(df.duplicated(subset=cols).sum())
    keys = [k for k in ("empresa", "numero_voo", "origem", "destino", "partida_prevista") if k in df.columns]
    res["duplicatas_chave_voo"] = int(df.duplicated(subset=keys).sum())
    res["chave_voo"] = keys

    # 3) Conversão de datas ---------------------------------------------------
    parsed, rows = {}, []
    for c in DT_COLS:
        if c not in df.columns:
            continue
        p = parse_datetime(df[c])
        parsed[c] = p
        e, t = empty_and_token_masks(df[c])
        informado = ~(e | t)
        falhou = informado & p.isna().to_numpy()
        exemplos = df.loc[falhou, c].dropna().unique()[:3].tolist()
        frac = df[c].astype("string").str.contains(r"\.\d+$", na=False).to_numpy(dtype=bool)
        ex_frac = df.loc[frac, c].dropna().unique()[:2].tolist()
        rows.append({"coluna": c, "informados": int(informado.sum()), "convertidos": int(p.notna().sum()),
                     "falha_conversao": int(falhou.sum()), "exemplos_falha": " | ".join(map(str, exemplos)),
                     "com_fracao_de_segundo": int(frac.sum()), "exemplos_fracao": " | ".join(map(str, ex_frac))})
    save_table(pd.DataFrame(rows), "02_auditoria_datas", SCRIPT, "Taxa de conversão de datas/horários")

    # 4) Categorias inconsistentes -------------------------------------------
    rows = []
    for c, rgx in (("empresa", r"^[A-Z]{3}$"), ("origem", r"^[A-Z]{4}$"), ("destino", r"^[A-Z]{4}$"),
                   ("situacao", None), ("tipo_linha", None)):
        if c not in df.columns:
            continue
        nn = normalize_text(df[c])
        inval = np.nan
        if rgx:
            nz = nn.dropna()
            inval = int((~nz.str.match(rgx).fillna(False).astype(bool)).sum())
        rows.append({"coluna": c, "unicos_brutos": int(df[c].nunique()), "unicos_normalizados": int(nn.nunique()),
                     "variantes_colapsadas": int(df[c].nunique() - nn.nunique()), "codigos_formato_invalido": inval})
    save_table(pd.DataFrame(rows), "03_auditoria_categorias", SCRIPT, "Variantes de grafia e códigos inválidos")
    if "situacao" in df.columns:
        vc = df["situacao"].value_counts(dropna=False).head(30).rename_axis("situacao_bruta").reset_index(name="registros")
        save_table(vc, "03b_auditoria_situacao_valores", SCRIPT, "Valores brutos de Situação Voo")

    # 5) Incoerências lógicas -------------------------------------------------
    sit = canon_situacao(normalize_text(df["situacao"])) if "situacao" in df.columns else pd.Series("NAO_INFORMADO", index=df.index)
    sit = sit.fillna("NAO_INFORMADO")
    pp, pr, cp, cr = (parsed.get(c, pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")) for c in DT_COLS)
    res["status_bruto"] = sit.value_counts().to_dict()
    res["cancelados_com_horario_real"] = int(((sit == "CANCELADO") & (pr.notna() | cr.notna())).sum())
    res["realizados_sem_horario_real"] = int(((sit == "REALIZADO") & (pr.isna() | cr.isna())).sum())
    res["realizados_sem_horario_previsto"] = int(((sit == "REALIZADO") & (pp.isna() | cp.isna())).sum())
    res["realizados_sem_algum_horario"] = int(((sit == "REALIZADO") & (pp.isna() | cp.isna() | pr.isna() | cr.isna())).sum())
    res["chegada_real_antes_partida_real"] = int((cr < pr).sum())
    res["chegada_prevista_antes_partida_prevista"] = int((cp < pp).sum())

    # 6) Outliers de atraso ---------------------------------------------------
    ap = (pr - pp).dt.total_seconds() / 60
    ac = (cr - cp).dt.total_seconds() / 60
    d = pd.DataFrame({"atraso_partida_min": _desc(ap), "atraso_chegada_min": _desc(ac)}).T
    save_table(d.reset_index().rename(columns={"index": "variavel"}), "04_auditoria_outliers_atraso", SCRIPT,
               "Estatísticas e contagem de outliers de atraso (base bruta, sem filtros)")

    save_json(res, "01_resumo_auditoria", SCRIPT, "Principais números da auditoria de qualidade")

    # Figura ------------------------------------------------------------------
    fig, ax = plt.subplots(1, 3, figsize=(17, 4.6))
    t = t_nulos.sort_values("pct_vazios", ascending=True)
    ax[0].barh(t["coluna"], t["pct_vazios"] + t["pct_tokens"], color="#c0504d")
    ax[0].set_title("% vazio ou 'não informado' por coluna")
    ax[0].set_xlabel("%")
    x = ac.dropna()
    ax[1].hist(x.clip(-120, 360), bins=120, color="#4f81bd")
    ax[1].set_yscale("log")
    ax[1].set_title("Atraso de chegada bruto (min, truncado em -120/360)")
    ax[1].set_xlabel("minutos (escala log no eixo y)")
    sit.value_counts().plot.bar(ax=ax[2], color="#9bbb59")
    ax[2].set_title("Situação do voo (base bruta)")
    ax[2].tick_params(axis="x", rotation=30)
    save_fig(fig, "02_auditoria_qualidade", SCRIPT, "Painel de auditoria: ausentes, cauda de atrasos e status")
    log("[audit] ok")


if __name__ == "__main__":
    main()
