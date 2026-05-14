# Pipeline de Faturamento Hospitalar

Automação do fluxo mensal de faturamento: consolida cobranças de duas fontes, renomeia laudos em PDF e gera relatório Excel com envio por e-mail.

## Pré-requisitos

- Python 3.11+

## Instalação

```bash
python3 -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Configuração

```bash
cp .env.example .env
```

Preencha as variáveis no `.env`:

| Variável | Descrição |
|---|---|
| `MAILTRAP_TOKEN` | Token da API do Mailtrap |
| `EMAIL_FROM` | Endereço remetente (domínio verificado no Mailtrap) |
| `EMAIL_TO` | Endereço destinatário do relatório |
| `FUZZY_THRESHOLD` | Limiar de similaridade para vincular PDFs (padrão: 75) |

## Execução

```bash
# via Python diretamente
.venv/bin/python3 -m src.pipeline

# via script shell (registra log em logs/)
chmod +x run.sh
./run.sh
```

## Estrutura de saída

```
output/
└── relatorio_faturamento_YYYYMM.xlsx   # relatório gerado

logs/
└── pipeline_YYYYMMDD_HHMMSS.log        # log de cada execução

data/laudos/
└── CPF-NOMEPACIENTE-IDCOBRANCA-MMYYYY.pdf  # PDFs renomeados
```

## Estrutura do projeto

```
src/
├── config.py                   # variáveis de ambiente e paths
├── logger.py                   # configuração de logging
├── pipeline.py                 # orquestrador principal
├── readers/
│   ├── excel_reader.py         # leitura do .xlsx
│   └── csv_reader.py           # leitura do .csv
├── consolidation/
│   ├── normalizer.py           # normalização de nomes e datas
│   ├── consolidator.py         # merge das duas fontes
│   └── divergence_detector.py  # detecção e log de divergências
├── pdf/
│   ├── name_matcher.py         # fuzzy matching de nomes
│   └── pdf_renamer.py          # renomeação dos laudos
├── report/
│   ├── report_builder.py       # criação das 3 abas do Excel
│   └── report_formatter.py     # estilos e formatação
└── email/
    └── email_sender.py         # envio via Mailtrap
```

## Agendamento (cron)

Edite o crontab com `crontab -e` e adicione:

```cron
30 6 * * 1 /caminho/absoluto/run.sh >> /caminho/absoluto/logs/cron.log 2>&1
```
