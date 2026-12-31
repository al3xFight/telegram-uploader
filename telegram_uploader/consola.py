"""Consola y registro de eventos compartidos por todo el programa."""
import logging
import sys

from rich.console import Console
from rich.logging import RichHandler

def _utf8_si_redirigido() -> None:
    """Fuerza UTF-8 en stdout/stderr cuando no son terminal (evita UnicodeEncodeError al redirigir)."""
    for stream in (sys.stdout, sys.stderr):
        if stream is not None and hasattr(stream, "reconfigure") and not stream.isatty():
            try:
                stream.reconfigure(encoding="utf-8")
            except (OSError, ValueError):
                pass


_utf8_si_redirigido()


console = Console()

logging.basicConfig(
    level=logging.INFO,
    format="%(message)s",
    datefmt="[%X]",
    handlers=[RichHandler(rich_tracebacks=True, show_path=False)],
)
log = logging.getLogger("telegram_uploader")

class _FiltroRuidoTelethon(logging.Filter):
    """Silencia el rate-limit suave de GetDialogs (no es un fallo del programa)."""

    def filter(self, record: logging.LogRecord) -> bool:
        msg = record.getMessage()
        return not ("RpcCallFailError" in msg and "GetDialogsRequest" in msg)


for _h in logging.getLogger().handlers + log.handlers:
    _h.addFilter(_FiltroRuidoTelethon())
logging.getLogger("telethon").addFilter(_FiltroRuidoTelethon())
