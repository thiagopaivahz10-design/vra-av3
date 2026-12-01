"""Etapa 4 — Diagnóstico de normalização / transformação.

Pergunta: PRECISAMOS transformar ou reescalar as variáveis? Resposta baseada em evidência:
assimetria, curtose, diferença de escala e o que cada técnica estatística exige.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats

from . import config as C
from .utils import ensure_dirs, log, log_sample, save_fig, save_json, save_table

SCRIPT = "transform_diag.py"


def _row(nome, var, x):
    x = pd.Series(x)
    z = (x - x.mean()) / x.std()
    samp = z.sample(min(len(z), 5000), random_state=C.SEED)
    ks = stats.kstest(samp, "norm").statistic  # distância à normal (não usar p-valor com n grande)
    return {"variavel": var, "transformacao": nome, "assimetria": x.skew(), "curtose_excesso": x.kurt(),
            "ks_distancia_normal": ks}


def main() -> None:
    ensure_dirs()
    sns.set_theme(style="whitegrid")
    df = pd.read_parquet(C.PROC / "vra_clean.parquet",
                         columns=["valido_atraso", "atraso_partida_min", "atraso_chegada_min",
                                  "duracao_prevista_min", "hora_partida_prevista", "dia_semana_num"])
    v = df[df["valido_atraso"]].copy()
    rows, lambdas = [], {}
    fig, axes = plt.subplots(2, 4, figsize=(20, 8))

    for i, col in enumerate(["atraso_partida_min", "atraso_chegada_min"]):
        x = v[col].dropna().astype(float)
        n = len(x)
        slog = np.sign(x) * np.log1p(np.abs(x))
        shifted = np.log1p(x - x.min())
        s = x.sample(min(n, C.AMOSTRA_TRANSFORM), random_state=C.SEED)
        log_sample(f"transform_yeojohnson_lambda_{col}", n, len(s), "Lambda de Yeo-Johnson estimado em amostra; aplicado a todos os registros.")
        _, lam = stats.yeojohnson(s.to_numpy())
        yj = pd.Series(stats.yeojohnson(x.to_numpy(), lmbda=lam), index=x.index)
        rank_norm = pd.Series(stats.norm.ppf((x.rank() - 0.5) / n), index=x.index)
        robust = (x - x.median()) / (x.quantile(.75) - x.quantile(.25))
        lambdas[col] = float(lam)
        for nome, ser in (("original", x), ("log com deslocamento", shifted), ("log com sinal", slog),
                          ("Yeo-Johnson", yj), ("rank->normal", rank_norm), ("escala robusta (so escala)", robust)):
            rows.append(_row(nome, col, ser))

        axes[i, 0].hist(x.clip(x.quantile(.01), x.quantile(.99)), bins=100, color="#4f81bd")
        axes[i, 0].set_title(f"{col}: original (p1-p99)")
        axes[i, 1].hist(slog, bins=100, color="#9bbb59")
        axes[i, 1].set_title("log com sinal")
        axes[i, 2].hist(yj, bins=100, color="#f79646")
        axes[i, 2].set_title(f"Yeo-Johnson (lambda={lam:.2f})")
        stats.probplot(slog.sample(min(n, 20000), random_state=C.SEED), dist="norm", plot=axes[i, 3])
        axes[i, 3].set_title("QQ-plot (log com sinal)")
    save_fig(fig, "03_normalizacao_transformacoes", SCRIPT, "Histogramas antes/depois das transformações e QQ-plot")

    tab = pd.DataFrame(rows)
    save_table(tab, "20_diagnostico_transformacoes", SCRIPT, "Assimetria/curtose por transformação")

    # Escala das variáveis numéricas ------------------------------------------
    num = ["atraso_partida_min", "atraso_chegada_min", "duracao_prevista_min", "hora_partida_prevista", "dia_semana_num"]
    esc = v[num].astype(float).describe().T[["count", "mean", "std", "min", "max"]]
    esc["amplitude"] = esc["max"] - esc["min"]
    save_table(esc.reset_index().rename(columns={"index": "variavel"}), "21_diagnostico_escala", SCRIPT,
               "Média, desvio e amplitude das variáveis numéricas (evidência de escalas diferentes)")

    orig = tab[tab.transformacao == "original"].set_index("variavel")
    melhor = tab[tab.transformacao.isin(["log com sinal", "Yeo-Johnson", "log com deslocamento"])].sort_values("assimetria", key=abs)
    decisoes = {
        "assimetria_original": orig["assimetria"].to_dict(),
        "curtose_original": orig["curtose_excesso"].to_dict(),
        "lambda_yeojohnson": lambdas,
        "decisao_1_transformar": "SIM, apenas para visualização e para eventuais métodos paramétricos (distribuição muito assimétrica "
                                 "e de cauda pesada). A variável original é mantida em minutos para interpretação gerencial.",
        "decisao_2_testes": "Testes baseados em postos (Kruskal-Wallis, Mann-Whitney, Spearman) são invariantes a transformações "
                            "monotônicas; por isso são usados no lugar de ANOVA/Pearson, sem depender da transformação.",
        "decisao_3_padronizacao": "Z-score/min-max NÃO aplicados: não há modelos baseados em distância (k-means/PCA/regularização). "
                                  "Reescalar não corrige assimetria e só alteraria a unidade dos minutos. Seria necessário se "
                                  "variáveis de escalas muito diferentes (ver tabela 21) entrassem juntas em uma métrica de distância.",
        "melhor_transformacao_por_variavel": melhor.groupby("variavel").first()["transformacao"].to_dict(),
    }
    save_json(decisoes, "20_decisoes_normalizacao", SCRIPT, "Decisões e justificativas sobre normalização/transformação")
    log("[transform_diag] ok")


if __name__ == "__main__":
    main()
