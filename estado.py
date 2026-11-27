import sys
import logging
import logging.handlers
from dataclasses import dataclass
from typing import Optional
from pathlib import Path
from config import PASTA_GLOBAL

def _configurar_log() -> logging.Logger:
    fmt = logging.Formatter("[%(asctime)s] %(levelname)-8s %(message)s", datefmt="%H:%M:%S")

    console = logging.StreamHandler(sys.stdout)
    console.setFormatter(fmt)

    log_path = PASTA_GLOBAL / "epimed_execucao.log"
    arquivo  = logging.handlers.RotatingFileHandler(
        log_path, maxBytes=5_000_000, backupCount=3, encoding="utf-8")
    arquivo.setFormatter(fmt)

    logger = logging.getLogger("epimed")
    logger.setLevel(logging.DEBUG)
    logger.addHandler(console)
    logger.addHandler(arquivo)
    return logger

log = _configurar_log()

@dataclass
class PeriodoExecucao:
    data_inicio:  str   # "dd/mm/yyyy"
    data_fim:     str   # "dd/mm/yyyy"
    nome_arquivo: str   # "dd_mm_yyyy"

PERIODO: Optional[PeriodoExecucao] = None

@dataclass
class InfoDownload:
    ok:      bool
    arquivo: Optional[Path]
    erro:    Optional[str]

@dataclass
class InfoEmail:
    ok:   bool
    erro: Optional[str]

class Status:
    def __init__(self):
        self.downloads: dict[tuple[str, str], InfoDownload] = {}
        self.emails:    dict[str, InfoEmail]                = {}

    def registrar_download(self, hospital: str, nome: str, arquivo: Optional[Path], erro: str = None) -> None:
        from config import TAMANHO_MINIMO_BYTES
        ok = (arquivo is not None
              and arquivo.exists()
              and arquivo.stat().st_size >= TAMANHO_MINIMO_BYTES)
        self.downloads[(hospital, nome)] = InfoDownload(ok=ok, arquivo=arquivo, erro=erro)

    def registrar_email(self, hospital: str, ok: bool, erro: str = None) -> None:
        self.emails[hospital] = InfoEmail(ok=ok, erro=erro)

    def downloads_falhos(self) -> list[tuple[str, str, InfoDownload]]:
        return [(h, n, d) for (h, n), d in self.downloads.items() if not d.ok]

    def emails_falhos(self) -> list[tuple[str, InfoEmail]]:
        return [(h, e) for h, e in self.emails.items() if not e.ok]

    def tudo_ok(self) -> bool:
        return not self.downloads_falhos() and not self.emails_falhos()

STATUS = Status()