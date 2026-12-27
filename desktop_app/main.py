"""AFAD LoRa Masaüstü İzleme Uygulaması giriş noktası."""

from __future__ import annotations

import sys
from pathlib import Path

# Doğrudan `python desktop_app/main.py` çalıştırıldığında da kök paketi bulsun
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from PySide6.QtWidgets import QApplication

from desktop_app.app.config import DEFAULT_DB_PATH
from desktop_app.database.repository import EventRepository
from desktop_app.services.alarm_service import AlarmService
from desktop_app.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    repo = EventRepository(DEFAULT_DB_PATH)
    service = AlarmService(repo)
    window = MainWindow(service)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
