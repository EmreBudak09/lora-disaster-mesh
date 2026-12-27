"""
ESP32 (D27 & GND) -> 330 Ohm Direnc -> Kirmizi LED
Kullanicinin gercek breadboard satir numaralarina (45..60) gore %100 birebir cizim.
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


def load_font() -> str:
    fam = "Segoe UI"
    for fp in (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"):
        if Path(fp).exists():
            fid = QFontDatabase.addApplicationFont(fp)
            fams = QFontDatabase.applicationFontFamilies(fid)
            if fams:
                fam = fams[0]
    return fam


def draw_led_diagram(out_paths: list[Path]) -> None:
    _app = QApplication.instance() or QApplication(sys.argv)
    fam = load_font()

    W, H = 1480, 920
    img = QImage(W, H, QImage.Format.Format_ARGB32)
    img.fill(QColor("#0B1220"))

    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)

    # Üst Başlık
    p.setPen(QColor("#F8FAFC"))
    p.setFont(QFont(fam, 21, QFont.Weight.Bold))
    p.drawText(
        QRectF(40, 18, W - 80, 40),
        Qt.AlignmentFlag.AlignCenter,
        "ESP32 (D27 + GND)  →  330 Ω Direnç  →  Kırmızı LED  (Breadboard Şeması)",
    )
    p.setPen(QColor("#94A3B8"))
    p.setFont(QFont(fam, 12))
    p.drawText(
        QRectF(40, 58, W - 80, 26),
        Qt.AlignmentFlag.AlignCenter,
        "Sizin breadboard'unuzdaki gerçek satır numaralarına (45 – 60) göre birebir yerleşim",
    )

    # ==========================================================
    # SOL / ORTA: BREADBOARD (Satır 60 üstte, 45 altta — Foto 2 ile birebir!)
    # ==========================================================
    bb_x, bb_y, bb_w, bb_h = 85, 130, 500, 690
    p.setPen(QPen(QColor("#CBD5E1"), 2.5))
    p.setBrush(QColor("#F1F5F9"))
    p.drawRoundedRect(QRectF(bb_x, bb_y, bb_w, bb_h), 12, 12)

    # Mavi (-) ve Kırmızı (+) güç rayı çizgileri
    blue_line_x = bb_x + 36
    red_line_x = bb_x + 132
    p.setPen(QPen(QColor("#2563EB"), 3.5))
    p.drawLine(QPointF(blue_line_x, bb_y + 36), QPointF(blue_line_x, bb_y + bb_h - 24))
    p.setPen(QPen(QColor("#DC2626"), 3.0))
    p.drawLine(QPointF(red_line_x, bb_y + 36), QPointF(red_line_x, bb_y + bb_h - 24))

    p.setFont(QFont(fam, 15, QFont.Weight.Bold))
    p.setPen(QColor("#2563EB"))
    p.drawText(QRectF(blue_line_x - 14, bb_y + 6, 28, 26), Qt.AlignmentFlag.AlignCenter, "-")
    p.setPen(QColor("#DC2626"))
    p.drawText(QRectF(red_line_x - 14, bb_y + 6, 28, 26), Qt.AlignmentFlag.AlignCenter, "+")

    # Mavi (-) dikey iç bağlantı vurgusu (tüm sütunun bağlı olduğunu göster!)
    blue_col_x = bb_x + 68
    red_col_x = bb_x + 104
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(37, 99, 235, 55))
    p.drawRoundedRect(QRectF(blue_col_x - 14, bb_y + 42, 28, bb_h - 72), 8, 8)

    # Sütun başlıkları (j, i, h, g, f — soldan sağa Foto 2'deki gibi!)
    col_names = ["j", "i", "h", "g", "f"]
    col_xs = {name: bb_x + 225 + idx * 54 for idx, name in enumerate(col_names)}
    p.setPen(QColor("#475569"))
    p.setFont(QFont(fam, 11, QFont.Weight.Bold))
    for name, cx in col_xs.items():
        p.drawText(QRectF(cx - 14, bb_y + 10, 28, 22), Qt.AlignmentFlag.AlignCenter, name)

    # Satırlar: 60 (üst) -> 45 (alt) = 16 satır
    rows = list(range(60, 44, -1))
    row_ys: dict[int, float] = {}
    start_ry = bb_y + 58
    step_ry = 39.0

    # Önce 51. ve 47. satırların yatay iç bağlantı şeritlerini vurgula!
    for idx, rnum in enumerate(rows):
        ry = start_ry + idx * step_ry
        row_ys[rnum] = ry
        if rnum == 51:
            p.setPen(QPen(QColor("#F59E0B"), 2.2))
            p.setBrush(QColor(245, 158, 11, 65))
            p.drawRoundedRect(QRectF(col_xs["j"] - 18, ry - 14, 54 * 4 + 36, 28), 7, 7)
        elif rnum == 47:
            p.setPen(QPen(QColor("#10B981"), 2.2))
            p.setBrush(QColor(16, 185, 129, 65))
            p.drawRoundedRect(QRectF(col_xs["j"] - 18, ry - 14, 54 * 4 + 36, 28), 7, 7)

    # Delikleri ve satır numaralarını çiz
    for idx, rnum in enumerate(rows):
        ry = row_ys[rnum]
        # Güç rayı delikleri
        for gx in (blue_col_x, red_col_x):
            p.setPen(QPen(QColor("#475569"), 1.2))
            p.setBrush(QColor("#1E293B"))
            p.drawRect(QRectF(gx - 5, ry - 5, 10, 10))

        # Satır numarası (her satırda net görünsün, 51 ve 47 kalın!)
        is_key = rnum in (51, 47, 55, 59)
        p.setPen(QColor("#B45309") if rnum == 51 else (QColor("#047857") if rnum == 47 else QColor("#64748B")))
        p.setFont(QFont(fam, 11 if is_key else 9.5, QFont.Weight.Bold if is_key else QFont.Weight.Normal))
        p.drawText(QRectF(bb_x + 150, ry - 11, 48, 22), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(rnum))

        for name in col_names:
            cx = col_xs[name]
            p.setPen(QPen(QColor("#475569"), 1.2))
            p.setBrush(QColor("#1E293B"))
            p.drawRect(QRectF(cx - 5, ry - 5, 10, 10))

    # ==========================================================
    # SAĞDA: ESP32 KARTI (Sağ Kenar: VIN, GND, D13, D12, D14, D27, D26...)
    # ==========================================================
    esp_x, esp_y, esp_w, esp_h = 770, 130, 260, 460
    p.setPen(QPen(QColor("#64748B"), 2.5))
    p.setBrush(QColor("#141923"))
    p.drawRoundedRect(QRectF(esp_x, esp_y, esp_w, esp_h), 10, 10)

    # USB soketi
    p.setPen(QPen(QColor("#CBD5E1"), 2))
    p.setBrush(QColor("#94A3B8"))
    p.drawRoundedRect(QRectF(esp_x + esp_w / 2 - 30, esp_y - 10, 60, 32), 4, 4)
    p.setPen(QColor("#0F172A"))
    p.setFont(QFont(fam, 9, QFont.Weight.Bold))
    p.drawText(QRectF(esp_x + esp_w / 2 - 30, esp_y - 8, 60, 28), Qt.AlignmentFlag.AlignCenter, "USB")

    p.setPen(QColor("#E2E8F0"))
    p.setFont(QFont(fam, 13, QFont.Weight.Bold))
    p.drawText(QRectF(esp_x + 16, esp_y + 38, esp_w - 32, 28), Qt.AlignmentFlag.AlignCenter, "ESP32 (Sağ Kenar)")

    right_pins = ["VIN", "GND", "D13", "D12", "D14 (LoRa)", "D27 (LED)", "D26 (LoRa)", "D25"]
    esp_pts: dict[str, QPointF] = {}
    for i, lbl in enumerate(right_pins):
        py = esp_y + 92 + i * 44
        is_gnd = lbl == "GND"
        is_d27 = lbl.startswith("D27")
        px = esp_x + esp_w - 16
        if is_gnd:
            col = QColor("#3B82F6")
            esp_pts["GND"] = QPointF(px + 16, py)
        elif is_d27:
            col = QColor("#10B981")
            esp_pts["D27"] = QPointF(px + 16, py)
        else:
            col = QColor("#475569")

        p.setPen(QPen(QColor("#FFFFFF") if (is_gnd or is_d27) else QColor("#64748B"), 2))
        p.setBrush(col)
        p.drawEllipse(QPointF(px, py), 8 if (is_gnd or is_d27) else 5, 8 if (is_gnd or is_d27) else 5)

        p.setPen(col if (is_gnd or is_d27) else QColor("#94A3B8"))
        p.setFont(QFont(fam, 11 if (is_gnd or is_d27) else 10, QFont.Weight.Bold if (is_gnd or is_d27) else QFont.Weight.Normal))
        p.drawText(QRectF(esp_x + 20, py - 12, esp_w - 50, 24), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, lbl)

    # ==========================================================
    # BİLEŞENLER: 1) Gri Kablo GND, 2) Gri Kablo D27, 3) 330 Ohm Direnç, 4) Kırmızı LED
    # ==========================================================

    # 1) Kablo 1: ESP32 GND -> Breadboard Mavi (-) Ray (Satır 59)
    p_gnd_bb = QPointF(blue_col_x, row_ys[59])
    path_gnd = QPainterPath()
    path_gnd.moveTo(esp_pts["GND"])
    path_gnd.lineTo(QPointF(1070, esp_pts["GND"].y()))
    path_gnd.lineTo(QPointF(1070, 102))
    path_gnd.lineTo(QPointF(blue_col_x, 102))
    path_gnd.lineTo(p_gnd_bb)
    p.setPen(QPen(QColor("#0B1220"), 8))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path_gnd)
    p.setPen(QPen(QColor("#3B82F6"), 4.5))
    p.drawPath(path_gnd)
    p.setPen(QPen(QColor("#FFFFFF"), 2))
    p.setBrush(QColor("#3B82F6"))
    p.drawEllipse(p_gnd_bb, 8, 8)

    # 2) Kablo 2: ESP32 D27 -> Breadboard f47 (Satır 47)
    p_d27_bb = QPointF(col_xs["f"], row_ys[47])
    path_d27 = QPainterPath()
    path_d27.moveTo(esp_pts["D27"])
    path_d27.lineTo(QPointF(1085, esp_pts["D27"].y()))
    path_d27.lineTo(QPointF(1085, row_ys[47]))
    path_d27.lineTo(p_d27_bb)
    p.setPen(QPen(QColor("#0B1220"), 8))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path_d27)
    p.setPen(QPen(QColor("#10B981"), 4.5))
    p.drawPath(path_d27)
    p.setPen(QPen(QColor("#FFFFFF"), 2))
    p.setBrush(QColor("#10B981"))
    p.drawEllipse(p_d27_bb, 8, 8)

    # 3) 330 Ohm Direnç: h47 (Satır 47) <-> h51 (Satır 51)
    rx = col_xs["h"]
    r_bot = QPointF(rx, row_ys[47])
    r_top = QPointF(rx, row_ys[51])
    p.setPen(QPen(QColor("#64748B"), 4))
    p.drawLine(r_bot, r_top)

    # Direnç gövdesi (Turuncu-Turuncu-Kahverengi-Altın)
    mid_y = (r_bot.y() + r_top.y()) / 2.0
    body_rect = QRectF(rx - 14, mid_y - 34, 28, 68)
    p.setPen(QPen(QColor("#92400E"), 2))
    p.setBrush(QColor("#E6C29F"))
    p.drawRoundedRect(body_rect, 8, 8)

    bands = [
        (mid_y - 22, "#F97316"),  # Turuncu (3)
        (mid_y - 8,  "#F97316"),  # Turuncu (3)
        (mid_y + 6,  "#78350F"),  # Kahverengi (x10)
        (mid_y + 22, "#D97706"),  # Altın (%5)
    ]
    for by, bcol in bands:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(bcol))
        p.drawRect(QRectF(rx - 13, by - 3, 26, 6))

    # Direnç bağlantı noktaları
    for pt, col in ((r_bot, "#10B981"), (r_top, "#F59E0B")):
        p.setPen(QPen(QColor("#FFFFFF"), 2))
        p.setBrush(QColor(col))
        p.drawEllipse(pt, 7, 7)

    # 4) Kırmızı LED: Uzun Bacak (+) -> j51 (Satır 51), Kısa Bacak (-) -> Mavi Ray (Satır 55)
    led_pos = QPointF(col_xs["j"], row_ys[51])
    led_neg = QPointF(blue_col_x, row_ys[55])
    led_head = QPointF(bb_x + 145, row_ys[55] - 32)

    # Bacaklar
    p.setPen(QPen(QColor("#EF4444"), 4.2))
    p.drawLine(led_head + QPointF(12, 16), led_pos)
    p.setPen(QPen(QColor("#3B82F6"), 4.2))
    p.drawLine(led_head + QPointF(-12, 16), led_neg)

    # LED bağlantı noktaları
    p.setPen(QPen(QColor("#FFFFFF"), 2))
    p.setBrush(QColor("#F59E0B"))
    p.drawEllipse(led_pos, 8, 8)
    p.setBrush(QColor("#3B82F6"))
    p.drawEllipse(led_neg, 8, 8)

    # Parlayan kırmızı LED başlığı
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(239, 68, 68, 70))
    p.drawEllipse(led_head, 34, 34)
    p.setPen(QPen(QColor("#FCA5A5"), 2.5))
    p.setBrush(QColor("#DC2626"))
    p.drawEllipse(led_head, 20, 20)
    p.setPen(QColor("#FFFFFF"))
    p.setFont(QFont(fam, 9, QFont.Weight.Bold))
    p.drawText(QRectF(led_head.x() - 20, led_head.y() - 10, 40, 20), Qt.AlignmentFlag.AlignCenter, "LED")

    # LED Bacak Etiketleri
    p.setPen(QColor("#B91C1C"))
    p.setFont(QFont(fam, 10, QFont.Weight.Bold))
    p.drawText(QRectF(col_xs["j"] - 46, row_ys[51] - 36, 130, 22), "UZUN (+) → j51")
    p.setPen(QColor("#1D4ED8"))
    p.drawText(QRectF(bb_x + 8, row_ys[55] + 10, 145, 22), "KISA (-) → Mavi (-)")

    # Satır 51 ve 47 ok açıklamaları (Breadboard sağında)
    def draw_callout(x: float, y: float, w_box: float, title: str, sub: str, border_hex: str, bg_hex: str) -> None:
        p.setPen(QPen(QColor(border_hex), 2))
        p.setBrush(QColor(bg_hex))
        p.drawRoundedRect(QRectF(x, y, w_box, 58), 8, 8)
        p.setPen(QColor("#F8FAFC"))
        p.setFont(QFont(fam, 10.5, QFont.Weight.Bold))
        p.drawText(QRectF(x + 10, y + 6, w_box - 20, 22), title)
        p.setPen(QColor("#CBD5E1"))
        p.setFont(QFont(fam, 9.5))
        p.drawText(QRectF(x + 10, y + 29, w_box - 20, 22), sub)

    draw_callout(
        605, 610, 355,
        "SATIR 51 (SARI BAND — AYNI SATIR!)",
        "LED Uzun Bacak (j51) + Direnç Üst Ucu (h51)",
        "#F59E0B", "#3B2F13",
    )
    draw_callout(
        605, row_ys[47] - 28, 355,
        "SATIR 47 (YEŞİL BAND — AYNI SATIR!)",
        "Direnç Alt Ucu (h47) + D27 Kablosu (f47)",
        "#10B981", "#143627",
    )

    # ==========================================================
    # SAĞ ALT: LED KUTUP REHBERİ & 4 ADIM ÖZETİ
    # ==========================================================
    guide_rect = QRectF(1120, 130, 325, 690)
    p.setPen(QPen(QColor("#334155"), 2))
    p.setBrush(QColor("#111A2E"))
    p.drawRoundedRect(guide_rect, 12, 12)

    p.setPen(QColor("#F8FAFC"))
    p.setFont(QFont(fam, 13.5, QFont.Weight.Bold))
    p.drawText(QRectF(1140, 148, 285, 28), "ADIM ADIM 4 BAĞLANTI")

    steps = [
        ("1", "#3B82F6", "GND Kablosu", "ESP32 GND → Mavi (-) şerit\n(59. satır hizası, mavi çizgi yanı)"),
        ("2", "#10B981", "D27 Kablosu", "ESP32 D27 → f47 deliği\n(47. satır — dirençle aynı satır)"),
        ("3", "#F59E0B", "330 Ω Direnç", "Alt bacak h47, üst bacak h51\n(Yönü fark etmez!)"),
        ("4", "#EF4444", "Kırmızı LED", "UZUN bacak (+) → j51 (51. satır!)\nKISA bacak (-) → Mavi (-) şerit"),
    ]
    for i, (num, col_hex, title, desc) in enumerate(steps):
        sy = 196 + i * 98
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(col_hex))
        p.drawEllipse(QPointF(1156, sy + 14), 13, 13)
        p.setPen(QColor("#0B1220"))
        p.setFont(QFont(fam, 10, QFont.Weight.Bold))
        p.drawText(QRectF(1143, sy + 1, 26, 26), Qt.AlignmentFlag.AlignCenter, num)

        p.setPen(QColor(col_hex))
        p.setFont(QFont(fam, 12, QFont.Weight.Bold))
        p.drawText(QRectF(1180, sy + 2, 245, 24), title)
        p.setPen(QColor("#CBD5E1"))
        p.setFont(QFont(fam, 10))
        p.drawText(QRectF(1180, sy + 28, 245, 56), desc)

    # LED Uzun vs Kısa Bacak Mini Çizimi
    p.setPen(QPen(QColor("#475569"), 1.5))
    p.setBrush(QColor("#0F172A"))
    p.drawRoundedRect(QRectF(1140, 595, 285, 205), 10, 10)
    p.setPen(QColor("#FDE68A"))
    p.setFont(QFont(fam, 11, QFont.Weight.Bold))
    p.drawText(QRectF(1152, 606, 260, 24), Qt.AlignmentFlag.AlignCenter, "LED BACAKLARI (+ / -)")

    # Mini LED çizimi
    lx_c, ly_c = 1280, 668
    p.setPen(QPen(QColor("#FCA5A5"), 2))
    p.setBrush(QColor("#DC2626"))
    p.drawRoundedRect(QRectF(lx_c - 18, ly_c - 24, 36, 36), 14, 14)
    # Uzun bacak (+) sağda
    p.setPen(QPen(QColor("#F59E0B"), 4))
    p.drawLine(QPointF(lx_c + 8, ly_c + 12), QPointF(lx_c + 8, ly_c + 88))
    # Kısa bacak (-) solda
    p.setPen(QPen(QColor("#3B82F6"), 4))
    p.drawLine(QPointF(lx_c - 8, ly_c + 12), QPointF(lx_c - 8, ly_c + 64))

    p.setPen(QColor("#93C5FD"))
    p.setFont(QFont(fam, 9.5, QFont.Weight.Bold))
    p.drawText(QRectF(1150, 705, 115, 42), Qt.AlignmentFlag.AlignRight, "KISA BACAK (-)\nMavi (-) GND'ye")
    p.setPen(QColor("#FDE68A"))
    p.drawText(QRectF(1302, 718, 115, 42), Qt.AlignmentFlag.AlignLeft, "UZUN BACAK (+)\n51. satıra (Direnç)")

    p.setPen(QColor("#94A3B8"))
    p.setFont(QFont(fam, 9))
    p.drawText(QRectF(1152, 766, 262, 28), Qt.AlignmentFlag.AlignCenter, "Yanmazsa sadece LED'i ters çevirip takın!")

    # Alt not
    p.setPen(QColor("#64748B"))
    p.setFont(QFont(fam, 10))
    p.drawText(
        QRectF(85, 845, 950, 32),
        "ÖNEMLİ: Aynı satırdaki (j-i-h-g-f) delikler yatay olarak birbirine bağlıdır. Mavi (-) çizgisindeki delikler dikey olarak birbirine bağlıdır.",
    )

    p.end()

    for path in out_paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(str(path))
        print("SAVED:", path)


if __name__ == "__main__":
    draw_led_diagram(
        [
            Path(r"c:\Users\aliar\OneDrive\Desktop\lisans-tez\hardware\diagrams\esp32_d27_led_breadboard_semasi.png"),
            Path(r"C:\Users\aliar\.gemini\antigravity\brain\1430d570-ea47-418b-bc5a-58eca1a5cc0b\esp32_d27_led_breadboard_semasi.png"),
        ]
    )
