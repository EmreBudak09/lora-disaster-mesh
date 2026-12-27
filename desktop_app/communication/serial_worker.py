"""Bloklamayan (QThread) USB seri port yöneticisi."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

import serial
from serial.tools import list_ports
from PySide6.QtCore import QObject, QThread, Signal


@dataclass
class PortDescriptor:
    device: str
    description: str
    is_usb_serial: bool

    def label(self) -> str:
        tag = " [USB]" if self.is_usb_serial else ""
        return f"{self.device} — {self.description}{tag}"


def scan_serial_ports() -> List[PortDescriptor]:
    """Windows COM portlarını listeler; CP210x / CH340 USB portlarını en üste koyar."""
    found: List[PortDescriptor] = []
    for port in list_ports.comports():
        desc = port.description or "Seri Port"
        is_usb = any(
            kw in desc.upper()
            for kw in ("CP210", "CH340", "CH341", "UART", "USB", "SILICON", "FTDI")
        )
        found.append(PortDescriptor(device=port.device, description=desc, is_usb_serial=is_usb))

    found.sort(key=lambda p: (not p.is_usb_serial, p.device))
    return found


class _SerialReaderWorker(QObject):
    line_received = Signal(str)
    connected = Signal(str, int)
    disconnected = Signal()
    error_occurred = Signal(str)

    def __init__(self, port_name: str, baud_rate: int) -> None:
        super().__init__()
        self._port_name = port_name
        self._baud_rate = baud_rate
        self._running = False
        self._serial: Optional[serial.Serial] = None

    def run(self) -> None:
        self._running = True
        try:
            self._serial = serial.Serial(
                port=self._port_name,
                baudrate=self._baud_rate,
                timeout=0.4,
                write_timeout=1.0,
            )
        except serial.SerialException as exc:
            self.error_occurred.emit(
                f"{self._port_name} açılamadı: {exc}. "
                "Arduino IDE Seri Monitörü açıksa kapatıp tekrar deneyin."
            )
            self.disconnected.emit()
            return

        self.connected.emit(self._port_name, self._baud_rate)

        try:
            while self._running and self._serial and self._serial.is_open:
                try:
                    raw = self._serial.readline()
                except serial.SerialException as exc:
                    if self._running:
                        self.error_occurred.emit(f"Seri bağlantı koptu: {exc}")
                    break
                if not raw:
                    continue
                line = raw.decode("utf-8", errors="replace").strip()
                if line:
                    self.line_received.emit(line)
        finally:
            if self._serial and self._serial.is_open:
                try:
                    self._serial.close()
                except serial.SerialException:
                    pass
            self._serial = None
            self.disconnected.emit()

    def send_command(self, text: str) -> None:
        if self._serial and self._serial.is_open:
            try:
                data = (text.rstrip("\r\n") + "\n").encode("utf-8")
                self._serial.write(data)
            except serial.SerialException as exc:
                self.error_occurred.emit(f"Komut gönderilemedi: {exc}")

    def stop(self) -> None:
        self._running = False


class SerialManager(QObject):
    """QThread yaşam döngüsünü güvenli biçimde yöneten seri port denetleyicisi."""

    line_received = Signal(str)
    connected = Signal(str, int)
    disconnected = Signal()
    error_occurred = Signal(str)

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._thread: Optional[QThread] = None
        self._worker: Optional[_SerialReaderWorker] = None
        self._is_connected = False

    @property
    def is_connected(self) -> bool:
        return self._is_connected

    def connect_port(self, port_name: str, baud_rate: int = 115200) -> None:
        self.disconnect_port()

        thread = QThread(self)
        worker = _SerialReaderWorker(port_name=port_name, baud_rate=baud_rate)
        worker.moveToThread(thread)

        thread.started.connect(worker.run)
        worker.line_received.connect(self.line_received)
        worker.connected.connect(self._on_connected)
        worker.error_occurred.connect(self.error_occurred)
        worker.disconnected.connect(self._on_disconnected)
        worker.disconnected.connect(thread.quit)
        thread.finished.connect(worker.deleteLater)
        thread.finished.connect(thread.deleteLater)

        self._thread = thread
        self._worker = worker
        thread.start()

    def send_command(self, text: str) -> None:
        if self._worker is not None and self._is_connected:
            self._worker.send_command(text)

    def disconnect_port(self) -> None:
        if self._worker is not None:
            self._worker.stop()
        if self._thread is not None:
            if self._thread.isRunning():
                self._thread.quit()
                self._thread.wait(1500)
        self._thread = None
        self._worker = None
        self._is_connected = False

    def _on_connected(self, port_name: str, baud_rate: int) -> None:
        self._is_connected = True
        self.connected.emit(port_name, baud_rate)

    def _on_disconnected(self) -> None:
        self._is_connected = False
        self.disconnected.emit()
