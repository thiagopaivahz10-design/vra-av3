"""Etapa 5 — Análises estatísticas (descritiva, comparativa, associações e testes de robustez).

Foco "fora do óbvio":
  B. Ranking de empresas muda conforme a métrica (média x mediana x P90 x evento adverso).
  C. Efeito cascata ao longo do dia (hora x atraso).
  D. Associações com tamanho de efeito (Cramér V, epsilon², CLES) e recuperação de atraso em voo.
  E. Concentração de eventos adversos: é volume ou é problema específico?
  F. "Não informado" como sinal + análise de sensibilidade do ranking (cenários melhor/pior caso).
Com n grande, p-valores são sempre ~0; por isso o foco é tamanho de efeito e intervalos de confiança.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

from . import config as C
from .utils import ensure_dirs, log, log_sample, save_fig, save_json, save_table

SCRIPT = "analysis.py"
RES: dict = {}


# ----------------------------------------------------------------------------
# Auxiliares estatísticos
# ----------------------------------------------------------------------------
def wilson(k, n, z=1.96):
    k, n = np.asarray(k, float), np.asarray(n, float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = k / n
        d = 1 + z * z / n
        c = (p + z * z / (2 * n)) / d
        h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def cramers_v(ct: pd.DataFrame):
    ct = ct.loc[ct.sum(axis=1) > 0, ct.sum(axis=0) > 0]
    if ct.shape[0] < 2 or ct.shape[1] < 2:
        return np.nan, np.nan, np.nan, np.nan
    chi2, p, dof, _ = stats.chi2_contingency(ct, correction=False)
    n = ct.values.sum()
    r, k = ct.shape
    phi2c = max(0.0, chi2 / n - (k - 1) * (r - 1) / (n - 1))
    rc, kc = r - (r - 1) ** 2 / (n - 1), k - (k - 1) ** 2 / (n - 1)
    v = np.sqrt(phi2c / max(1e-12, min(kc - 1, rc - 1)))
    return chi2, p, dof, v


def gini(x) -> float:
    x = np.sort(np.asarray(x, float))
    x = x[x >= 0]
    if len(x) == 0 or x.sum() == 0:
        return np.nan
    cum = np.cumsum(x)
    return (len(x) + 1 - 2 * (cum / cum[-1]).sum()) / len(x)


def sample(df, n, nome, motivo):
    if len(df) > n:
        log_sample(nome, len(df), n, motivo)
        return df.sample(n, random_state=C.SEED)
    log_sample(nome, len(df), len(df), "sem amostragem (população completa)")
    return df


def interp_v(v):
    if pd.isna(v):
        return "n/d"
    return "desprezível" if v < .1 else "pequeno" if v < .3 else "moderado" if v < .5 else "grande"


# ----------------------------------------------------------------------------
# A. Descritiva
# ----------------------------------------------------------------------------
def sec_descritiva(df, v):
    n = len(df)
    st = df["status_analitico"].value_counts().rename_axis("status").reset_index(name="registros")
    st["pct"] = (100 * st["registros"] / n).round(3)
    save_table(st, "A1_status_analitico", SCRIPT, "Distribuição dos voos por status analítico")

    rows = []
    for col in ["atraso_partida_min", "atraso_chegada_min"]:
        x = v[col].dropna()
        rows.append({"variavel": col, "n": len(x), "media": x.mean(), "mediana": x.median(), "desvio": x.std(),
                     "cv": x.std() / x.mean() if x.mean() else np.nan, "assimetria": x.skew(), "curtose_excesso": x.kurt(),
                     "p5": x.quantile(.05), "p25": x.quantile(.25), "p75": x.quantile(.75), "p90": x.quantile(.9),
                     "p95": x.quantile(.95), "p99": x.quantile(.99), "max": x.max(),
                     "pct_atraso_gt15": 100 * (x > C.ATRASO_LIMITE_MIN).mean(), "pct_adiantado": 100 * (x < 0).mean()})
    desc = pd.DataFrame(rows)
    save_table(desc, "A2_descritiva_atrasos", SCRIPT, "Estatísticas descritivas dos atrasos (voos com horário real válido)")

    x = v["atraso_chegada_min"]
    RES["A_media_atraso_chegada"] = float(x.mean())
    RES["A_mediana_atraso_chegada"] = float(x.median())
    RES["A_p90_atraso_chegada"] = float(x.quantile(.9))
    RES["A_media_menos_mediana_min"] = float(x.mean() - x.median())
    RES["A_pct_chegada_gt15_entre_validos"] = float(100 * (x > C.ATRASO_LIMITE_MIN).mean())
    RES["A_taxa_cancelamento_pct"] = float(100 * (df["status_analitico"] == "CANCELADO").mean())
    RES["A_taxa_realizado_sem_horario_pct"] = float(100 * (df["status_analitico"] == "REALIZADO_NAO_INFORMADO").mean())

    d = df.assign(canc=(df["status_analitico"] == "CANCELADO"), ni=(df["status_analitico"] == "REALIZADO_NAO_INFORMADO"))
    m = d.groupby("ano_mes").agg(n_voos=("canc", "size"), taxa_cancel=("canc", "mean"), taxa_ni=("ni", "mean"))
    mv = v.groupby("ano_mes")["atraso_chegada_min"].agg(mediana="median", p90=lambda s: s.quantile(.9))
    m = m.join(mv).reset_index()
    save_table(m, "A3_serie_mensal", SCRIPT, "Série mensal: volume, cancelamento, não informado, mediana e P90 do atraso")

    fig, ax = plt.subplots(1, 3, figsize=(18, 4.6))
    ax[0].hist(x.clip(-60, 240), bins=150, color="#4f81bd")
    ax[0].axvline(x.mean(), color="red", ls="--", label=f"média {x.mean():.1f}")
    ax[0].axvline(x.median(), color="green", ls="--", label=f"mediana {x.median():.1f}")
    ax[0].set_yscale("log")
    ax[0].legend()
    ax[0].set_title("Atraso de chegada (min) — cauda longa")
    ax[1].plot(m["ano_mes"], 100 * m["taxa_cancel"], marker="o", label="% cancelados")
    ax[1].plot(m["ano_mes"], 100 * m["taxa_ni"], marker="s", label="% realizado s/ horário real")
    ax[1].legend()
    ax[1].tick_params(axis="x", rotation=45)
    ax[1].set_title("Cancelamentos e 'não informado' por mês (%)")
    ax[2].plot(m["ano_mes"], m["mediana"], marker="o", label="mediana")
    ax[2].plot(m["ano_mes"], m["p90"], marker="s", label="P90")
    ax[2].legend()
    ax[2].tick_params(axis="x", rotation=45)
    ax[2].set_title("Atraso de chegada: mediana x P90 por mês (min)")
    save_fig(fig, "A_descritiva", SCRIPT, "Distribuição do atraso e séries mensais")


# ----------------------------------------------------------------------------
# B. Empresas
# ----------------------------------------------------------------------------
def sec_empresas(df, v):
    d = df[df["empresa"].notna()]
    cnt = d["empresa"].value_counts()
    keep = cnt[cnt >= C.MIN_VOOS_EMPRESA].index
    d = d[d["empresa"].isin(keep)].copy()
    d["is_canc"] = d["status_analitico"] == "CANCELADO"
    d["is_ni"] = d["status_analitico"] == "REALIZADO_NAO_INFORMADO"
    d["is_val"] = d["valido_atraso"]
    d["is_late"] = d["valido_atraso"] & (d["atraso_chegada_min"] > C.ATRASO_LIMITE_MIN)
    g = d.groupby("empresa").agg(n_voos=("is_canc", "size"), n_canc=("is_canc", "sum"), n_ni=("is_ni", "sum"),
                                 n_val=("is_val", "sum"), n_late=("is_late", "sum"))
    vv = v[v["empresa"].isin(keep)].groupby("empresa")["atraso_chegada_min"].agg(
        media="mean", mediana="median", p90=lambda s: s.quantile(.9))
    comp = g.join(vv)
    comp["taxa_cancel"] = comp["n_canc"] / comp["n_voos"]
    comp["taxa_ni"] = comp["n_ni"] / comp["n_voos"]
    # Cenários para o tratamento de "realizado sem horário" (seção F usa o mesmo quadro)
    comp["adverso_S1_completo"] = (comp["n_canc"] + comp["n_late"]) / (comp["n_canc"] + comp["n_val"])
    comp["adverso_S2_ni_ok"] = (comp["n_canc"] + comp["n_late"]) / (comp["n_canc"] + comp["n_val"] + comp["n_ni"])
    comp["adverso_S3_ni_ruim"] = (comp["n_canc"] + comp["n_late"] + comp["n_ni"]) / (comp["n_canc"] + comp["n_val"] + comp["n_ni"])
    lo, hi = wilson(comp["n_canc"] + comp["n_late"], comp["n_canc"] + comp["n_val"])
    comp["adverso_S1_ic_inf"], comp["adverso_S1_ic_sup"] = lo, hi
    comp = comp[comp["n_val"] >= C.MIN_VALIDOS_GRUPO_KW].sort_values("n_voos", ascending=False)
    save_table(comp.reset_index(), "B1_empresas_kpis", SCRIPT, "KPIs por empresa: volume, cancelamento, atraso (média/mediana/P90), evento adverso com IC")

    # Kruskal-Wallis + epsilon²
    grupos = [v.loc[v["empresa"] == e, "atraso_chegada_min"].to_numpy() for e in comp.index]
    H, p = stats.kruskal(*grupos)
    ntot = sum(len(x) for x in grupos)
    RES["B_kruskal_empresas_H"] = float(H)
    RES["B_kruskal_empresas_p"] = float(p)
    RES["B_epsilon2_empresas"] = float(H / (ntot - 1))
    RES["B_n_empresas_analisadas"] = int(len(comp))

    # Estabilidade do ranking (menor = melhor)
    rk = pd.DataFrame({"rank_media": comp["media"].rank(), "rank_mediana": comp["mediana"].rank(),
                       "rank_p90": comp["p90"].rank(), "rank_evento_adverso": comp["adverso_S1_completo"].rank()})
    save_table(rk.reset_index(), "B2_ranking_por_metrica", SCRIPT, "Posição de cada empresa por métrica (1 = melhor)")
    corr = rk.corr(method="spearman")
    save_table(corr.reset_index(), "B2b_correlacao_rankings", SCRIPT, "Spearman entre rankings de empresas por métrica")
    tau, ptau = stats.kendalltau(rk["rank_media"], rk["rank_evento_adverso"])
    RES["B_kendall_media_vs_evento_adverso"] = float(tau)
    RES["B_max_mudanca_posicao_media_vs_adverso"] = int((rk["rank_media"] - rk["rank_evento_adverso"]).abs().max())

    fig, ax = plt.subplots(1, 2, figsize=(15, max(5, 0.42 * len(comp))))
    top = comp.head(15).sort_values("adverso_S1_completo")
    y = np.arange(len(top))
    ax[0].errorbar(100 * top["adverso_S1_completo"], y,
                   xerr=[100 * (top["adverso_S1_completo"] - top["adverso_S1_ic_inf"]),
                         100 * (top["adverso_S1_ic_sup"] - top["adverso_S1_completo"])], fmt="o", color="#c0504d")
    ax[0].set_yticks(y)
    ax[0].set_yticklabels(top.index)
    ax[0].set_title("Evento adverso (cancelado ou chegada > 15 min), IC 95% Wilson (%)")
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="RdYlGn", vmin=-1, vmax=1, ax=ax[1])
    ax[1].set_title("Spearman entre rankings (a métrica muda o ranking?)")
    save_fig(fig, "B_empresas", SCRIPT, "Evento adverso por empresa (IC) e estabilidade dos rankings")

    # Bootstrap da mediana
    rng = np.random.default_rng(C.SEED)
    rows = []
    for e in comp.head(15).index:
        x = v.loc[v["empresa"] == e, "atraso_chegada_min"].to_numpy()
        n_orig = len(x)
        if n_orig > C.AMOSTRA_BOOTSTRAP:
            x = rng.choice(x, C.AMOSTRA_BOOTSTRAP, replace=False)
        idx = rng.integers(0, len(x), size=(C.N_BOOT, len(x)))
        meds = np.median(x[idx], axis=1)
        lo_, hi_ = np.percentile(meds, [2.5, 97.5])
        rows.append({"empresa": e, "n_validos": n_orig, "n_usado_bootstrap": len(x), "mediana": np.median(x), "ic95_inf": lo_, "ic95_sup": hi_})
    log_sample("B3_bootstrap_mediana", int(comp.head(15)["n_val"].sum()), int(sum(r["n_usado_bootstrap"] for r in rows)),
               f"Até {C.AMOSTRA_BOOTSTRAP} voos por empresa e {C.N_BOOT} reamostragens (custo computacional).")
    save_table(pd.DataFrame(rows), "B3_bootstrap_mediana_atraso", SCRIPT, "IC 95% bootstrap da mediana do atraso de chegada")
    return comp, keep


# ----------------------------------------------------------------------------
# C. Faixas de horário
# ----------------------------------------------------------------------------
def sec_horario(df, v):
    h = v.dropna(subset=["hora_partida_prevista"]).groupby("hora_partida_prevista")["atraso_chegada_min"].agg(
        n="size", mediana="median", p90=lambda s: s.quantile(.9))
    d = df.dropna(subset=["hora_partida_prevista"]).assign(canc=lambda x: x["status_analitico"] == "CANCELADO")
    h = h.join(d.groupby("hora_partida_prevista")["canc"].mean().rename("taxa_cancel")).reset_index()
    h["hora_partida_prevista"] = h["hora_partida_prevista"].astype(int)
    save_table(h, "C1_atraso_por_hora", SCRIPT, "Mediana/P90 do atraso e cancelamento por hora prevista de partida")

    fig, ax = plt.subplots(figsize=(11, 4.8))
    ax.plot(h["hora_partida_prevista"], h["mediana"], marker="o", label="mediana (min)")
    ax.plot(h["hora_partida_prevista"], h["p90"], marker="s", label="P90 (min)")
    ax2 = ax.twinx()
    ax2.bar(h["hora_partida_prevista"], 100 * h["taxa_cancel"], alpha=.2, color="gray", label="% cancelados")
    ax.set_xlabel("hora prevista de partida")
    ax.set_title("Efeito cascata: atraso cresce ao longo do dia?")
    ax.legend(loc="upper left")
    save_fig(fig, "C_atraso_por_hora", SCRIPT, "Atraso e cancelamento por hora do dia")

    ordem = ["Madrugada (0-5h)", "Manha (6-11h)", "Tarde (12-17h)", "Noite (18-23h)"]
    grupos = {f: v.loc[v["faixa_horario"] == f, "atraso_chegada_min"].to_numpy() for f in ordem}
    grupos = {k: x for k, x in grupos.items() if len(x) >= 30}
    if len(grupos) >= 2:
        H, p = stats.kruskal(*grupos.values())
        ntot = sum(len(x) for x in grupos.values())
        RES["C_kruskal_faixas_H"], RES["C_kruskal_faixas_p"], RES["C_epsilon2_faixas"] = float(H), float(p), float(H / (ntot - 1))
        pares = list(itertools.combinations(grupos.keys(), 2))
        rng = np.random.default_rng(C.SEED)
        rows = []
        for a, b in pares:
            xa, xb = grupos[a], grupos[b]
            xa_s = rng.choice(xa, min(len(xa), C.AMOSTRA_TESTES), replace=False)
            xb_s = rng.choice(xb, min(len(xb), C.AMOSTRA_TESTES), replace=False)
            U, pp = stats.mannwhitneyu(xa_s, xb_s, alternative="two-sided")
            cles = U / (len(xa_s) * len(xb_s))
            rows.append({"grupo_a": a, "grupo_b": b, "mediana_a": np.median(xa), "mediana_b": np.median(xb),
                         "CLES_P(a>b)": cles, "rank_biserial": 2 * cles - 1, "p_bonferroni": min(1.0, pp * len(pares))})
        log_sample("C2_mannwhitney_faixas", int(sum(len(x) for x in grupos.values())),
                   int(sum(min(len(x), C.AMOSTRA_TESTES) for x in grupos.values())),
                   f"Mann-Whitney pareado com até {C.AMOSTRA_TESTES} observações por faixa (n enorme; efeito é o que importa).")
        save_table(pd.DataFrame(rows), "C2_comparacoes_pareadas_faixas", SCRIPT, "Mann-Whitney entre faixas (Bonferroni) com tamanho de efeito")
    s = sample(v.dropna(subset=["hora_partida_prevista"]), C.AMOSTRA_TESTES, "C3_spearman_hora_atraso", "Correlação em amostra aleatória")
    rho, p = stats.spearmanr(s["hora_partida_prevista"].astype(float), s["atraso_partida_min"])
    RES["C_spearman_hora_atraso_partida"] = float(rho)


# ----------------------------------------------------------------------------
# D. Associações
# ----------------------------------------------------------------------------
def sec_associacoes(df, v, keep):
    d = df[df["status_analitico"].isin(["CANCELADO", "REALIZADO_COMPLETO", "REALIZADO_NAO_INFORMADO"])].copy()
    d["cancelado"] = (d["status_analitico"] == "CANCELADO").astype(int)
    rows = []
    for var in ["empresa", "faixa_horario", "tipo_linha", "dia_semana_num", "ano_mes"]:
        if var not in d.columns or d[var].notna().sum() == 0:
            continue
        dd = d[d[var].notna()]
        if var == "empresa":
            dd = dd[dd["empresa"].isin(keep)]
        ct = pd.crosstab(dd[var], dd["cancelado"])
        chi2, p, dof, V = cramers_v(ct)
        taxa = dd.groupby(var)["cancelado"].mean()
        rows.append({"variavel": var, "chi2": chi2, "gl": dof, "p_valor": p, "cramers_v": V, "magnitude": interp_v(V),
                     "taxa_cancel_min_pct": 100 * taxa.min(), "taxa_cancel_max_pct": 100 * taxa.max(), "n": len(dd)})
    tab = pd.DataFrame(rows)
    save_table(tab, "D1_associacao_cancelamento", SCRIPT, "Qui-quadrado e V de Cramér: cancelamento x variáveis")
    RES["D_cramers_v_cancelamento"] = {r["variavel"]: float(r["cramers_v"]) for r in rows}

    s = sample(v, C.AMOSTRA_TESTES, "D2_spearman_matriz", "Matriz de correlação de Spearman em amostra aleatória")
    s = s.assign(recuperacao_min=s["atraso_partida_min"] - s["atraso_chegada_min"])
    cols = ["atraso_partida_min", "atraso_chegada_min", "duracao_prevista_min", "hora_partida_prevista", "dia_semana_num", "recuperacao_min"]
    cm = s[cols].astype(float).corr(method="spearman")
    save_table(cm.reset_index(), "D2_correlacao_spearman", SCRIPT, "Matriz de Spearman entre variáveis numéricas")
    RES["D_spearman_partida_chegada"] = float(cm.loc["atraso_partida_min", "atraso_chegada_min"])
    RES["D_spearman_duracao_recuperacao"] = float(cm.loc["duracao_prevista_min", "recuperacao_min"])

    atr = s[s["atraso_partida_min"] > C.ATRASO_LIMITE_MIN].copy()
    if len(atr) > 100:
        atr["faixa_duracao"] = pd.qcut(atr["duracao_prevista_min"], 5, duplicates="drop").astype(str)
        rec = atr.groupby("faixa_duracao", sort=False).agg(n=("recuperacao_min", "size"), mediana_recuperacao_min=("recuperacao_min", "median"),
                                                          pct_recuperou_ge5=("recuperacao_min", lambda x: 100 * (x >= 5).mean())).reset_index()
        save_table(rec, "D3_recuperacao_por_duracao", SCRIPT, "Voos que saíram atrasados: tempo recuperado por faixa de duração")
        rho, _ = stats.spearmanr(atr["duracao_prevista_min"], atr["recuperacao_min"])
        RES["D_spearman_duracao_recuperacao_entre_atrasados"] = float(rho)
    else:
        rec = pd.DataFrame()

    fig, ax = plt.subplots(1, 2, figsize=(15, 5))
    sns.heatmap(cm, annot=True, fmt=".2f", cmap="coolwarm", vmin=-1, vmax=1, ax=ax[0])
    ax[0].set_title("Spearman (amostra)")
    if len(rec):
        ax[1].bar(range(len(rec)), rec["mediana_recuperacao_min"], color="#4bacc6")
        ax[1].set_xticks(range(len(rec)))
        ax[1].set_xticklabels(rec["faixa_duracao"], rotation=25, ha="right")
        ax[1].set_title("Voos que saíram atrasados: mediana de minutos recuperados no ar")
    save_fig(fig, "D_associacoes", SCRIPT, "Correlações e recuperação de atraso por duração do voo")


# ----------------------------------------------------------------------------
# E. Concentração
# ----------------------------------------------------------------------------
def sec_concentracao(df):
    k = df[df["evento_adverso"].notna()].copy()
    k["adv"] = k["evento_adverso"].astype(int)
    rt = k.dropna(subset=["rota"]).groupby("rota").agg(n=("adv", "size"), adv=("adv", "sum"))
    g_n, g_a = gini(rt["n"]), gini(rt["adv"])
    top = max(1, int(round(0.1 * len(rt))))
    topv = rt.sort_values("n", ascending=False).head(top)
    RES["E_gini_voos_por_rota"], RES["E_gini_adversos_por_rota"] = float(g_n), float(g_a)
    RES["E_top10pct_rotas_pct_voos"] = float(100 * topv["n"].sum() / rt["n"].sum())
    RES["E_top10pct_rotas_pct_adversos"] = float(100 * topv["adv"].sum() / max(1, rt["adv"].sum()))
    rt["taxa"] = rt["adv"] / rt["n"]
    rt["ic_inf"], rt["ic_sup"] = wilson(rt["adv"], rt["n"])
    rq = rt[rt["n"] >= C.MIN_VOOS_ROTA].sort_values("ic_inf", ascending=False)
    save_table(rq.head(30).reset_index(), "E1_rotas_piores_limite_inferior_IC", SCRIPT,
               "Rotas com pior taxa de evento adverso (ordenadas pelo limite inferior do IC de Wilson, conservador)")

    ap = k.dropna(subset=["origem"]).groupby("origem").agg(n=("adv", "size"), adv=("adv", "sum"))
    ap = ap[ap["n"] >= C.MIN_VOOS_AEROPORTO].copy()
    ap["taxa"] = ap["adv"] / ap["n"]
    ap["ic_inf"], ap["ic_sup"] = wilson(ap["adv"], ap["n"])
    save_table(ap.sort_values("ic_inf", ascending=False).reset_index(), "E2_aeroportos_origem", SCRIPT,
               "Aeroportos de origem: volume, taxa de evento adverso e IC")
    if len(ap) >= 5:
        rho, p = stats.spearmanr(ap["n"], ap["taxa"])
        RES["E_spearman_volume_taxa_aeroportos"] = float(rho)
        RES["E_n_aeroportos"] = int(len(ap))

    def lorenz(x):
        x = np.sort(np.asarray(x, float))
        c = np.insert(np.cumsum(x) / x.sum(), 0, 0)
        return np.linspace(0, 1, len(c)), c

    fig, ax = plt.subplots(1, 2, figsize=(14, 5))
    xa, ya = lorenz(rt["n"])
    xb, yb = lorenz(rt["adv"])
    ax[0].plot(xa, ya, label=f"voos (Gini {g_n:.2f})")
    ax[0].plot(xb, yb, label=f"eventos adversos (Gini {g_a:.2f})")
    ax[0].plot([0, 1], [0, 1], "k:", lw=1)
    ax[0].legend()
    ax[0].set_title("Curva de Lorenz por rota")
    ax[0].set_xlabel("fração acumulada de rotas")
    if len(ap):
        ax[1].scatter(ap["n"], 100 * ap["taxa"], alpha=.6)
        ax[1].set_xscale("log")
        ax[1].set_xlabel("voos (log)")
        ax[1].set_ylabel("% evento adverso")
        ax[1].set_title("Aeroportos de origem: volume x taxa adversa")
    save_fig(fig, "E_concentracao", SCRIPT, "Concentração de voos/eventos adversos por rota e volume x taxa por aeroporto")


# ----------------------------------------------------------------------------
# F. "Não informado" como sinal + sensibilidade
# ----------------------------------------------------------------------------
def sec_nao_informado(df, comp, keep):
    r = df[df["status_analitico"].isin(["REALIZADO_COMPLETO", "REALIZADO_NAO_INFORMADO"])].copy()
    r["ni"] = (r["status_analitico"] == "REALIZADO_NAO_INFORMADO").astype(int)
    rows = []
    top_orig = r["origem"].value_counts().head(30).index
    for var in ["empresa", "ano_mes", "origem", "tipo_linha"]:
        if var not in r.columns or r[var].notna().sum() == 0:
            continue
        dd = r[r[var].notna()]
        if var == "empresa":
            dd = dd[dd["empresa"].isin(keep)]
        if var == "origem":
            dd = dd[dd["origem"].isin(top_orig)]
        chi2, p, dof, V = cramers_v(pd.crosstab(dd[var], dd["ni"]))
        t = dd.groupby(var)["ni"].mean()
        rows.append({"variavel": var, "chi2": chi2, "gl": dof, "p_valor": p, "cramers_v": V, "magnitude": interp_v(V),
                     "taxa_ni_min_pct": 100 * t.min(), "taxa_ni_max_pct": 100 * t.max(), "n": len(dd)})
    save_table(pd.DataFrame(rows), "F1_associacao_nao_informado", SCRIPT,
               "O 'realizado sem horário real' é aleatório? Qui-quadrado e V de Cramér")
    RES["F_cramers_v_nao_informado"] = {x["variavel"]: float(x["cramers_v"]) for x in rows}

    sc = comp[["n_voos", "n_ni", "taxa_ni", "adverso_S1_completo", "adverso_S2_ni_ok", "adverso_S3_ni_ruim"]].copy()
    for c in ["adverso_S1_completo", "adverso_S2_ni_ok", "adverso_S3_ni_ruim"]:
        sc["rank_" + c.split("_")[1]] = sc[c].rank()
    sc["amplitude_cenarios_pp"] = 100 * (sc[["adverso_S2_ni_ok", "adverso_S3_ni_ruim"]].max(axis=1) - sc[["adverso_S2_ni_ok", "adverso_S3_ni_ruim"]].min(axis=1))
    sc["mudanca_max_posicao"] = sc[["rank_S1", "rank_S2", "rank_S3"]].max(axis=1) - sc[["rank_S1", "rank_S2", "rank_S3"]].min(axis=1)
    save_table(sc.reset_index(), "F2_sensibilidade_cenarios", SCRIPT,
               "Taxa de evento adverso por empresa sob 3 tratamentos do 'não informado' e variação do ranking")
    t13, _ = stats.kendalltau(sc["rank_S2"], sc["rank_S3"])
    RES["F_kendall_ranking_melhor_vs_pior_caso"] = float(t13)
    RES["F_max_mudanca_posicao_empresa"] = int(sc["mudanca_max_posicao"].max())
    RES["F_amplitude_max_cenarios_pp"] = float(sc["amplitude_cenarios_pp"].max())

    top = sc.sort_values("n_voos", ascending=False).head(15).sort_values("adverso_S1_completo")
    y = np.arange(len(top))
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.hlines(y, 100 * top["adverso_S2_ni_ok"], 100 * top["adverso_S3_ni_ruim"], color="#999", lw=4)
    ax.scatter(100 * top["adverso_S1_completo"], y, color="#c0504d", zorder=3, label="S1: ignora 'não informado'")
    ax.set_yticks(y)
    ax.set_yticklabels(top.index)
    ax.set_xlabel("% evento adverso (barra cinza = melhor/pior caso para o 'não informado')")
    ax.set_title("Quanto o 'não informado' pode mudar a leitura gerencial?")
    ax.legend(loc="lower right")
    save_fig(fig, "F_sensibilidade_nao_informado", SCRIPT, "Faixa de variação do evento adverso por empresa conforme o tratamento do 'não informado'")


def main() -> None:
    ensure_dirs()
    sns.set_theme(style="whitegrid")
    df = pd.read_parquet(C.PROC / "vra_clean.parquet")
    v = df[df["valido_atraso"]].copy()
    RES["N_registros_analisados"] = int(len(df))
    RES["N_registros_atraso_valido"] = int(len(v))
    if len(v) == 0:
        raise SystemExit("Nenhum voo com atraso válido. Verifique a conversão de datas/horários (outputs/tables/02_auditoria_datas.csv).")

    sec_descritiva(df, v)
    comp, keep = sec_empresas(df, v)
    sec_horario(df, v)
    sec_associacoes(df, v, keep)
    sec_concentracao(df)
    sec_nao_informado(df, comp, keep)
    save_json(RES, "30_resultados_chave", SCRIPT, "Números-chave para o relatório e o vídeo")
    log("[analysis] ok")


if __name__ == "__main__":
    main()
