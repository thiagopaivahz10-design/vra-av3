"""Executa o pipeline completo na ordem correta.

Uso (na raiz do repositório):  python -m src.run_all
"""
from . import analysis, audit, clean, ingest, transform_diag
from .utils import log


def main() -> None:
    for nome, mod in (("1/5 ingestão", ingest), ("2/5 auditoria", audit), ("3/5 limpeza", clean),
                      ("4/5 normalização", transform_diag), ("5/5 análises", analysis)):
        log(f"\n===== {nome} =====")
        mod.main()
    log("\nConcluído. Veja outputs/ (tables, figures, reports, manifesto_resultados.csv).")


if __name__ == "__main__":
    main()
