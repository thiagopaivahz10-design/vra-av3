"""Configurações centrais do projeto (caminhos, limiares e parâmetros).

Todos os limiares usados na limpeza/análise ficam AQUI, para serem citados
no relatório e alterados sem mexer no restante do código.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"          # arquivos baixados da ANAC (não versionados)
PROC = ROOT / "data" / "processed"   # parquets gerados pelo pipeline
OUT = ROOT / "outputs"
TAB = OUT / "tables"
FIG = OUT / "figures"
REP = OUT / "reports"

SEED = 42

# --- Definições operacionais -------------------------------------------------
ATRASO_LIMITE_MIN = 15          # voo "atrasado" se chegada real - prevista > 15 min
ATRASO_MAX_MIN = 24 * 60        # atrasos acima de 24h = provável erro de registro
ADIANTAMENTO_MAX_MIN = -180     # adiantamento acima de 3h = provável erro de registro

# Fuso: se os metadados da ANAC disserem que os horários estão em UTC, use -3
# (Brasília) para que as faixas de horário reflitam o horário local aproximado.
# CONFIRA NO DICIONÁRIO DE DADOS DA ANAC e registre a decisão no relatório.
FUSO_OFFSET_HORAS = 0

# --- Tamanhos mínimos de grupo (evita conclusões baseadas em poucos voos) ----
MIN_VOOS_EMPRESA = 1000
MIN_VOOS_AEROPORTO = 500
MIN_VOOS_ROTA = 100
MIN_VALIDOS_GRUPO_KW = 200

# --- Amostragem apenas para procedimentos custosos ---------------------------
AMOSTRA_TESTES = 300_000        # testes pareados / correlações (se a base for maior)
AMOSTRA_BOOTSTRAP = 10_000      # por empresa
N_BOOT = 500
AMOSTRA_TRANSFORM = 100_000     # estimativa do lambda de Yeo-Johnson

# Se menos que esta fração dos códigos ICAO tiver formato válido, a regra de
# validação NÃO é aplicada (indica que o formato assumido está errado).
VALIDACAO_REGEX_MIN_OK = 0.8
