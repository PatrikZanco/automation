import logging
import pandas as pd
from rapidfuzz import fuzz

# Compara valor bruto do interno com vl_servico (ambos representam o valor nominal do serviço).
# Diferenças de vl_liquido são esperadas e explicadas pelas glosas do convênio.
VALOR_TOLERANCE = 0.50
NAME_SIMILARITY_THRESHOLD = 90


class DivergenceDetector:
    def __init__(self, logger: logging.Logger):
        self._logger = logger

    def detect(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["divergencias"] = ""

        only_interno = df["num_guia"].isna()
        only_convenio = df["paciente_norm_interno"].isna()
        ambas = ~only_interno & ~only_convenio

        df.loc[only_interno, "divergencias"] = "apenas_interno"
        df.loc[only_convenio, "divergencias"] = "apenas_convenio"

        valor_diff = ambas & (
            df["valor"].notna()
            & df["vl_servico"].notna()
            & (abs(df["valor"] - df["vl_servico"]) > VALOR_TOLERANCE)
        )
        df.loc[valor_diff, "divergencias"] += "|valor_divergente"

        def _names_diverge(row) -> bool:
            a = row.get("paciente_norm_interno")
            b = row.get("paciente_norm_convenio")
            if pd.isna(a) or pd.isna(b):
                return False
            return fuzz.ratio(str(a), str(b)) < NAME_SIMILARITY_THRESHOLD

        nome_diff = ambas & df.apply(_names_diverge, axis=1)
        df.loc[nome_diff, "divergencias"] += "|nome_divergente"

        ans_diff = ambas & (
            df["registro_ans"].astype(str).str.strip()
            != df["ans"].astype(str).str.strip()
        )
        df.loc[ans_diff, "divergencias"] += "|ans_divergente"

        df["divergencias"] = df["divergencias"].str.strip("|")

        self._log_divergences(df, only_interno, only_convenio, valor_diff, nome_diff, ans_diff)

        return df

    def _log_divergences(self, df, only_int, only_conv, valor, nome, ans):
        for _, r in df[only_int].iterrows():
            self._logger.warning("Apenas interno: %s — %s", r["id_cobranca"], r.get("paciente_norm_interno"))
        for _, r in df[only_conv].iterrows():
            self._logger.warning("Apenas convênio: %s — %s", r["id_cobranca"], r.get("paciente_norm_convenio"))
        for _, r in df[valor].iterrows():
            self._logger.warning(
                "Valor divergente: %s | interno=%.2f | convenio=%.2f",
                r["id_cobranca"], r.get("valor", 0), r.get("vl_servico", 0),
            )
        for _, r in df[nome].iterrows():
            self._logger.warning(
                "Nome divergente: %s | '%s' vs '%s'",
                r["id_cobranca"], r.get("paciente_norm_interno"), r.get("paciente_norm_convenio"),
            )
        for _, r in df[ans].iterrows():
            self._logger.warning(
                "ANS divergente: %s | interno=%s | convenio=%s",
                r["id_cobranca"], r.get("registro_ans"), r.get("ans"),
            )
