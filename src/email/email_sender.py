import base64
import logging
from pathlib import Path

import mailtrap as mt
from jinja2 import Template

_TEMPLATE = Template("""
<!DOCTYPE html>
<html lang="pt-BR">
<body style="font-family: Arial, sans-serif; color: #333;">
  <h2 style="color: #1F4E79;">Relatório de Faturamento — {{ mes_ref }}</h2>
  <table border="1" cellpadding="6" cellspacing="0" style="border-collapse:collapse; min-width:400px;">
    <tr style="background:#1F4E79; color:#fff;"><th>Indicador</th><th>Valor</th></tr>
    <tr><td>Cobranças processadas</td><td>{{ total_cobr }}</td></tr>
    <tr><td>Valor líquido total</td><td>R$ {{ "%.2f"|format(vl_liquido) }}</td></tr>
    <tr><td>Total de glosas</td><td>R$ {{ "%.2f"|format(vl_glosa) }}</td></tr>
    <tr style="background:#FFE699;"><td><b>Alertas encontrados</b></td><td><b>{{ alertas }}</b></td></tr>
    <tr><td>PDFs renomeados</td><td>{{ pdfs_ok }} / {{ pdfs_total }}</td></tr>
  </table>
  <p style="color:#666; font-size:12px;">Relatório gerado automaticamente. Arquivo anexo.</p>
</body>
</html>
""")


class EmailSender:
    def __init__(
        self,
        token: str,
        from_addr: str,
        to_addr: str,
        logger: logging.Logger,
    ):
        self._token = token
        self._from = from_addr
        self._to = to_addr
        self._logger = logger

    def send(self, report_path: Path, summary: dict):
        if not self._token or not self._from or not self._to:
            self._logger.warning("MAILTRAP_TOKEN não configurado — e-mail não enviado.")
            return

        mes_ref = summary.get("mes_ref", "")
        body = _TEMPLATE.render(**summary)

        with open(report_path, "rb") as f:
            content_b64 = base64.b64encode(f.read()).decode()

        mail = mt.Mail(
            sender=mt.Address(email=self._from),
            to=[mt.Address(email=self._to)],
            subject=f"Relatório de Faturamento — {mes_ref}",
            html=body,
            attachments=[
                mt.Attachment(
                    content=content_b64,
                    filename=report_path.name,
                    mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    disposition=mt.Disposition.ATTACHMENT,
                )
            ],
        )

        client = mt.MailtrapClient(token=self._token)
        response = client.send(mail)
        self._logger.info("E-mail enviado para %s — %s", self._to, response)
