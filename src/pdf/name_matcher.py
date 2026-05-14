import re
import unicodedata
from rapidfuzz import process, fuzz

_NOISE_WORDS = {
    "NOV", "DEZ", "JAN", "FEV", "MAR", "ABR", "MAI", "JUN", "JUL", "AGO", "SET", "OUT",
    "2024", "2025", "FINAL", "LAUDO", "RESULTADO", "COB",
    "RAI", "ECO", "ELE", "RES", "TOM", "END", "ESP", "ULT", "EXA",
    "ECOCARDI", "ELETROCA", "RESSONAN", "TOMOGRAF", "ENDOSCOP",
    "ESPIROME", "EXAMEDES", "ULTRASSO", "RAIOXTO",
}


def normalize_for_match(text: str) -> str:
    text = "".join(
        c for c in unicodedata.normalize("NFD", str(text))
        if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^A-Za-z\s]", " ", text).upper().strip()


class NameMatcher:
    def __init__(self, patient_names: list[str], threshold: int = 75):
        self._names = patient_names
        self._threshold = threshold

    def find_patient(self, filename_stem: str) -> tuple[str | None, int]:
        cleaned = normalize_for_match(filename_stem)

        # passo 1: WRatio cobre token_set e partial — ideal para nomes corrompidos/invertidos
        result = process.extractOne(cleaned, self._names, scorer=fuzz.WRatio)
        if result and result[1] >= self._threshold:
            return result[0], result[1]

        # passo 2: todos os tokens do nome aparecem literalmente no filename
        filename_tokens = set(cleaned.split())
        for name in self._names:
            name_tokens = set(name.split())
            if len(name_tokens) >= 2 and name_tokens.issubset(filename_tokens):
                return name, 70

        # passo 3: um único paciente possui o primeiro nome presente no filename
        meaningful = {t for t in filename_tokens if t not in _NOISE_WORDS and len(t) > 3}
        candidates = [
            name for name in self._names
            if any(tok in name.split() for tok in meaningful)
        ]
        if len(candidates) == 1:
            return candidates[0], 65

        return None, 0
