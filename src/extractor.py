import logging
import shutil
import zipfile
from pathlib import Path


class DataExtractor:
    def __init__(self, zip_path: Path, dest_dir: Path, logger: logging.Logger):
        self._zip = zip_path
        self._dest = dest_dir
        self._logger = logger

    def extract(self):
        if not self._zip.exists():
            raise FileNotFoundError(f"Arquivo de dados não encontrado: {self._zip}")

        data_dir = self._dest / "data"
        if data_dir.exists():
            shutil.rmtree(data_dir)

        with zipfile.ZipFile(self._zip) as z:
            z.extractall(self._dest)

        self._logger.info("Dados extraídos de %s", self._zip.name)
