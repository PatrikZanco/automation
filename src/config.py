from pathlib import Path
from dotenv import load_dotenv
import os

load_dotenv()

BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data"
LAUDOS_DIR = DATA_DIR / "laudos"
OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"

ZIP_PATH = BASE_DIR / "data.zip"

EXCEL_PATH = DATA_DIR / "cobrancas_internas.xlsx"
CSV_PATH = DATA_DIR / "cobrancas_convenio.csv"

MAILTRAP_TOKEN = os.getenv("MAILTRAP_TOKEN", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "")
EMAIL_TO = os.getenv("EMAIL_TO", "")

FUZZY_THRESHOLD = int(os.getenv("FUZZY_THRESHOLD", "75"))
