from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.utils.dataframe import dataframe_to_rows


DETAIL_COLUMNS = {
    "id_cobranca": "ID Cobrança",
    "paciente": "Paciente (Interno)",
    "cpf_beneficiario": "CPF",
    "registro_ans": "ANS (Interno)",
    "ans": "ANS (Convênio)",
    "nome_operadora": "Operadora",
    "procedimento": "Procedimento (Interno)",
    "descricao_servico": "Serviço (Convênio)",
    "cod_tuss": "Cód. TUSS",
    "data_atendimento": "Data Atendimento",
    "dt_realizacao": "Data Realização",
    "dt_lancamento": "Data Lançamento",
    "valor": "Valor (Interno)",
    "vl_servico": "Vlr Bruto",
    "vl_glosa": "Vlr Glosa",
    "vl_liquido": "Vlr Líquido",
    "divergencias": "Divergências",
    "pdf_renomeado": "PDF Renomeado",
}


class ReportBuilder:
    def __init__(self, consolidated: pd.DataFrame, pdf_results: list[dict], output_dir: Path):
        self._df = consolidated
        self._pdf_results = pdf_results
        self._output_dir = output_dir

    def build(self) -> Path:
        df = self._enrich_with_pdf()
        mes_ref = self._get_mes_ref()
        output_path = self._output_dir / f"relatorio_faturamento_{mes_ref}.xlsx"

        wb = Workbook()
        wb.remove(wb.active)

        self._build_resumo(wb, df, mes_ref)
        self._build_detalhamento(wb, df)
        self._build_alertas(wb, df)

        self._output_dir.mkdir(parents=True, exist_ok=True)
        wb.save(output_path)
        return output_path

    def _enrich_with_pdf(self) -> pd.DataFrame:
        df = self._df.copy()
        pdf_map = {
            r["id_cobranca"]: r["destino"]
            for r in self._pdf_results
            if r.get("id_cobranca") and r.get("destino")
        }
        df["pdf_renomeado"] = df["id_cobranca"].map(pdf_map).fillna("")
        return df

    def _get_mes_ref(self) -> str:
        dates = self._df["dt_realizacao"].dropna()
        if dates.empty:
            dates = self._df["data_atendimento"].dropna()
        if dates.empty:
            return pd.Timestamp.now().strftime("%Y%m")
        mode = dates.dt.to_period("M").mode()
        return mode.iloc[0].strftime("%Y%m") if not mode.empty else pd.Timestamp.now().strftime("%Y%m")

    def _build_resumo(self, wb: Workbook, df: pd.DataFrame, mes_ref: str):
        ws = wb.create_sheet("Resumo")

        total_conv = len(self._df[self._df["paciente_norm_convenio"].notna()])
        total_int = len(self._df[self._df["paciente_norm_interno"].notna()])
        ambas = len(self._df[
            self._df["paciente_norm_interno"].notna() & self._df["paciente_norm_convenio"].notna()
        ])
        apenas_int = len(self._df[
            self._df["paciente_norm_interno"].notna() & self._df["paciente_norm_convenio"].isna()
        ])
        apenas_conv = len(self._df[
            self._df["paciente_norm_convenio"].notna() & self._df["paciente_norm_interno"].isna()
        ])

        vl_liquido = df["vl_liquido"].sum()
        vl_glosa = df["vl_glosa"].sum()
        total_alertas = len(df[df["divergencias"].str.len() > 0])

        pdfs = self._pdf_results
        pdfs_ok = sum(1 for r in pdfs if r["status"] == "renomeado")
        pdfs_erro = sum(1 for r in pdfs if r["status"] != "renomeado")

        rows = [
            ("Referência", mes_ref[:4] + "/" + mes_ref[4:]),
            ("Cobranças no Excel", total_int),
            ("Cobranças no CSV", total_conv),
            ("Cobranças em ambas as fontes", ambas),
            ("Apenas no Excel", apenas_int),
            ("Apenas no CSV", apenas_conv),
            ("Valor líquido total (R$)", round(vl_liquido, 2)),
            ("Total de glosas (R$)", round(vl_glosa, 2)),
            ("Linhas com alertas", total_alertas),
            ("PDFs encontrados", len(pdfs)),
            ("PDFs renomeados", pdfs_ok),
            ("PDFs não vinculados", pdfs_erro),
        ]

        ws.append(["Indicador", "Valor"])
        for row in rows:
            ws.append(list(row))

    def _build_detalhamento(self, wb: Workbook, df: pd.DataFrame):
        ws = wb.create_sheet("Detalhamento")
        detail_df = self._prepare_detail_df(df)
        for row in dataframe_to_rows(detail_df, index=False, header=True):
            ws.append(row)

    def _build_alertas(self, wb: Workbook, df: pd.DataFrame):
        ws = wb.create_sheet("Alertas")
        alertas_df = self._prepare_detail_df(df[df["divergencias"].str.len() > 0])
        for row in dataframe_to_rows(alertas_df, index=False, header=True):
            ws.append(row)

    def _prepare_detail_df(self, df: pd.DataFrame) -> pd.DataFrame:
        available = {k: v for k, v in DETAIL_COLUMNS.items() if k in df.columns}
        out = df[list(available.keys())].copy()
        out.rename(columns=available, inplace=True)

        for col in ("Data Atendimento", "Data Realização", "Data Lançamento"):
            if col in out.columns:
                out[col] = pd.to_datetime(out[col], errors="coerce").dt.strftime("%d/%m/%Y")

        return out
