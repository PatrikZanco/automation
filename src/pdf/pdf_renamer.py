import re
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
from rapidfuzz import process, fuzz

from .name_matcher import NameMatcher, normalize_for_match


_DATE_PATTERNS = [
    (r"(\d{4}-\d{2}-\d{2})", "%Y-%m-%d"),
    (r"(\d{2})[._-](\d{2})[._-](\d{4})", "%d.%m.%Y"),
    (r"(\d{2})[._](\d{2})(?!\d)", None),
]


def _extract_date(stem: str) -> datetime | None:
    m = re.search(_DATE_PATTERNS[0][0], stem)
    if m:
        try:
            return datetime.strptime(m.group(1), _DATE_PATTERNS[0][1])
        except ValueError:
            pass

    m = re.search(_DATE_PATTERNS[1][0], stem)
    if m:
        try:
            return datetime.strptime(f"{m.group(1)}.{m.group(2)}.{m.group(3)}", "%d.%m.%Y")
        except ValueError:
            pass

    m = re.search(_DATE_PATTERNS[2][0], stem)
    if m:
        try:
            return datetime(2024, int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass

    return None


class PdfRenamer:
    def __init__(
        self,
        consolidated: pd.DataFrame,
        laudos_dir: Path,
        logger: logging.Logger,
        threshold: int = 75,
    ):
        self._df = consolidated
        self._laudos_dir = laudos_dir
        self._logger = logger
        self._threshold = threshold
        self._used_targets: set[str] = set()

    def rename_all(self) -> list[dict]:
        patient_names = self._df["paciente_norm"].dropna().unique().tolist()
        matcher = NameMatcher(patient_names, self._threshold)
        results = []
        for pdf in sorted(self._laudos_dir.glob("*.pdf")):
            results.append(self._process(pdf, matcher))
        return results

    def _process(self, pdf: Path, matcher: NameMatcher) -> dict:
        record = {"original": pdf.name, "destino": None, "status": "erro", "motivo": "", "id_cobranca": None}

        patient_norm, score = matcher.find_patient(pdf.stem)
        if not patient_norm:
            record["motivo"] = "paciente_nao_identificado"
            self._logger.warning("Sem match de paciente: %s", pdf.name)
            return record

        charges = self._df[self._df["paciente_norm"] == patient_norm].copy()
        if charges.empty:
            record["motivo"] = "sem_cobrancas"
            return record

        charge = self._pick_charge(charges, pdf.stem)
        if charge is None:
            record["motivo"] = "cobranca_ambigua"
            self._logger.warning("Cobrança ambígua (múltiplas sem data): %s", pdf.name)
            return record

        cpf = str(charge.get("cpf_beneficiario", "")).replace(".", "").replace("-", "").strip()
        cpf = cpf if cpf else "SEMCPF"
        nome = patient_norm.replace(" ", "")
        id_cob = str(charge.get("id_cobranca", ""))

        ref_date = charge.get("dt_realizacao") or charge.get("data_atendimento")
        mmyyyy = pd.Timestamp(ref_date).strftime("%m%Y") if pd.notna(ref_date) else "000000"

        target_name = f"{cpf}-{nome}-{id_cob}-{mmyyyy}.pdf"

        if target_name in self._used_targets or (pdf.parent / target_name).exists():
            record["motivo"] = "destino_ja_existe"
            self._logger.warning("Destino já existe: %s", target_name)
            return record

        pdf.rename(pdf.parent / target_name)
        self._used_targets.add(target_name)

        record.update({"destino": target_name, "status": "renomeado", "id_cobranca": id_cob})
        self._logger.info("Renomeado: %s → %s (score=%d)", pdf.name, target_name, score)
        return record

    def _pick_charge(self, charges: pd.DataFrame, filename_stem: str) -> pd.Series | None:
        if len(charges) == 1:
            return charges.iloc[0]

        date = _extract_date(filename_stem)
        if date:
            matched = [
                row for _, row in charges.iterrows()
                if pd.notna(row.get("dt_realizacao") or row.get("data_atendimento"))
                and pd.Timestamp(row.get("dt_realizacao") or row.get("data_atendimento")).date() == date.date()
            ]
            if len(matched) == 1:
                return matched[0]

        return self._pick_by_procedure(charges, filename_stem)

    def _pick_by_procedure(self, charges: pd.DataFrame, filename_stem: str) -> pd.Series | None:
        normalized = normalize_for_match(filename_stem)
        procedures = (
            charges["descricao_servico"].fillna("") + " " + charges["procedimento"].fillna("")
        ).apply(normalize_for_match).tolist()

        results = process.extract(normalized, procedures, scorer=fuzz.partial_ratio, limit=2)
        if not results:
            return None

        best_score = results[0][1]
        second_score = results[1][1] if len(results) > 1 else 0

        if best_score >= 60 and (best_score - second_score) >= 15:
            return charges.iloc[results[0][2]]

        return None
