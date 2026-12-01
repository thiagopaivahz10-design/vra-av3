"""Etapa 3 — Limpeza e tratamento documentado (com impacto antes/depois).

Cada decisão é registrada em outputs/tables/10_log_limpeza.csv.
Princípio: NÃO apagar registros sem motivo forte. Problemas viram *flags*, e as
análises escolhem o subconjunto adequado (ex.: atrasos só em voos com horário real válido).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from . import config as C
from .utils import (DT_COLS, canon_situacao, empty_and_token_masks, ensure_dirs, fmt_mb, log,
                    normalize_text, parse_datetime, save_json, save_table)

SCRIPT = "clean.py"
TEXT_COLS = ["empresa", "origem", "destino", "situacao", "tipo_linha", "justificativa"]
CODE_RULES = {"empresa": r"^[A-Z]{3}$", "origem": r"^[A-Z]{4}$", "destino": r"^[A-Z]{4}$"}


def _delay_stats(x: pd.Series) -> dict:
    x = x.dropna()
    if x.empty:
        return {}
    return {"n": int(len(x)), "media": x.mean(), "mediana": x.median(), "desvio": x.std(),
            "min": x.min(), "max": x.max(), "p99": x.quantile(.99), "assimetria": x.skew(),
            "curtose_excesso": x.kurt()}


def main() -> None:
    ensure_dirs()
    raw = pd.read_parquet(C.PROC / "vra_raw.parquet")
    n0 = len(raw)
    meta = [c for c in ("arquivo_origem", "periodo_arquivo") if c in raw.columns]
    cols = [c for c in raw.columns if c not in meta]
    steps: list = []

    def step(nome, decisao, justificativa, antes, depois, afetados):
        steps.append({"etapa": nome, "decisao": decisao, "justificativa": justificativa,
                      "linhas_antes": int(antes), "linhas_depois": int(depois), "registros_afetados": int(afetados)})

    # ---- ANTES: atrasos sem nenhum tratamento -------------------------------
    pre = {c: parse_datetime(raw[c]) for c in DT_COLS if c in raw.columns}
    antes = {
        "atraso_partida_min": _delay_stats((pre["partida_real"] - pre["partida_prevista"]).dt.total_seconds() / 60),
        "atraso_chegada_min": _delay_stats((pre["chegada_real"] - pre["chegada_prevista"]).dt.total_seconds() / 60),
    }
    nulos_antes = {c: float(np.mean(empty_and_token_masks(raw[c])[0] | empty_and_token_masks(raw[c])[1]) * 100) for c in cols}

    df = raw.copy()

    # 1) Ausentes padronizados -------------------------------------------------
    conv, tot = [], 0
    for c in cols:
        e, t = empty_and_token_masks(df[c])
        conv.append({"coluna": c, "vazios_para_NA": int(e.sum()), "tokens_para_NA": int(t.sum())})
        tot += int((e | t).sum())
        df[c] = df[c].mask(e | t)
    save_table(pd.DataFrame(conv), "10b_limpeza_ausentes_convertidos", SCRIPT, "Vazios/tokens convertidos para NA")
    step("1. Ausentes", "Strings vazias e tokens ('NÃO INFORMADO', 'N/I', '-', ...) -> NA",
         "Uniformiza ausência; o caso 'voo realizado sem horário real' vira categoria própria (passo 7), não é imputado.",
         n0, n0, tot)

    # 2) Padronização de texto -------------------------------------------------
    rows, mudou = [], 0
    for c in TEXT_COLS:
        if c not in df.columns:
            continue
        ub = int(df[c].nunique())
        novo = normalize_text(df[c])
        mudou += int((novo.fillna("") != df[c].fillna("")).sum())
        df[c] = novo
        rows.append({"coluna": c, "unicos_antes": ub, "unicos_depois": int(df[c].nunique())})
    save_table(pd.DataFrame(rows), "10c_limpeza_padronizacao_categorias", SCRIPT, "Categorias antes/depois da padronização")
    step("2. Texto", "Maiúsculas, sem acentos, sem espaços duplicados",
         "Evita que 'Cancelado ' e 'CANCELADO' contem como categorias diferentes.", n0, n0, mudou)

    # 3) Códigos ICAO ----------------------------------------------------------
    inv_total, avisos = 0, []
    for c, rgx in CODE_RULES.items():
        if c not in df.columns:
            continue
        nn = df[c].notna().to_numpy(dtype=bool)
        ok = df[c].str.match(rgx).fillna(False).to_numpy(dtype=bool)
        inv = nn & ~ok
        if nn.sum() and ok[nn].mean() >= C.VALIDACAO_REGEX_MIN_OK:
            df.loc[inv, c] = pd.NA
            inv_total += int(inv.sum())
        elif nn.sum():
            avisos.append(f"{c}: só {ok[nn].mean():.0%} no formato {rgx}; regra NÃO aplicada")
    for a in avisos:
        log("[clean] AVISO " + a)
    step("3. Códigos", "Códigos ICAO fora do formato (empresa 3 letras; aeródromo 4 letras) -> NA",
         "Registro mantido (outras colunas são úteis); apenas o código inválido deixa de ser agrupado. " + " ".join(avisos),
         n0, n0, inv_total)

    # 4) Situação do voo -------------------------------------------------------
    if "situacao" in df.columns:
        df["situacao"] = canon_situacao(df["situacao"])
    else:
        df["situacao"] = "NAO_INFORMADO"
    step("4. Situação", "Rótulos -> {REALIZADO, CANCELADO, NAO_REALIZADO, NAO_INFORMADO}",
         "Base única de categorias para as análises de cancelamento.", n0, n0, int(len(df)))

    # 5) Duplicatas exatas -----------------------------------------------------
    n_dup = int(df.duplicated(subset=cols).sum())
    df = df.drop_duplicates(subset=cols, keep="first").reset_index(drop=True)
    keys = [k for k in ("empresa", "numero_voo", "origem", "destino", "partida_prevista") if k in df.columns]
    dup_chave = int(df.duplicated(subset=keys).sum())
    step("5. Duplicatas", "Remove linhas 100% idênticas (mantém a 1ª)",
         f"Mesmo voo/horários/situação repetido não é evento novo. Restam {dup_chave} repetições da chave "
         f"{keys} com valores diferentes (mantidas, pois podem ser correções/remarcações).", n0, len(df), n_dup)
    n1 = len(df)

    # 6) Datas -----------------------------------------------------------------
    falhas = 0
    for c in DT_COLS:
        if c in df.columns:
            informado = df[c].notna().to_numpy(dtype=bool)
            df[c] = parse_datetime(df[c])
            falhas += int((informado & df[c].isna().to_numpy()).sum())
        else:
            df[c] = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns]")
    step("6. Datas", "Conversão de texto para datetime (vários formatos)",
         "Valores informados mas não convertidos viram NaT e são contados.", n1, n1, falhas)

    # 7) Derivações, status e flags -------------------------------------------
    pp, pr, cp, cr = (df[c] for c in DT_COLS)
    df["atraso_partida_min"] = (pr - pp).dt.total_seconds() / 60
    df["atraso_chegada_min"] = (cr - cp).dt.total_seconds() / 60
    df["duracao_prevista_min"] = (cp - pp).dt.total_seconds() / 60
    df["duracao_real_min"] = (cr - pr).dt.total_seconds() / 60

    sit = df["situacao"]
    tem_real = pr.notna() & cr.notna() & pp.notna() & cp.notna()  # os 4 horários presentes
    status = pd.Series("OUTRO", index=df.index, dtype="object")
    status[sit == "REALIZADO"] = "REALIZADO_NAO_INFORMADO"
    status[(sit == "REALIZADO") & tem_real] = "REALIZADO_COMPLETO"
    status[sit == "CANCELADO"] = "CANCELADO"
    status[sit == "NAO_INFORMADO"] = "SITUACAO_NAO_INFORMADA"
    df["status_analitico"] = status.astype("string")
    df["flag_cancelado_com_horario"] = ((sit == "CANCELADO") & (pr.notna() | cr.notna())).to_numpy()
    df["flag_incoerente_temporal"] = ((df["duracao_prevista_min"] <= 0) | (df["duracao_real_min"] <= 0)).fillna(False).to_numpy()
    ext = ((df["atraso_partida_min"] > C.ATRASO_MAX_MIN) | (df["atraso_partida_min"] < C.ADIANTAMENTO_MAX_MIN)
           | (df["atraso_chegada_min"] > C.ATRASO_MAX_MIN) | (df["atraso_chegada_min"] < C.ADIANTAMENTO_MAX_MIN))
    df["flag_extremo_fisico"] = ext.fillna(False).to_numpy()
    df["valido_atraso"] = ((df["status_analitico"] == "REALIZADO_COMPLETO") & df["atraso_partida_min"].notna()
                           & df["atraso_chegada_min"].notna() & ~df["flag_incoerente_temporal"]
                           & ~df["flag_extremo_fisico"]).to_numpy()
    todas_na = [c for c in cols if df[c].isna().all()]
    if todas_na:
        step("1b. Colunas sem informação", f"Colunas 100% ausentes ({', '.join(todas_na)}) mantidas no Parquet, fora das análises",
             "Sem nenhum valor informado não há o que analisar (ex.: causas/justificativas dos atrasos).", n1, n1, len(todas_na) * n1)
    step("7a. Voo realizado sem algum horário (real ou previsto)", "Categoria própria REALIZADO_NAO_INFORMADO (não imputa)",
         "Sem os 4 horários não há atraso calculável; imputar distorceria. O volume e a distribuição desses casos viram objeto de análise.",
         n1, n1, int((df["status_analitico"] == "REALIZADO_NAO_INFORMADO").sum()))
    step("7b. Incoerências", "Cancelado com horário real -> sem atraso; duração <= 0 -> fora da análise de atraso",
         "Atraso de voo cancelado não faz sentido; duração <= 0 indica erro de registro.",
         n1, n1, int(df["flag_cancelado_com_horario"].sum() + df["flag_incoerente_temporal"].sum()))
    step("7c. Outliers", f"Atraso > {C.ATRASO_MAX_MIN} min ou < {C.ADIANTAMENTO_MAX_MIN} min -> fora da análise de atraso",
         "Limites físicos/operacionais (erro de data). Outliers estatísticos (IQR) NÃO são removidos: a cauda "
         "longa é fenômeno real (pane, clima) e o interesse gerencial está nela.",
         n1, n1, int(df["flag_extremo_fisico"].sum()))

    # 8) Variáveis de análise ---------------------------------------------------
    df["data_prevista"] = pp.dt.normalize()
    df["ano_mes"] = pp.dt.to_period("M").astype("string")
    df["dia_semana_num"] = pp.dt.dayofweek.astype("Int64")
    h = (pp + pd.Timedelta(hours=C.FUSO_OFFSET_HORAS)).dt.hour
    df["hora_partida_prevista"] = h.astype("Int64")
    df["faixa_horario"] = pd.cut(h.astype("float"), bins=[-0.1, 5.9, 11.9, 17.9, 23.9],
                                 labels=["Madrugada (0-5h)", "Manha (6-11h)", "Tarde (12-17h)", "Noite (18-23h)"]).astype("string")
    df["rota"] = (df["origem"] + "-" + df["destino"]).astype("string")
    adv = pd.Series(pd.NA, index=df.index, dtype="Int64")
    adv[df["status_analitico"] == "CANCELADO"] = 1
    v = df["valido_atraso"]
    adv[v] = (df.loc[v, "atraso_chegada_min"] > C.ATRASO_LIMITE_MIN).astype(int)
    df["evento_adverso"] = adv  # 1 = cancelado OU chegada > 15 min; 0 = pontual; NA = desconhecido

    # ---- DEPOIS --------------------------------------------------------------
    depois = {
        "atraso_partida_min": _delay_stats(df.loc[v, "atraso_partida_min"]),
        "atraso_chegada_min": _delay_stats(df.loc[v, "atraso_chegada_min"]),
    }
    comp = []
    for var in antes:
        for fase, d in (("antes (bruto)", antes[var]), ("depois (válidos)", depois[var])):
            comp.append({"variavel": var, "fase": fase, **d})
    save_table(pd.DataFrame(comp), "11_impacto_antes_depois_atrasos", SCRIPT, "Estatísticas de atraso antes/depois do tratamento")

    nulos = pd.DataFrame({"coluna": cols, "pct_ausente_antes": [round(nulos_antes[c], 3) for c in cols],
                          "pct_ausente_depois": [round(float(df[c].isna().mean() * 100), 3) for c in cols]})
    save_table(nulos, "11b_impacto_ausentes", SCRIPT, "% ausente por coluna antes/depois")

    st = df["status_analitico"].value_counts().rename_axis("status").reset_index(name="registros")
    st["pct"] = (100 * st["registros"] / len(df)).round(3)
    save_table(st, "11c_status_analitico", SCRIPT, "Distribuição final do status analítico")
    save_table(pd.DataFrame(steps), "10_log_limpeza", SCRIPT, "Log de decisões de limpeza com justificativa e impacto")

    out = C.PROC / "vra_clean.parquet"
    df.to_parquet(out, index=False, compression="snappy")
    vol = {
        "registros_brutos": n0, "registros_apos_limpeza": int(len(df)),
        "duplicatas_removidas": n_dup, "variaveis_brutas": len(cols), "variaveis_apos_limpeza": int(df.shape[1]),
        "registros_com_atraso_valido": int(v.sum()), "tamanho_parquet_limpo_mb": fmt_mb(out.stat().st_size),
        "volume_efetivamente_processado": "100% dos registros brutos (sem amostragem na preparação)",
    }
    save_json(vol, "10_volume_processado", SCRIPT, "Volume processado na limpeza")
    log(f"[clean] {n0} -> {len(df)} registros; {int(v.sum())} com atraso válido")


if __name__ == "__main__":
    main()
