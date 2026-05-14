import sys

from src.config import (
    BASE_DIR, CSV_PATH, EXCEL_PATH, EMAIL_FROM, EMAIL_TO,
    FUZZY_THRESHOLD, LAUDOS_DIR, MAILTRAP_TOKEN, OUTPUT_DIR, ZIP_PATH,
)
from src.consolidation.consolidator import DataConsolidator
from src.consolidation.divergence_detector import DivergenceDetector
from src.consolidation.normalizer import DataNormalizer
from src.email.email_sender import EmailSender
from src.extractor import DataExtractor
from src.logger import build_logger
from src.pdf.pdf_renamer import PdfRenamer
from src.readers.csv_reader import CobrancasConvenioReader
from src.readers.excel_reader import CobrancasInternasReader
from src.report.report_builder import ReportBuilder
from src.report.report_formatter import ReportFormatter


class Pipeline:
    def __init__(self):
        self._logger = build_logger()

    def run(self) -> int:
        try:
            self._logger.info("=== Iniciando pipeline de faturamento ===")

            self._logger.info("Extraindo dados...")
            DataExtractor(ZIP_PATH, BASE_DIR, self._logger).extract()

            self._logger.info("Lendo arquivos de entrada...")
            interno = CobrancasInternasReader(EXCEL_PATH).read()
            convenio = CobrancasConvenioReader(CSV_PATH).read()
            self._logger.info("Excel: %d registros | CSV: %d registros", len(interno), len(convenio))

            self._logger.info("Normalizando dados...")
            normalizer = DataNormalizer()
            interno_norm = normalizer.normalize_interno(interno)
            convenio_norm = normalizer.normalize_convenio(convenio)

            self._logger.info("Consolidando fontes...")
            consolidated = DataConsolidator().consolidate(interno_norm, convenio_norm)
            self._logger.info("Total consolidado: %d registros", len(consolidated))

            self._logger.info("Detectando divergências...")
            consolidated = DivergenceDetector(self._logger).detect(consolidated)
            total_alerts = (consolidated["divergencias"].str.len() > 0).sum()
            self._logger.info("Alertas encontrados: %d", total_alerts)

            self._logger.info("Renomeando laudos...")
            pdf_results = PdfRenamer(
                consolidated, LAUDOS_DIR, self._logger, FUZZY_THRESHOLD
            ).rename_all()
            pdfs_ok = sum(1 for r in pdf_results if r["status"] == "renomeado")
            self._logger.info("PDFs renomeados: %d / %d", pdfs_ok, len(pdf_results))

            self._logger.info("Gerando relatório...")
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            report_path = ReportBuilder(consolidated, pdf_results, OUTPUT_DIR).build()
            ReportFormatter(report_path).format()
            self._logger.info("Relatório gerado: %s", report_path)

            mes_ref_raw = report_path.stem.split("_")[-1]
            mes_ref = f"{mes_ref_raw[4:]}/{mes_ref_raw[:4]}" if len(mes_ref_raw) == 6 else mes_ref_raw
            summary = {
                "mes_ref": mes_ref,
                "total_cobr": len(consolidated),
                "vl_liquido": float(consolidated["vl_liquido"].sum()),
                "vl_glosa": float(consolidated["vl_glosa"].sum()),
                "alertas": int(total_alerts),
                "pdfs_ok": pdfs_ok,
                "pdfs_total": len(pdf_results),
            }

            self._logger.info("Enviando e-mail...")
            EmailSender(
                MAILTRAP_TOKEN, EMAIL_FROM, EMAIL_TO, self._logger,
            ).send(report_path, summary)

            self._logger.info("=== Pipeline concluído com sucesso ===")
            return 0

        except Exception as exc:
            self._logger.error("Pipeline falhou: %s", exc, exc_info=True)
            return 1


if __name__ == "__main__":
    sys.exit(Pipeline().run())
