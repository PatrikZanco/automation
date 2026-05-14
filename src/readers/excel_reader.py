import pandas as pd
from pathlib import Path

REQUIRED_COLUMNS = {
    "id_cobranca", "paciente", "registro_ans",
    "procedimento", "data_atendimento", "valor",
}


class CobrancasInternasReader:
    def __init__(self, path: Path):
        self._path = path

    def read(self) -> pd.DataFrame:
        df = pd.read_excel(self._path, dtype={"registro_ans": str})
        missing = REQUIRED_COLUMNS - set(df.columns)
        if missing:
            raise ValueError(f"Colunas ausentes no Excel: {missing}")
        return df[list(REQUIRED_COLUMNS)].copy()
