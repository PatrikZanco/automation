import pandas as pd
from pathlib import Path

REQUIRED_COLUMNS = {
    "num_guia", "nome_beneficiario", "cpf_beneficiario", "ans",
    "nome_operadora", "descricao_servico", "cod_tuss",
    "dt_realizacao", "dt_lancamento", "vl_servico", "vl_glosa", "vl_liquido",
}


class CobrancasConvenioReader:
    def __init__(self, path: Path):
        self._path = path

    def read(self) -> pd.DataFrame:
        df = pd.read_csv(self._path, sep=";", dtype=str, encoding="utf-8")
        missing = REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise ValueError(f"Colunas ausentes no CSV: {missing}")

        for col in ("vl_servico", "vl_glosa", "vl_liquido"):
            df[col] = pd.to_numeric(df[col].str.replace(",", ".", regex=False), errors="coerce")

        df["dt_realizacao"] = pd.to_datetime(df["dt_realizacao"], errors="coerce")
        df["dt_lancamento"] = pd.to_datetime(df["dt_lancamento"], errors="coerce")
        df["ans"] = df["ans"].str.strip()

        return df[list(REQUIRED_COLUMNS)].copy()
