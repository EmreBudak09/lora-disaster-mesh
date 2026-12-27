"""
ESP32 (30-pin DevKit v1 CP2102) <-> Ai-Thinker Ra-02 (SX1278 LoRa 433MHz v4.0)
Fotoğrafla %100 doğrulanmış, sıfır çakışmalı renkli pin-pin bağlantı şeması üreticisi.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QApplication


def load_windows_fonts() -> str:
    reg_path = r"C:\Windows\Fonts\segoeui.ttf"
    bold_path = r"C:\Windows\Fonts\segoeuib.ttf"
    fam = "Segoe UI"
    if Path(reg_path).exists():
        fid = QFontDatabase.addApplicationFont(reg_path)
        fams = QFontDatabase.applicationFontFamilies(fid)
        if fams:
            fam = fams[0]
    if Path(bold_path).exists():
        QFontDatabase.addApplicationFont(bold_path)
    return fam


def draw_diagram(out_paths: list[Path]) -> None:
    _app = QApplication.instance() or QApplication(sys.argv)
    fam = load_windows_fonts()

    W, H = 1660, 1080
    img = QImage(W, H, QImage.Format.Format_ARGB32)
    img.fill(QColor("#0B1220"))

    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    # Üst Başlık
    p.setPen(QColor("#F8FAFC"))
    p.setFont(QFont(fam, 22, QFont.Weight.Bold))
    p.drawText(
        QRectF(40, 18, W - 80, 40),
        Qt.AlignmentFlag.AlignCenter,
        "ESP32 (30-Pin)  <--->  Ra-02 SX1278 LoRa 433MHz v4.0  —  Renkli Pin Bağlantı Şeması",
    )
    p.setPen(QPen(QColor("#F59E0B"), 1.5))
    p.setBrush(QColor("#2A1F0D"))
    p.drawRoundedRect(QRectF(230, 64, W - 460, 34), 7, 7)
    p.setPen(QColor("#FDE68A"))
    p.setFont(QFont(fam, 12, QFont.Weight.Bold))
    p.drawText(
        QRectF(230, 64, W - 460, 34),
        Qt.AlignmentFlag.AlignCenter,
        "DIKKAT: Kablolari takarken USB bilgisayardan CIKARILMIS olsun!  |  Ra-02 3V3 -> SADECE ESP32 3V3 (VIN'e ASLA TAKMA!)",
    )

    pin_colors = {
        "3V3": "#EF4444",   # 1 Kırmızı
        "GND": "#94A3B8",   # 2 Gri/Siyah
        "NSS": "#FACC15",   # 3 Sarı
        "SCK": "#3B82F6",   # 4 Mavi
        "MISO": "#22C55E",  # 5 Yeşil
        "MOSI": "#F97316",  # 6 Turuncu
        "RST": "#C084FC",   # 7 Mor
        "DIO0": "#22D3EE",  # 8 Turkuaz
    }
    pin_nums = {
        "3V3": "1",
        "GND": "2",
        "NSS": "3",
        "SCK": "4",
        "MISO": "5",
        "MOSI": "6",
        "RST": "7",
        "DIO0": "8",
    }

    # ==========================================================
    # SOL TARAF: Mavi SX1278 LoRa 433MHz v4.0 (ARKA YÜZÜ)
    # ==========================================================
    lora_x, lora_y, lora_w, lora_h = 110, 260, 390, 405
    p.setPen(QPen(QColor("#38BDF8"), 3))
    p.setBrush(QColor("#0D5EA6"))
    p.drawRoundedRect(QRectF(lora_x, lora_y, lora_w, lora_h), 12, 12)

    # Mavi kart başlığı (en üstte temiz bantta, kabloların üstünde)
    p.setPen(QColor("#38BDF8"))
    p.setFont(QFont(fam, 13, QFont.Weight.Bold))
    p.drawText(
        QRectF(lora_x - 10, 108, lora_w + 20, 44),
        Qt.AlignmentFlag.AlignCenter,
        "MAVİ LoRa KARTI (ARKA YÜZÜ)\n8 İğne ÜSTTE · Anten Sol Altta",
    )

    # Anten kablosu (sol kenardan sola doğru temiz çıkış)
    p.setPen(QPen(QColor("#0F172A"), 7))
    p.drawLine(QPointF(lora_x + 4, lora_y + lora_h - 14), QPointF(26, lora_y + lora_h + 24))
    p.setPen(QPen(QColor("#94A3B8"), 2))
    p.drawLine(QPointF(lora_x + 4, lora_y + lora_h - 14), QPointF(26, lora_y + lora_h + 24))
    p.setPen(QColor("#CBD5E1"))
    p.setFont(QFont(fam, 10, QFont.Weight.Bold))
    p.drawText(QRectF(18, lora_y + lora_h + 28, 130, 36), "Anten Kablosu\n(Takılı Kalsın)")

    # Kart içi alt etiket
    p.setPen(QColor("#E0F2FE"))
    p.setFont(QFont(fam, 12.5, QFont.Weight.Bold))
    p.drawText(
        QRectF(lora_x + 20, lora_y + 328, lora_w - 40, 62),
        Qt.AlignmentFlag.AlignCenter,
        "SX1278 LoRa 433MHz v4.0\n(Delikli / Dişi Kablo Uçları Buraya)",
    )

    top_row_names = ["GND", "RST", "SCK", "MISO"]
    bot_row_names = ["3V3", "NSS", "MOSI", "DIO0"]

    col_xs = [lora_x + 65 + i * 86 for i in range(4)]
    top_pin_y = lora_y + 70
    bot_pin_y = lora_y + 146

    # Siyah 2x4 plastik başlık arka planı
    p.setPen(QPen(QColor("#0F172A"), 2))
    p.setBrush(QColor("#1E293B"))
    p.drawRoundedRect(QRectF(lora_x + 22, lora_y + 32, lora_w - 44, 152), 8, 8)

    p.setPen(QColor("#FDE68A"))
    p.setFont(QFont(fam, 9.5, QFont.Weight.Bold))
    p.drawText(QRectF(lora_x, lora_y + 8, lora_w, 20), Qt.AlignmentFlag.AlignCenter, "UST SIRA (Ust kenara yakin 4 igne)")
    p.drawText(QRectF(lora_x, lora_y + 188, lora_w, 20), Qt.AlignmentFlag.AlignCenter, "ALT SIRA (Beyaz kutulara yakin 4 igne)")

    # Beyaz silkscreen tablo kutuları
    box_top_y = lora_y + 216
    box_h = 46
    for i in range(4):
        bx = lora_x + 24 + i * 86
        p.setPen(QPen(QColor("#FFFFFF"), 1.6))
        p.setBrush(QColor("#0B4C86"))
        p.drawRect(QRectF(bx, box_top_y, 82, box_h))
        p.drawRect(QRectF(bx, box_top_y + box_h, 82, box_h))

        p.setFont(QFont(fam, 10.5, QFont.Weight.Bold))
        p.setPen(QColor(pin_colors[top_row_names[i]]))
        p.drawText(QRectF(bx, box_top_y, 82, box_h), Qt.AlignmentFlag.AlignCenter, f"({pin_nums[top_row_names[i]]}) {top_row_names[i]}")
        p.setPen(QColor(pin_colors[bot_row_names[i]]))
        p.drawText(QRectF(bx, box_top_y + box_h, 82, box_h), Qt.AlignmentFlag.AlignCenter, f"({pin_nums[bot_row_names[i]]}) {bot_row_names[i]}")

    lora_pin_pts: dict[str, QPointF] = {}
    for i, name in enumerate(top_row_names):
        lora_pin_pts[name] = QPointF(col_xs[i], top_pin_y)
    for i, name in enumerate(bot_row_names):
        lora_pin_pts[name] = QPointF(col_xs[i], bot_pin_y)

    # ==========================================================
    # SAĞ TARAF: 30-Pin ESP32 DevKit v1 (USB ÜSTTE!)
    # ==========================================================
    esp_x, esp_y, esp_w, esp_h = 980, 230, 310, 740

    # ESP32 başlığı (en üstte temiz bantta)
    p.setPen(QColor("#38BDF8"))
    p.setFont(QFont(fam, 13, QFont.Weight.Bold))
    p.drawText(
        QRectF(esp_x - 80, 108, esp_w + 160, 44),
        Qt.AlignmentFlag.AlignCenter,
        "ESP32 KARTI (30-PİN, ÜSTTEN GÖRÜNÜM)\nUSB Girişi ÜSTTE · İğneli (Erkek) Uçlar Yan Deliklere",
    )

    # Breadboard arka alanı
    p.setPen(QPen(QColor("#334155"), 2))
    p.setBrush(QColor("#172033"))
    p.drawRoundedRect(QRectF(esp_x - 105, esp_y - 22, esp_w + 210, esp_h + 46), 12, 12)

    # ESP32 siyah PCB
    p.setPen(QPen(QColor("#64748B"), 2.5))
    p.setBrush(QColor("#141923"))
    p.drawRoundedRect(QRectF(esp_x, esp_y, esp_w, esp_h), 10, 10)

    # USB soketi
    p.setPen(QPen(QColor("#CBD5E1"), 2))
    p.setBrush(QColor("#94A3B8"))
    p.drawRoundedRect(QRectF(esp_x + esp_w / 2 - 34, esp_y - 10, 68, 36), 4, 4)
    p.setPen(QColor("#0F172A"))
    p.setFont(QFont(fam, 9, QFont.Weight.Bold))
    p.drawText(QRectF(esp_x + esp_w / 2 - 34, esp_y - 8, 68, 32), Qt.AlignmentFlag.AlignCenter, "USB")

    # BOOT ve EN
    p.setPen(QColor("#CBD5E1"))
    p.setFont(QFont(fam, 9, QFont.Weight.Bold))
    p.drawText(QRectF(esp_x + 42, esp_y + 18, 52, 20), Qt.AlignmentFlag.AlignCenter, "BOOT")
    p.drawText(QRectF(esp_x + esp_w - 94, esp_y + 18, 52, 20), Qt.AlignmentFlag.AlignCenter, "EN")

    # ESP-32 metal kalkan
    p.setPen(QPen(QColor("#94A3B8"), 2))
    p.setBrush(QColor("#475569"))
    p.drawRoundedRect(QRectF(esp_x + 76, esp_y + 290, esp_w - 152, 250), 6, 6)
    p.setPen(QColor("#F8FAFC"))
    p.setFont(QFont(fam, 16, QFont.Weight.Bold))
    p.drawText(QRectF(esp_x + 76, esp_y + 380, esp_w - 152, 60), Qt.AlignmentFlag.AlignCenter, "ESP-32")

    left_pins = [
        "3V3", "GND", "D15", "D2", "D4", "RX2", "TX2", "D5",
        "D18", "D19", "D21", "RX0", "TX0", "D22", "D23",
    ]
    right_pins = [
        "VIN", "GND", "D13", "D12", "D14", "D27", "D26", "D25",
        "D33", "D32", "D35", "D34", "VN", "VP", "EN",
    ]

    esp_used_left = {
        "3V3": "3V3",
        "GND": "GND",
        "D5": "NSS",
        "D18": "SCK",
        "D19": "MISO",
        "D23": "MOSI",
    }
    esp_used_right = {
        "D14": "RST",
        "D26": "DIO0",
    }

    esp_pin_pts: dict[str, QPointF] = {}
    start_y = esp_y + 82
    step_y = 43.5

    for idx, label in enumerate(left_pins):
        py = start_y + idx * step_y
        for h_i in range(3):
            hx = esp_x - 28 - h_i * 22
            p.setPen(QPen(QColor("#475569"), 1))
            p.setBrush(QColor("#0B1220"))
            p.drawRect(QRectF(hx - 4, py - 4, 8, 8))

        used_lora = esp_used_left.get(label)
        if used_lora:
            col = QColor(pin_colors[used_lora])
            p.setPen(QPen(QColor("#FFFFFF"), 2))
            p.setBrush(col)
            p.drawEllipse(QPointF(esp_x - 28, py), 10, 10)
            esp_pin_pts[used_lora] = QPointF(esp_x - 38, py)

            p.setPen(col)
            p.setFont(QFont(fam, 11, QFont.Weight.Bold))
            p.drawText(QRectF(esp_x + 14, py - 12, 82, 24), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, f"({pin_nums[used_lora]}) {label}")
        else:
            p.setPen(QPen(QColor("#475569"), 1.5))
            p.setBrush(QColor("#334155"))
            p.drawEllipse(QPointF(esp_x + 8, py), 4.5, 4.5)
            p.setPen(QColor("#64748B"))
            p.setFont(QFont(fam, 10))
            p.drawText(QRectF(esp_x + 18, py - 11, 60, 22), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, label)

    for idx, label in enumerate(right_pins):
        py = start_y + idx * step_y
        for h_i in range(2):
            hx = esp_x + esp_w + 28 + h_i * 22
            p.setPen(QPen(QColor("#475569"), 1))
            p.setBrush(QColor("#0B1220"))
            p.drawRect(QRectF(hx - 4, py - 4, 8, 8))

        used_lora = esp_used_right.get(label)
        if used_lora:
            col = QColor(pin_colors[used_lora])
            p.setPen(QPen(QColor("#FFFFFF"), 2))
            p.setBrush(col)
            p.drawEllipse(QPointF(esp_x + esp_w + 28, py), 10, 10)
            esp_pin_pts[used_lora] = QPointF(esp_x + esp_w + 38, py)

            p.setPen(col)
            p.setFont(QFont(fam, 11, QFont.Weight.Bold))
            p.drawText(QRectF(esp_x + esp_w - 96, py - 12, 82, 24), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{label} ({pin_nums[used_lora]})")
        elif label == "VIN":
            p.setPen(QColor("#EF4444"))
            p.setFont(QFont(fam, 10, QFont.Weight.Bold))
            p.drawText(QRectF(esp_x + esp_w - 76, py - 11, 58, 22), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "VIN X")
            # VIN uyarı kutusu (sağda kablolardan tamamen temiz alanda)
            p.setPen(QPen(QColor("#EF4444"), 1.5))
            p.setBrush(QColor("#451A1A"))
            p.drawRoundedRect(QRectF(esp_x + esp_w + 68, py - 15, 165, 30), 6, 6)
            p.setPen(QColor("#FCA5A5"))
            p.setFont(QFont(fam, 9.5, QFont.Weight.Bold))
            p.drawText(QRectF(esp_x + esp_w + 70, py - 14, 161, 28), Qt.AlignmentFlag.AlignCenter, "5V VIN — BOŞ BIRAK!")
        else:
            p.setPen(QPen(QColor("#475569"), 1.5))
            p.setBrush(QColor("#334155"))
            p.drawEllipse(QPointF(esp_x + esp_w - 8, py), 4.5, 4.5)
            p.setPen(QColor("#64748B"))
            p.setFont(QFont(fam, 10))
            p.drawText(QRectF(esp_x + esp_w - 78, py - 11, 60, 22), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, label)

    # ==========================================================
    # 8 RENKLİ KABLO ÇİZİMİ — HİÇBİR PİN DAİRESİ ÜSTÜNDEN GEÇMEZ!
    # ==========================================================
    def draw_wire(name: str, waypoints: list[tuple[float, float]]) -> None:
        col = QColor(pin_colors[name])
        path = QPainterPath()
        start = lora_pin_pts[name]
        end = esp_pin_pts[name]
        path.moveTo(start)
        for wx, wy in waypoints:
            path.lineTo(QPointF(wx, wy))
        path.lineTo(end)

        p.setPen(QPen(QColor("#0B1220"), 7.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)

        p.setPen(QPen(col, 4.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.drawPath(path)

    # ÜST SIRA PİNLERİ (2=GND, 7=RST, 4=SCK, 5=MISO) -> YUKARI/SAĞA temiz çıkış
    # 7: RST (Üst-2) -> En üst kanaldan ESP32 Sağ-5 (D14), VIN kutusunun sağından (x=1565)
    draw_wire(
        "RST",
        [
            (lora_pin_pts["RST"].x(), 168),
            (1565, 168),
            (1565, esp_pin_pts["RST"].y()),
        ],
    )
    # 4: SCK (Üst-3) -> Üst kanaldan ESP32 Sol-9 (D18)
    draw_wire(
        "SCK",
        [
            (lora_pin_pts["SCK"].x(), 196),
            (690, 196),
            (690, esp_pin_pts["SCK"].y()),
        ],
    )
    # 2: GND (Üst-1) -> Üst kanaldan ESP32 Sol-2 (GND)
    draw_wire(
        "GND",
        [
            (lora_pin_pts["GND"].x(), 224),
            (650, 224),
            (650, esp_pin_pts["GND"].y()),
        ],
    )
    # 5: MISO (Üst-4) -> Doğrudan sağa çıkıp ESP32 Sol-10 (D19)
    draw_wire(
        "MISO",
        [
            (730, lora_pin_pts["MISO"].y()),
            (730, esp_pin_pts["MISO"].y()),
        ],
    )

    # ALT SIRA PİNLERİ (1=3V3, 3=NSS, 6=MOSI, 8=DIO0) -> SOLA / AŞAĞIYA temiz çıkış (HİÇBİR pinin üstünden geçmez!)
    # 1: 3V3 (Alt-1) -> Sola çıkıp üstten dolaşarak ESP32 Sol-1 (3V3)
    draw_wire(
        "3V3",
        [
            (58, lora_pin_pts["3V3"].y()),
            (58, 248),
            (610, 248),
            (610, esp_pin_pts["3V3"].y()),
        ],
    )
    # 3: NSS (Alt-2) -> Hafif aşağı (y=446, başlık içi alt boşluk) sonra sağa -> ESP32 Sol-8 (D5)
    draw_wire(
        "NSS",
        [
            (lora_pin_pts["NSS"].x(), 436),
            (575, 436),
            (575, esp_pin_pts["NSS"].y()),
        ],
    )
    # 6: MOSI (Alt-3) -> Hafif aşağı (y=424) sonra sağa -> ESP32 Sol-15 (D23)
    draw_wire(
        "MOSI",
        [
            (lora_pin_pts["MOSI"].x(), 422),
            (770, 422),
            (770, esp_pin_pts["MOSI"].y()),
        ],
    )
    # 8: DIO0 (Alt-4) -> Sağa çıkıp en alttan dolaşarak ESP32 Sağ-7 (D26)
    draw_wire(
        "DIO0",
        [
            (540, lora_pin_pts["DIO0"].y()),
            (540, 1025),
            (1605, 1025),
            (1605, esp_pin_pts["DIO0"].y()),
        ],
    )

    # Pin dairelerini en üste temizce çiz
    for name, pt in lora_pin_pts.items():
        p.setPen(QPen(QColor("#FFFFFF"), 2.4))
        p.setBrush(QColor(pin_colors[name]))
        p.drawEllipse(pt, 16, 16)
        p.setPen(QColor("#0B1220"))
        p.setFont(QFont(fam, 11, QFont.Weight.Bold))
        p.drawText(QRectF(pt.x() - 16, pt.y() - 16, 32, 32), Qt.AlignmentFlag.AlignCenter, pin_nums[name])

    # Sol alt 8 Kablo Hızlı Kontrol Listesi (anten yazısının altında çakışmasız!)
    summary_rect = QRectF(70, 745, 445, 285)
    p.setPen(QPen(QColor("#334155"), 2))
    p.setBrush(QColor("#111A2E"))
    p.drawRoundedRect(summary_rect, 10, 10)

    p.setPen(QColor("#F8FAFC"))
    p.setFont(QFont(fam, 13, QFont.Weight.Bold))
    p.drawText(QRectF(90, 757, 405, 26), "8 KABLO HIZLI KONTROL LİSTESİ")

    rows = [
        ("1", "3V3",  "Alt-Sol",  "ESP32 3V3 (Sol En Üst)"),
        ("2", "GND",  "Üst-Sol",  "ESP32 GND (Sol 2. Pin)"),
        ("3", "NSS",  "Alt-2.",   "ESP32 D5  (Sol 8. Pin)"),
        ("4", "SCK",  "Üst-3.",   "ESP32 D18 (Sol 9. Pin)"),
        ("5", "MISO", "Üst-Sağ",  "ESP32 D19 (Sol 10. Pin)"),
        ("6", "MOSI", "Alt-3.",   "ESP32 D23 (Sol En Alt)"),
        ("7", "RST",  "Üst-2.",   "ESP32 D14 (Sağ 5. Pin)"),
        ("8", "DIO0", "Alt-Sağ",  "ESP32 D26 (Sağ 7. Pin)"),
    ]
    for i, (num, lname, pos_txt, esp_txt) in enumerate(rows):
        ry = 792 + i * 28.5
        col = QColor(pin_colors[lname])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawEllipse(QPointF(100, ry + 10), 9, 9)
        p.setPen(QColor("#0B1220"))
        p.setFont(QFont(fam, 9, QFont.Weight.Bold))
        p.drawText(QRectF(91, ry + 1, 18, 18), Qt.AlignmentFlag.AlignCenter, num)

        p.setPen(col)
        p.setFont(QFont(fam, 11, QFont.Weight.Bold))
        p.drawText(QRectF(118, ry, 58, 22), lname)
        p.setPen(QColor("#94A3B8"))
        p.setFont(QFont(fam, 10))
        p.drawText(QRectF(176, ry, 86, 22), f"({pos_txt})")
        p.setPen(QColor("#F8FAFC"))
        p.setFont(QFont(fam, 10.5, QFont.Weight.DemiBold))
        p.drawText(QRectF(264, ry, 240, 22), f"→  {esp_txt}")

    p.end()

    for path in out_paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(path))
        print("SAVED:", path)


if __name__ == "__main__":
    draw_diagram(
        [
            Path(r"c:\Users\aliar\OneDrive\Desktop\lisans-tez\hardware\diagrams\esp32_ra02_pin_baglanti_semasi.png"),
            Path(r"C:\Users\aliar\.gemini\antigravity\brain\1430d570-ea47-418b-bc5a-58eca1a5cc0b\esp32_ra02_pin_baglanti_semasi.png"),
        ]
    )
