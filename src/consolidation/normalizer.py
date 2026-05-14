import re
import unicodedata
import pandas as pd


def strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFD", str(text))
        if unicodedata.category(c) != "Mn"
    )


def normalize_name(name: str) -> str:
    return re.sub(r"\s+", " ", strip_accents(name).upper().strip())


def _invert_name(name: str) -> str:
    if "," in name:
        sobrenome, primeiro = name.split(",", 1)
        return f"{primeiro.strip()} {sobrenome.strip()}"
    return name.strip()


class DataNormalizer:
    def normalize_interno(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["paciente_norm"] = df["paciente"].apply(normalize_name)
        df["data_atendimento"] = pd.to_datetime(
            df["data_atendimento"], dayfirst=True, errors="coerce"
        )
        df["valor"] = pd.to_numeric(df["valor"], errors="coerce")
        df["registro_ans"] = df["registro_ans"].astype(str).str.strip()
        return df

    def normalize_convenio(self, df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        df["paciente_norm"] = df["nome_beneficiario"].apply(
            lambda x: normalize_name(_invert_name(x))
        )
        return df
