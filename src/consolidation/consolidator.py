import pandas as pd


class DataConsolidator:
    def consolidate(self, interno: pd.DataFrame, convenio: pd.DataFrame) -> pd.DataFrame:
        merged = pd.merge(
            interno,
            convenio,
            left_on="id_cobranca",
            right_on="num_guia",
            how="outer",
            suffixes=("_interno", "_convenio"),
        )

        merged["id_cobranca"] = merged["id_cobranca"].fillna(merged["num_guia"])
        merged["paciente_norm"] = merged["paciente_norm_convenio"].fillna(
            merged["paciente_norm_interno"]
        )

        return merged
