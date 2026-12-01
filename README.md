# Pontualidade e qualidade de dados no transporte aéreo regular brasileiro (VRA/ANAC)

**Disciplina:** Análises de Negócios com Uso de Big Data — **AV3**
**Integrantes:**

| Nome completo | Matrícula |
|---|---|
| FABIO BRASILEIRO| 2240105747|
| PEDRO HENRIQUE | 2240100748 |
| THIAGO PAIVA | 2240200523 |
| KAIQUE GOMES | 2240106267 |
| MATHEUS ESPINOLA | _preencher_ |
| MARCIO | _preencher_ |

## 1. Objetivo

Investigar, como equipe de análise de dados, **como atrasos, cancelamentos e registros "não informados" se comportam** no Voo Regular Ativo (VRA) da ANAC, e **como problemas de qualidade e assimetrias da base afetam a leitura gerencial** (ranking de empresas, aeroportos e faixas de horário).

Perguntas de pesquisa:

1. A distribuição dos atrasos é assimétrica a ponto de tornar a média enganosa? Que transformação/teste é adequado?
2. O ranking de pontualidade das empresas muda conforme a métrica (média, mediana, P90, evento adverso incluindo cancelamentos)?
3. O atraso se acumula ao longo do dia (efeito cascata) e as faixas de horário diferem de forma relevante (tamanho de efeito, não só p-valor)?
4. Os eventos adversos se concentram em rotas/aeroportos além do esperado pelo volume?
5. Voos "realizados sem algum horário informado" são aleatórios? O quanto esse problema de qualidade pode alterar o ranking (análise de sensibilidade melhor/pior caso)?

Não há treinamento de modelos de Machine Learning (conforme a atividade).

## 2. Fonte dos dados (obrigatório)

| Item | Informação |
|---|---|
| Base | Voo Regular Ativo (VRA) — Agência Nacional de Aviação Civil (ANAC) |
| Link específico do dataset | https://www.gov.br/anac/pt-br/acesso-a-informacao/dados-abertos/areas-de-atuacao/voos-e-operacoes-aereas/voo-regular-ativo-vra |
| Metadados / dicionário | https://www.gov.br/anac/pt-br/acesso-a-informacao/dados-abertos/areas-de-atuacao/voos-e-operacoes-aereas/voo-regular-ativo-vra/62-voo-regular-ativo-vra |
| Data de acesso | 01/12/2026 |
| Arquivos / versão utilizados | `VRA_20251.csv` (janeiro/2025, 89.674 registros) e `VRA_20257.csv` (julho/2025, 87.746 registros); ambos com «Atualizado em: 2026-11-28» |
| Condições de uso | Dados abertos da ANAC (conferir licença no portal) |

### Volume (preencher com os números reais gerados pelo pipeline)

Os valores abaixo saem de `outputs/reports/00_resumo_ingestao.json` e `outputs/reports/10_volume_processado.json`.

| Métrica | Valor |
|---|---|
| Arquivos mensais utilizados | 2 (janeiro e julho de 2025) |
| Registros brutos | 177.420 (meta > 50.000) |
| Número de variáveis | 12 (brutas) / 30 (após derivações) |
| Tamanho total dos arquivos brutos | 23,92 MB |
| Tamanho do Parquet | 2,88 MB (bruto) / 3,83 MB (limpo) |
| Volume efetivamente processado | 100% dos registros (sem amostragem na preparação) |
| Recortes/amostras nas análises | ver `outputs/reports/amostras_e_recortes.csv` (tamanho e justificativa de cada um) |

Nenhum registro foi duplicado artificialmente.

## 3. Estrutura do repositório

```
.
├── README.md
├── requirements.txt
├── data/
│   ├── raw/            # arquivos baixados da ANAC (NÃO versionados)
│   ├── processed/      # vra_raw.parquet e vra_clean.parquet (gerados)
│   └── urls.txt        # (opcional) URLs para src/download.py
├── src/
│   ├── config.py           # caminhos e limiares (atraso 15 min, limites de outlier, fuso...)
│   ├── utils.py            # funções comuns (datas, texto, salvar tabelas/figuras)
│   ├── download.py         # (opcional) baixa os arquivos de data/urls.txt
│   ├── ingest.py           # 1. importa CSV/JSON -> Parquet, registra volume
│   ├── audit.py            # 2. auditoria de qualidade da base bruta
│   ├── clean.py            # 3. limpeza documentada + impacto antes/depois
│   ├── transform_diag.py   # 4. diagnóstico de normalização/transformação
│   ├── analysis.py         # 5. análises estatísticas
│   └── run_all.py          # executa 1→5
├── outputs/
│   ├── tables/             # CSVs com os resultados
│   ├── figures/            # gráficos PNG
│   ├── reports/            # JSONs-resumo e log de amostras
│   └── manifesto_resultados.csv   # liga cada saída ao script que a gerou
└── docs/
    └── ROTEIRO_RELATORIO_E_VIDEO.md
```

## 4. Ambiente

