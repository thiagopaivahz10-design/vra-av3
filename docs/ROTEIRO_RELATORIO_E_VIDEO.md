# Roteiro do relatório (PDF) e do vídeo — AV3

**Prazo:** enviar **somente o PDF** pelo Canvas até **02/12/2026, 12h (Brasília)**. O PDF precisa conter os links clicáveis do GitHub e do vídeo.

---

## 0. Plano de execução até o prazo

| Quando | O que fazer | Quem |
|---|---|---|
| Hoje, agora | Baixar os arquivos mensais do VRA, salvar em `data/raw/`, rodar `python -m src.run_all` | 1 pessoa (envia os resultados ao grupo) |
| Hoje, após rodar | Conferir os pontos da seção 6.1 do README (fuso, rótulos de situação, formato dos códigos). Se mudar algo, rodar de novo | 1 pessoa |
| Hoje | Preencher no README: integrantes, arquivos usados, volume (MB, registros, variáveis) | 1 pessoa |
| Hoje | Subir o repositório no GitHub (público) e testar o link em aba anônima | 1 pessoa |
| Hoje à noite | Gravar o vídeo (10–15 min), subir (YouTube "não listado" ou Drive com acesso "qualquer pessoa com o link") e testar em aba anônima | apresentadores |
| Manhã de 02/12 | Montar o PDF com os números reais, inserir links clicáveis, revisar | 2 pessoas |
| Até 11h | Enviar o PDF no Canvas e conferir os links uma última vez | 1 pessoa |

---

## 1. Estrutura do relatório em PDF

Sugestão: 8 a 14 páginas. Tudo com número real vindo de `outputs/`.

**Capa / cabeçalho**
- Título do projeto, nome da disciplina (Análises de Negócios com Uso de Big Data — AV3).
- Nome completo de **todos** os integrantes.
- **Links clicáveis**: repositório GitHub e vídeo (testar clicando no PDF final).

**1. Contexto e problema de negócio** (½ página)
- Por que pontualidade importa (custos, experiência do passageiro, gestão de malha).
- Perguntas de pesquisa (as 5 do README, seção 1).

**2. Dados** (1 página)
- Origem: nome da base, link específico do dataset, link dos metadados, data de acesso 01/12/2026, arquivos/versão usados.
- Volume: arquivos, registros, variáveis, tamanho bruto e em Parquet, volume processado, recortes/amostras com tamanho e limitações. Fonte dos números: `00_resumo_ingestao.json`, `10_volume_processado.json`, `amostras_e_recortes.csv`.
- Declarar que não houve duplicação artificial.

**3. Auditoria de qualidade (problemas reais)** (1–2 páginas)
- Figura `02_auditoria_qualidade.png`.
- Tabelas: `01_auditoria_vazios_tokens`, `02_auditoria_datas`, `03_auditoria_categorias`, `04_auditoria_outliers_atraso`.
- Citar números: % de vazios/tokens por coluna, duplicatas (`01_resumo_auditoria.json`), cancelados com horário real, realizados sem horário real, variantes de grafia, atrasos acima de 24 h.

**4. Limpeza e tratamento** (1–2 páginas)
- Tabela de decisões: `10_log_limpeza.csv` (etapa, decisão, justificativa, linhas antes/depois).
- Impacto antes/depois: `11_impacto_antes_depois_atrasos.csv` e `11b_impacto_ausentes.csv`.
- Frase-chave: "não removemos outliers estatísticos porque a cauda longa é o fenômeno de interesse; removemos só extremos físicos".

**5. Normalização e transformação** (1 página)
- Figura `03_normalizacao_transformacoes.png`, tabelas `20` e `21`, decisões em `20_decisoes_normalizacao.json`.
- Mensagem: assimetria/curtose originais → o que cada transformação resolve → por que testes por postos dispensam a transformação → por que z-score/min-max não foram necessários.

