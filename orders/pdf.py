from __future__ import annotations

import io
from pathlib import Path
from typing import TYPE_CHECKING, Any

from django.conf import settings
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

if TYPE_CHECKING:
    from orders.models import Order

_FONT_REGISTERED = False


def _ensure_cyrillic_font() -> str:
    """Реєструє шрифт з підтримкою української кирилиці для ReportLab"""
    global _FONT_REGISTERED
    font_name = "VaultDejaVu"

    if _FONT_REGISTERED:
        return font_name

    candidates: list[Path] = [
        Path(settings.BASE_DIR) / "static" / "fonts" / "DejaVuSans.ttf",
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/dejavu/DejaVuSans.ttf"),
    ]

    registered = False
    for candidate in candidates:
        if candidate.exists():
            try:
                pdfmetrics.registerFont(TTFont(font_name, str(candidate)))
                registered = True
                break
            except Exception:
                continue

    if not registered:
        font_name = "Helvetica"

    _FONT_REGISTERED = True
    return font_name


def generate_order_passport_pdf(order: Order) -> bytes:
    """
    Генерує ексклюзивний PDF-документ «Винний паспорт замовлення» (Ітерація 8).
    Використовує ReportLab Platypus для безпомилкового формування в оперативній пам'яті.
    """
    font_name = _ensure_cyrillic_font()
    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )

    sample_styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "VaultTitle",
        parent=sample_styles["Normal"],
        fontName=font_name,
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#92400E"),
    )
    subtitle_style = ParagraphStyle(
        "VaultSubtitle",
        parent=sample_styles["Normal"],
        fontName=font_name,
        fontSize=9,
        leading=12,
        textColor=colors.HexColor("#78716C"),
    )
    header_meta_style = ParagraphStyle(
        "VaultHeaderMeta",
        parent=sample_styles["Normal"],
        fontName=font_name,
        fontSize=9,
        leading=13,
        alignment=2,  # Right aligned
        textColor=colors.HexColor("#292524"),
    )
    section_h2 = ParagraphStyle(
        "VaultSectionH2",
        parent=sample_styles["Normal"],
        fontName=font_name,
        fontSize=11,
        leading=15,
        textColor=colors.HexColor("#78350F"),
    )
    body_style = ParagraphStyle(
        "VaultBody",
        parent=sample_styles["Normal"],
        fontName=font_name,
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#1C1917"),
    )
    body_bold = ParagraphStyle(
        "VaultBodyBold",
        parent=body_style,
        fontName=font_name,
        textColor=colors.HexColor("#0C0A09"),
    )
    th_style = ParagraphStyle(
        "VaultTH",
        parent=sample_styles["Normal"],
        fontName=font_name,
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#F59E0B"),
    )
    price_total_style = ParagraphStyle(
        "VaultPriceTotal",
        parent=sample_styles["Normal"],
        fontName=font_name,
        fontSize=12,
        leading=16,
        alignment=2,
        textColor=colors.HexColor("#B45309"),
    )
    notes_style = ParagraphStyle(
        "VaultNotes",
        parent=sample_styles["Normal"],
        fontName=font_name,
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#44403C"),
    )
    footer_style = ParagraphStyle(
        "VaultFooter",
        parent=sample_styles["Normal"],
        fontName=font_name,
        fontSize=7.5,
        leading=10,
        alignment=1,  # Center
        textColor=colors.HexColor("#A8A29E"),
    )

    story: list[Any] = []

    # 1. ХЕДЕР (Логотип, Назва бренду та Метадані замовлення)
    logo_path = Path(settings.BASE_DIR) / "static" / "img" / "logo.png"
    logo_elem: Any = ""
    if logo_path.exists():
        try:
            logo_elem = Image(str(logo_path), width=42 * mm, height=22 * mm)
        except Exception:
            logo_elem = ""

    header_left = [
        Paragraph("<b>WINE VAULT</b>", title_style),
        Paragraph("Глобальний Реєстр та Маркетплейс Крафтового Виноробства", subtitle_style),
        Paragraph("Офіційний сертифікат автентичності та походження вінтажів", subtitle_style),
    ]

    order_date_str = order.created_at.strftime("%d.%m.%Y, %H:%M")
    header_right = [
        Paragraph(f"<b>ПАСПОРТ ЗАМОВЛЕННЯ #WV-{order.id:05d}</b>", header_meta_style),
        Paragraph(f"Дата видачі: {order_date_str}", header_meta_style),
        Paragraph(f"Статус: <b>{order.get_status_display()}</b>", header_meta_style),
        Paragraph(f"Public ID: <font size=7>{order.public_id}</font>", header_meta_style),
    ]

    header_table_data = [
        [logo_elem, header_left, header_right]
        if logo_elem
        else [header_left, "", header_right]
    ]

    header_col_widths = [45 * mm, 75 * mm, 62 * mm] if logo_elem else [100 * mm, 10 * mm, 72 * mm]
    header_table = Table(header_table_data, colWidths=header_col_widths)
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 4 * mm))

    # Золотиста розділювальна смуга
    story.append(
        HRFlowable(
            width="100%",
            thickness=1.5,
            color=colors.HexColor("#D97706"),
            spaceBefore=1,
            spaceAfter=10,
        )
    )

    # 2. ДЕТАЛІ ОТРИМУВАЧА ТА ДОСТАВКИ
    story.append(Paragraph("<b>1. ДАНІ ОТРИМУВАЧА ТА ЛОГІСТИКА ДОСТАВКИ</b>", section_h2))
    story.append(Spacer(1, 2 * mm))

    ttn_text = order.tracking_number if order.tracking_number else "Очікує формування сомельє"
    buyer_info = [
        Paragraph(f"<b>Отримувач:</b> {order.buyer_name}", body_style),
        Paragraph(f"<b>Телефон:</b> {order.buyer_phone}", body_style),
        Paragraph(f"<b>Email:</b> {order.buyer_email}", body_style),
    ]
    delivery_info = [
        Paragraph(f"<b>Спосіб доставки:</b> {order.get_delivery_method_display()}", body_style),
        Paragraph(f"<b>Місто та пункт:</b> {order.city}, {order.destination}", body_style),
        Paragraph(f"<b>Номер експрес-ТТН:</b> <b>{ttn_text}</b>", body_style),
    ]

    logistics_table = Table([[buyer_info, delivery_info]], colWidths=[91 * mm, 91 * mm])
    logistics_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FBF8F3")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#E7E5E4")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ]
        )
    )
    story.append(logistics_table)
    story.append(Spacer(1, 5 * mm))

    # 3. ТАБЛИЦЯ ЗАМОВЛЕНИХ ВІНТАЖІВ
    story.append(Paragraph("<b>2. РЕЄСТР КРАФТОВИХ ВІНТАЖІВ У ЗАМОВЛЕННІ</b>", section_h2))
    story.append(Spacer(1, 2 * mm))

    items_table_data = [
        [
            Paragraph("<b>№</b>", th_style),
            Paragraph("<b>Вино / Виноробня</b>", th_style),
            Paragraph("<b>Характеристики</b>", th_style),
            Paragraph("<b>Оцінки</b>", th_style),
            Paragraph("<b>К-сть</b>", th_style),
            Paragraph("<b>Ціна</b>", th_style),
            Paragraph("<b>Сума</b>", th_style),
        ]
    ]

    order_items = list(order.items.select_related("wine", "wine__sommelier"))
    for idx, item in enumerate(order_items, start=1):
        wine_obj = item.wine
        if wine_obj:
            characteristics = f"{wine_obj.year} р. • {wine_obj.region}<br/>Сорт: {wine_obj.grape}"
            somm_rating = f"{wine_obj.rating}/100"
            master_r = f"{wine_obj.master_rating}/100" if wine_obj.master_rating else "Очікує"
            ratings_text = f"Сомельє: {somm_rating}<br/>Метр: {master_r}"
        else:
            characteristics = "Крафтовий колекційний зразок"
            ratings_text = "Підтверджено"

        wine_title_cell = [
            Paragraph(f"<b>{item.wine_title}</b>", body_bold),
            Paragraph(f"<font color='#78716C'>{item.winery_name}</font>", subtitle_style),
        ]

        items_table_data.append(
            [
                Paragraph(str(idx), body_style),
                wine_title_cell,
                Paragraph(characteristics, body_style),
                Paragraph(ratings_text, body_style),
                Paragraph(f"{item.quantity} шт.", body_style),
                Paragraph(f"€{item.unit_price}", body_style),
                Paragraph(f"<b>€{item.subtotal}</b>", body_bold),
            ]
        )

    items_table = Table(
        items_table_data,
        colWidths=[8 * mm, 52 * mm, 42 * mm, 30 * mm, 14 * mm, 18 * mm, 18 * mm],
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#292524")),
                ("ALIGN", (0, 0), (0, -1), "CENTER"),
                ("ALIGN", (4, 0), (-1, -1), "RIGHT"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E7E5E4")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#FCFBF9")]),
            ]
        )
    )
    story.append(items_table)
    story.append(Spacer(1, 3 * mm))

    # Загальна сума
    total_p = Paragraph(
        f"<b>Загальна вартість замовлення: €{order.total_price}</b>",
        price_total_style,
    )
    story.append(total_p)
    story.append(Spacer(1, 5 * mm))

    # 4. ДЕГУСТАЦІЙНИЙ ПОРАДНИК ТА НОТАТКИ СОМЕЛЬЄ
    story.append(
        Paragraph("<b>3. ДЕГУСТАЦІЙНІ НОТАТКИ ТА РЕКОМЕНДАЦІЇ З ПОДАЧІ</b>", section_h2)
    )
    story.append(Spacer(1, 2 * mm))

    tasting_cards: list[Any] = []
    for item in order_items:
        wine_obj = item.wine
        if wine_obj and wine_obj.tasting_notes:
            notes = wine_obj.tasting_notes
        else:
            notes = (
                "Елегантний букет із гармонійним балансом смаку, витриманий "
                "відповідно до стандартів авторського виноробства."
            )

        wine_type = getattr(wine_obj, "wine_type", "") if wine_obj else ""
        if "white" in wine_type or "sparkling" in wine_type:
            temp_rec = (
                "8–10 °C (охолоджене). Ідеально до морепродуктів, річкової риби та ніжних сирів."
            )
        else:
            temp_rec = (
                "16–18 °C. Рекомендовано дати вину 'подихати' або декантувати "
                "протягом 25–30 хвилин перед дегустацією."
            )

        tasting_cards.append([
            Paragraph(f"<b>{item.wine_title} ({item.winery_name}):</b>", body_bold),
            Paragraph(f"<i>Нотатки:</i> {notes}", notes_style),
            Paragraph(f"<i>Подача:</i> {temp_rec}", notes_style),
            Spacer(1, 1.5 * mm),
        ])

    flat_tasting = [elem for card in tasting_cards for elem in card]
    tasting_box = Table([[flat_tasting]], colWidths=[182 * mm])
    tasting_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FBF8F3")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#D97706")),
                ("LEFTPADDING", (0, 0), (-1, -1), 10),
                ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(KeepTogether(tasting_box))
    story.append(Spacer(1, 5 * mm))

    # 5. ПЕЧАТКА АВТЕНТИЧНОСТІ ТА СЕРТИФІКАЦІЯ
    cert_text = (
        "<b>СЕРТИФІКАТ АВТЕНТИЧНОСТІ ТА ТЕМПЕРАТУРНОГО РЕЖИМУ:</b><br/>"
        "Wine Vault гарантує, що кожна пляшка з цього замовлення походить безпосередньо з льоху "
        "сертифікованого автора-сомельє. Витримано за температури 12–14 °C та вологості 70–75%. "
        "Транспортування здійснюється у спеціальних захисних термо-кейсах."
    )
    cert_p = Paragraph(cert_text, notes_style)

    sign_left = [
        Paragraph("<b>Зберігач льоху (Автор-сомельє):</b>", body_style),
        Spacer(1, 6 * mm),
        Paragraph("____________________ / Підпис та печатка Шато /", subtitle_style),
    ]
    sign_right = [
        Paragraph("<b>Головний Сомельє Wine Vault (Метр):</b>", body_style),
        Spacer(1, 6 * mm),
        Paragraph("<b>alex-adm</b> [ЕЦП: VAULT-CERT-AUTHENTIC-2026]", subtitle_style),
    ]

    signatures_table = Table(
        [
            [cert_p, ""],
            [sign_left, sign_right],
        ],
        colWidths=[91 * mm, 91 * mm],
    )
    signatures_table.setStyle(
        TableStyle(
            [
                ("SPAN", (0, 0), (1, 0)),
                ("BACKGROUND", (0, 0), (1, 0), colors.HexColor("#F5F5F4")),
                ("BOX", (0, 0), (-1, -1), 0.8, colors.HexColor("#E7E5E4")),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(KeepTogether(signatures_table))
    story.append(Spacer(1, 4 * mm))

    # 6. ФУТЕР
    story.append(
        HRFlowable(
            width="100%",
            thickness=0.5,
            color=colors.HexColor("#D7D3D0"),
            spaceBefore=2,
            spaceAfter=4,
        )
    )
    story.append(
        Paragraph(
            "&copy; 2026 WINE VAULT — Глобальний Реєстр Крафтового Виноробства. "
            "Створено з повагою до лози та традицій. Документ сформовано автоматично.",
            footer_style,
        )
    )

    doc.build(story)
    return buffer.getvalue()