- Python 3.10 ou superior (testado em 3.12), pandas 2.x, pyarrow, numpy, scipy, matplotlib, seaborn.
- Versões mínimas em `requirements.txt`. Registre no relatório as versões exatas com `pip freeze | findstr /i "pandas numpy scipy pyarrow matplotlib seaborn"` (Windows) ou `pip freeze | grep -iE "pandas|numpy|scipy|pyarrow|matplotlib|seaborn"` (Linux/Mac).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
```

## 5. Como obter os dados

1. Abra o link específico do dataset (seção 2) e baixe **os arquivos mensais** do VRA (CSV ou JSON). Baixe meses suficientes para somar **mais de 50.000 registros** (um mês de VRA costuma passar disso, mas confira a contagem em `00_resumo_ingestao.json`).
2. Salve tudo em `data/raw/`, sem renomear colunas nem editar o conteúdo.
3. Alternativa: cole as URLs diretas dos arquivos em `data/urls.txt` (uma por linha) e rode `python -m src.download`.
4. Anote na seção 2 quais arquivos foram usados.

## 6. Ordem de execução

Na raiz do repositório:

```bash
python -m src.run_all          # roda tudo na ordem correta
```

ou etapa a etapa:

```bash
python -m src.ingest           # 1. importação + conversão para Parquet
python -m src.audit            # 2. auditoria de qualidade (base bruta)
python -m src.clean            # 3. limpeza e tratamento
python -m src.transform_diag   # 4. normalização/transformação
python -m src.analysis         # 5. análises estatísticas
```

## 6.1 Pontos que o grupo precisa conferir ANTES de concluir

- **Fuso horário (verificado):** a distribuição de decolagens domésticas por hora mostra o mínimo de movimento às 0h–1h e a subida a partir das 5h–6h, o que indica que os horários já estão no horário local de Brasília; mantido `FUSO_OFFSET_HORAS = 0`. Regra geral: se o dicionário de dados da ANAC indicar que os horários do VRA estão em UTC, ajuste `FUSO_OFFSET_HORAS = -3` em `src/config.py` e rode de novo (afeta apenas as faixas/horas do dia). Registre a decisão no relatório.
- **Nomes de colunas e rótulos de situação:** o código padroniza nomes automaticamente e trata "REALIZADO", "CANCELADO" e variantes. Confira `outputs/tables/03b_auditoria_situacao_valores.csv` para ver os rótulos reais e, se aparecer algum diferente, ajuste `canon_situacao` em `src/utils.py`.
- **Formato dos códigos:** a validação assume empresa com 3 letras e aeródromo com 4 letras (ICAO). Se menos de 80% dos códigos estiverem nesse formato, a regra não é aplicada e um aviso aparece no terminal.

## 7. Decisões metodológicas (resumo)

| Tema | Decisão | Justificativa |
|---|---|---|
| Atraso | partida/chegada real − prevista, em minutos | métrica operacional padrão |
| Voo "atrasado" | chegada > 15 min | limiar usual do setor (parametrizável em `config.py`) |
| Evento adverso | cancelado **ou** chegada > 15 min | evita viés de sobrevivência de olhar só voos realizados |
| Ausentes | vazios/tokens → NA; "realizado sem algum horário (real ou previsto)" vira categoria própria | imputar distorceria atrasos; o problema vira objeto de análise |
| Duplicatas | remove só linhas 100% idênticas | repetições da chave com valores diferentes podem ser remarcações |
| Outliers | remove só extremos físicos (> 24 h ou < −3 h); mantém cauda estatística | a cauda longa é o fenômeno de interesse |
| Normalização | transformar só para visualização; testes por postos; sem z-score/min-max | evidências em `outputs/reports/20_decisoes_normalizacao.json` |
| Testes | Kruskal-Wallis, Mann-Whitney (Bonferroni), Spearman, qui-quadrado | assimetria forte; n grande → reportar tamanho de efeito (ε², CLES, V de Cramér) e ICs (Wilson, bootstrap) |

## 8. Resultados

Todas as saídas estão em `outputs/`. O arquivo `outputs/manifesto_resultados.csv` informa **qual script gerou cada tabela/gráfico**.

| Etapa | Script | Principais saídas |
|---|---|---|
| Importação | `ingest.py` | `00_arquivos_importados.csv`, `00_resumo_ingestao.json` |
| Auditoria | `audit.py` | tabelas `01`–`04`, figura `02_auditoria_qualidade.png` |
| Limpeza | `clean.py` | `10_log_limpeza.csv`, `11_impacto_antes_depois_atrasos.csv`, `11b`, `11c` |
| Normalização | `transform_diag.py` | `20_diagnostico_transformacoes.csv`, `21_diagnostico_escala.csv`, figura `03` |
| Análises | `analysis.py` | tabelas `A`–`F`, figuras `A`–`F`, `30_resultados_chave.json` |

## 9. Limitações

- A base representa voos regulares programados; não cobre aviação geral/charter.
- Causas dos atrasos não são analisadas (a coluna de justificativa pode estar majoritariamente vazia).
- Associação não implica causalidade (ex.: hora do dia × atraso reflete cadeia de rotações da aeronave, não medida direta).
- Faixas de horário dependem da hipótese de fuso (seção 6.1).
- Bootstrap e testes pareados usam amostras limitadas (ver `amostras_e_recortes.csv`).

## 10. Links

- Vídeo de apresentação: _colar link público_
- Repositório: _colar link público_

## Reprodutibilidade

Sementes aleatórias fixas (`SEED = 42` em `config.py`). Executar `python -m src.run_all` sobre os mesmos arquivos em `data/raw/` reproduz exatamente as tabelas e figuras.