**6. Análises e resultados** (3–5 páginas, uma subseção por pergunta)
- **6.1 Descritiva** (`A_descritiva.png`, `A2`, `A3`): média vs mediana vs P90 (`A_media_menos_mediana_min`), % de chegada > 15 min, cancelamento e "não informado" por mês.
- **6.2 Empresas** (`B_empresas.png`, `B1`, `B2`, `B3`): Kruskal-Wallis + ε²; Kendall entre ranking por média e por evento adverso; maior mudança de posição; IC de Wilson e bootstrap.
- **6.3 Horário** (`C_atraso_por_hora.png`, `C1`, `C2`): efeito cascata, Spearman hora × atraso, ε² entre faixas, CLES nos pares.
- **6.4 Associações** (`D_associacoes.png`, `D1`, `D2`, `D3`): V de Cramér para cancelamento; correlação partida × chegada; recuperação de atraso por duração do voo.
- **6.5 Concentração** (`E_concentracao.png`, `E1`, `E2`): Gini de voos vs eventos adversos por rota; top 10% das rotas; Spearman volume × taxa nos aeroportos.
- **6.6 "Não informado" e sensibilidade** (`F_sensibilidade_nao_informado.png`, `F1`, `F2`): o "não informado" é aleatório (V de Cramér)? Quanto o ranking muda entre melhor e pior caso (Kendall, mudança máxima de posição, amplitude em pontos percentuais)?
- Em cada subseção: pergunta → método e por que foi escolhido → resultado com número → interpretação gerencial.

**7. Conclusões e recomendações gerenciais** (1 página)
- Responder cada pergunta de pesquisa em 1–2 frases com número.
- Recomendações: usar mediana e P90 junto com a média; incluir cancelamentos no indicador; exigir registro dos horários reais; reportar "não informado" como indicador de qualidade; auditar rotas/aeroportos pelo limite inferior do IC.

**8. Limitações** (½ página)
- Seção 9 do README + qualquer limitação encontrada nos dados reais (fuso, justificativas vazias, meses cobertos).

**9. Reprodutibilidade**
- Ordem de execução, ambiente e versões, link do repositório.

**Referências:** ANAC (link do dataset e dos metadados), documentação das bibliotecas.

---

## 2. Roteiro do vídeo (10 a 15 minutos; alvo: 13 min)

**Regras da atividade:** mínimo de 10 e máximo de 15 min; **pelo menos 50% dos integrantes (arredondado para cima) apresentam, com câmera ligada durante a própria fala**. Em grupo de 5, no mínimo 3; em grupo de 4, no mínimo 2; em grupo de 3, no mínimo 2. Link com acesso público, sem pedir permissão.

Apresentação mostrando a tela (slides curtos ou o próprio PDF) + código + figuras. Distribuição sugerida para 5 integrantes (adapte para o seu grupo; os que não falarem ainda podem ajudar na edição):

| Tempo | Quem | Conteúdo | Tela |
|---|---|---|---|
| 0:00–0:45 | Pessoa A (câmera) | Abertura: nomes, disciplina, tema, pergunta central | Capa do PDF |
| 0:45–2:00 | Pessoa A | Problema de negócio e as 5 perguntas de pesquisa | Slide das perguntas |
| 2:00–3:30 | Pessoa B (câmera) | Dados: fonte, link, data de acesso, arquivos, **registros, variáveis, MB, Parquet**, recortes/amostras | README (seção 2) + `00_resumo_ingestao.json` |
| 3:30–5:00 | Pessoa B | Lógica do código: estrutura de pastas, `ingest.py` (leitura robusta, Parquet), `run_all.py` | Repositório / VS Code |
| 5:00–7:00 | Pessoa C (câmera) | Auditoria: mostrar os problemas reais com números (vazios, duplicatas, datas, categorias, incoerências, outliers) | `02_auditoria_qualidade.png` + tabelas |
| 7:00–8:30 | Pessoa C | Limpeza: cada decisão e justificativa; impacto antes/depois | `10_log_limpeza.csv`, `11_impacto...` |
| 8:30–9:30 | Pessoa D | Normalização: assimetria, o que transformar, por que testes por postos, por que não z-score | Figura `03` + `20_decisoes_normalizacao.json` |
| 9:30–12:00 | Pessoa D e Pessoa E (ambos câmera) | Análises e achados: média vs mediana vs P90; ranking muda com a métrica; efeito cascata; recuperação em voo; concentração; "não informado" e sensibilidade. Cada gráfico: o que mostra, método, número, interpretação | Figuras A–F |
| 12:00–13:00 | Pessoa E | Conclusões e recomendações gerenciais | Slide de conclusões |
| 13:00–13:45 | Pessoa A | Limitações, reprodutibilidade (como rodar), encerramento | README seções 6 e 9 |

