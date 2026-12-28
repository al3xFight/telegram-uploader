"""Consola y registro de eventos compartidos por todo el programa."""
import logging

from rich.console import Console
from rich.logging import RichHandler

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