### O que falar em cada bloco (roteiro curto)

**Abertura.** "Somos o grupo [nomes], da disciplina Análises de Negócios com Uso de Big Data. Analisamos a base Voo Regular Ativo da ANAC para entender como atrasos, cancelamentos e registros não informados se comportam e como os problemas de qualidade dos dados mudam a leitura gerencial."

**Dados.** "Usamos [N] arquivos mensais, [X] registros e [Y] variáveis, [Z] MB em CSV, convertidos para Parquet com [W] MB. Processamos 100% dos registros na preparação. As amostras usadas só em bootstrap e testes pareados estão listadas em `amostras_e_recortes.csv`, com tamanho e justificativa."

**Código.** "O pipeline tem cinco etapas, executadas por `run_all.py`: ingestão, auditoria, limpeza, diagnóstico de transformação e análises. Os limiares ficam em `config.py`. O manifesto liga cada gráfico e tabela ao script que o gerou."

**Auditoria.** "Encontramos [x]% de vazios em horários reais, [y] duplicatas exatas, [z] cancelados com horário real, [w] voos realizados sem horário real, [v] variantes de grafia e [u] atrasos acima de 24 horas."

**Limpeza.** "Não imputamos horários. O voo realizado sem horário real virou categoria própria, porque é um problema de qualidade que queremos medir. Removemos só duplicatas idênticas e extremos físicos. Os outliers estatísticos ficaram porque a cauda longa é o que importa para a gestão."

**Normalização.** "A assimetria do atraso é [s] e a curtose [k]. A média é [m] min e a mediana [md] min. Aplicamos log com sinal e Yeo-Johnson para visualização, mas usamos testes baseados em postos, que não dependem da transformação. Não padronizamos com z-score porque não há modelo baseado em distância."

**Achados (preencher com `30_resultados_chave.json`).**
1. "A média do atraso de chegada é [x] min, a mediana [y] e o P90 [z]: a média engana."
2. "O Kendall entre ranking por média e por evento adverso é [τ], e uma empresa muda até [n] posições conforme a métrica."
3. "O Spearman entre hora e atraso de partida é [ρ]; o efeito entre faixas é [ε²] ([interpretação])."
4. "Voos que saem atrasados recuperam tempo no ar proporcionalmente à duração (ρ = [ρ])."
5. "Os 10% de rotas com mais voos concentram [a]% dos voos e [b]% dos eventos adversos: [concentração é só volume / há excesso]."
6. "O 'não informado' [é / não é] aleatório (V de Cramér [v]). Entre melhor e pior caso, o evento adverso de uma empresa varia até [p] pontos percentuais e o ranking muda até [n] posições."

**Conclusão.** "Mediana e P90 junto com a média, incluir cancelamentos, tratar o 'não informado' como indicador de qualidade e reportar intervalos de confiança."

**Encerramento.** "Código, README e instruções de reprodução estão no repositório, cujo link está no PDF."

### Checklist de gravação

- [ ] Duração entre 10:00 e 15:00 (conferir no arquivo final).
- [ ] Pelo menos 50% dos integrantes (arredondado para cima) falam **com a câmera ligada durante a própria fala**.
- [ ] Mostrar código rodando ou os resultados prontos; explicar a lógica, as escolhas de tratamento e, principalmente, as análises e conclusões.
- [ ] Áudio claro; fontes grandes nas telas.
- [ ] Link do vídeo aberto em aba anônima, sem pedir permissão.

---

## 3. Checklist final de entrega

- [ ] PDF com título, disciplina, **todos** os nomes, link do GitHub e link do vídeo **clicáveis**.
- [ ] Repositório público com código completo, `README.md` na página inicial, `requirements.txt`, `outputs/` com tabelas e gráficos.
- [ ] README com link específico do dataset (não o do portal de busca), identificação, data de acesso, arquivos/versão usados, ambiente e ordem de execução.
- [ ] Quantidade de registros, variáveis, tamanho total e volume processado informados no **relatório e no README**.
- [ ] Recortes/amostras com tamanho e limitações.
- [ ] Links testados em aba anônima.
- [ ] Envio **apenas do PDF** pelo Canvas até 02/12/2026, 12h.
