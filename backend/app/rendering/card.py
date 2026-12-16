"""Render danh thiếp 90×54 mm ra HTML/CSS (đơn vị mm) – dùng chung cho xem trước và PDF.

Một trang = một mặt. Cấu trúc mỗi trang (từ ngoài vào trong):
- slug (chỉ khi có dấu cắt): lề trắng chứa dấu cắt;
- bleed: phần nền tràn ra ngoài đường cắt (mặc định 2 mm khi in);
- trim: khổ thành phẩm 90×54 mm;
- safe: vùng an toàn, nội dung cách mép cắt SAFE_MM.

Mọi giá trị người dùng nhập đi qua Jinja2 autoescape; màu đã được kiểm tra dạng #RRGGBB.
"""

import re
from dataclasses import dataclass, field

import segno
from jinja2 import DictLoader, Environment, select_autoescape

from app.modules.templates.schemas import TemplateConfig

CARD_W_MM = 90
CARD_H_MM = 54
SAFE_MM = 3
CROP_SLUG_MM = 5
CROP_MARK_MM = 3.5

FONT_STACKS = {
    "sans": '"Noto Sans", "Liberation Sans", "DejaVu Sans", Arial, Helvetica, sans-serif',
    "serif": '"Noto Serif", "Liberation Serif", "DejaVu Serif", Georgia, "Times New Roman", serif',
}

# Khóa hiển thị ở phần đầu (tên, chức danh…) thay vì trong danh sách liên hệ.
HEADER_KEYS = ("full_name", "position_name", "department_name", "company_name", "brand_name")
# Không in lên danh thiếp dạng dòng chữ.
_SKIP_TYPES = {"LINKS", "IMAGE"}

_ICONS = {
    "phone": '<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/>',  # noqa: E501
    "mail": '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 6L2 7"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/>',  # noqa: E501
    "pin": '<path d="M20 10c0 6-8 12-8 12S4 16 4 10a8 8 0 0 1 16 0z"/><circle cx="12" cy="10" r="3"/>',  # noqa: E501
    "chat": '<path d="M21 11.5a8.4 8.4 0 0 1-12.3 7.5L3 21l2-5.7A8.4 8.4 0 1 1 21 11.5z"/>',
    "dot": '<circle cx="12" cy="12" r="3"/>',
}


@dataclass
class CardItem:
    key: str
    icon: str
    text: str


@dataclass
class CardData:
    """Dữ liệu đã lọc theo cấu hình trường, sẵn sàng đưa vào bố cục."""

    full_name: str
    position_name: str | None = None
    department_name: str | None = None
    company_name: str | None = None
    brand_name: str | None = None
    logo_src: str | None = None
    avatar_src: str | None = None
    qr_url: str | None = None
    # Giá trị theo khóa (đã chuẩn hóa thành chuỗi) của mọi trường được phép in.
    values: dict[str, str] = field(default_factory=dict)
    icons: dict[str, str] = field(default_factory=dict)


@dataclass
class PrintSpec:
    bleed_mm: float = 0
    crop_marks: bool = False
    guides: bool = False

    @property
    def slug_mm(self) -> float:
        return CROP_SLUG_MM if self.crop_marks else 0

    @property
    def page_w(self) -> float:
        return CARD_W_MM + 2 * (self.bleed_mm + self.slug_mm)

    @property
    def page_h(self) -> float:
        return CARD_H_MM + 2 * (self.bleed_mm + self.slug_mm)


def _text(value, field_type: str, key: str) -> str | None:
    if value is None or value == "" or value == [] or value == {}:
        return None
    if field_type in _SKIP_TYPES:
        return None
    if isinstance(value, list):
        parts = [
            str(v).strip() for v in value if isinstance(v, str | int | float) and str(v).strip()
        ]
        return " · ".join(parts) or None
    if isinstance(value, dict):
        return None
    s = str(value).strip()
    if field_type == "URL" or key == "website":
        s = re.sub(r"^https?://", "", s, flags=re.IGNORECASE).rstrip("/")
        s = re.sub(r"^www\.", "", s, flags=re.IGNORECASE) if key != "website" else s
    return s or None


def _icon_for(key: str, field_type: str) -> str:
    if key in ("zalo", "whatsapp"):
        return "chat"
    if key in ("office_address", "google_maps", "address"):
        return "pin"
    if field_type == "PHONE":
        return "phone"
    if field_type == "EMAIL":
        return "mail"
    if field_type == "URL":
        return "globe"
    return "dot"


def build_card_data(
    data: dict,
    fields,
    *,
    logo_src: str | None,
    avatar_src: str | None,
    qr_url: str | None,
) -> CardData:
    """Lọc dữ liệu hồ sơ theo cấu hình trường của công ty và cờ hiển thị trên danh thiếp.

    `fields`: danh sách EffectiveField (profile_fields.service). Một trường được in khi
    đang bật, công ty cho hiện trên danh thiếp và người dùng không tắt (visibility.card).
    """
    data = data or {}
    visibility = data.get("visibility") or {}
    values: dict[str, str] = {}
    icons: dict[str, str] = {}
    avatar_ok = False
    for f in fields:
        if not f.is_enabled or not f.visible_on_card:
            continue
        if f.field_key != "full_name" and not (visibility.get(f.field_key) or {}).get("card", True):
            continue
        raw = (data.get(f.group) or {}).get(f.field_key)
        if f.field_key == "avatar_path":
            avatar_ok = bool(raw)
            continue
        text = _text(raw, f.field_type, f.field_key)
        if text:
            values[f.field_key] = text
            icons[f.field_key] = _icon_for(f.field_key, f.field_type)
    personal = data.get("personal") or {}
    return CardData(
        full_name=str(personal.get("full_name") or "").strip(),
        position_name=values.get("position_name"),
        department_name=values.get("department_name"),
        company_name=values.get("company_name"),
        brand_name=values.get("brand_name"),
        logo_src=logo_src,
        avatar_src=avatar_src if avatar_ok else None,
        qr_url=qr_url,
        values=values,
        icons=icons,
    )


def qr_svg(url: str, dark: str, light: str) -> str:
    """SVG QR co giãn theo khung (thêm viewBox), vector nên nét ở mọi độ phân giải."""
    svg = segno.make(url, error="m", micro=False).svg_inline(dark=dark, light=light, border=2)
    m = re.match(r'<svg width="(\d+)" height="(\d+)"', svg)
    if m:
        w, h = m.groups()
        svg = svg.replace(
            m.group(0),
            f'<svg viewBox="0 0 {w} {h}" preserveAspectRatio="xMidYMid meet" '
            'shape-rendering="crispEdges"',
            1,
        )
    return svg


_PAGE = r"""
{%- macro icon(name) -%}
<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
 stroke-linecap="round" stroke-linejoin="round">{{ icons[name] | safe }}</svg>
{%- endmacro -%}
{%- macro items(keys, cls="") -%}
{%- set shown = [] -%}
{%- for k in keys if k not in header_keys and card.values.get(k) -%}{% do shown.append(k) %}{%- endfor -%}
{%- if shown %}<ul class="items {{ cls }}">
{%- for k in shown %}<li class="item item-{{ k }}">{{ icon(card.icons.get(k, "dot")) }}<span>{{ card.values[k] }}</span></li>{% endfor -%}
</ul>{% endif -%}
{%- endmacro -%}
{%- macro logo(cls="logo") -%}
{%- if s.show_logo and card.logo_src %}<img class="{{ cls }}" src="{{ card.logo_src }}" alt="">
{%- elif s.show_logo and not ("company_name" in s.fields and card.company_name) and (card.brand_name or card.company_name or fallback_company) %}<div class="{{ cls }} logo-text">{{ card.brand_name or card.company_name or fallback_company }}</div>{% endif -%}
{%- endmacro -%}
{%- macro qr_block(cls="qr") -%}
{%- if qr_here and qr_svg %}<div class="{{ cls }}"><div class="qr-code" style="width:{{ qr.size_mm }}mm;height:{{ qr.size_mm }}mm">{{ qr_svg | safe }}</div>
{%- if qr.caption %}<div class="qr-caption">{{ qr.caption }}</div>{% endif %}</div>{% endif -%}
{%- endmacro -%}
{%- macro name_block() -%}
<div class="name-block">
  {%- if "full_name" in s.fields or side == "front" %}<div class="name">{{ card.full_name }}</div>{% endif -%}
  {%- if "position_name" in s.fields and card.position_name %}<div class="position">{{ card.position_name }}</div>{% endif -%}
  {%- if "department_name" in s.fields and card.department_name %}<div class="department">{{ card.department_name }}</div>{% endif -%}
</div>
{%- endmacro -%}
{%- macro company_block() -%}
{%- if "company_name" in s.fields and card.company_name %}<div class="company">{{ card.company_name }}</div>{% endif -%}
{%- if "brand_name" in s.fields and card.brand_name and card.brand_name != card.company_name %}<div class="brand">{{ card.brand_name }}</div>{% endif -%}
{%- endmacro -%}

<section class="page side-{{ side }} layout-{{ s.layout }}{% if s.border %} bordered{% endif %}"
 style="width:{{ spec.page_w }}mm;height:{{ spec.page_h }}mm;--b:{{ spec.bleed_mm }}mm;--bg:{{ s.background }};--fg:{{ s.text_color }};--ac:{{ s.accent_color }};--mu:{{ s.muted_color }};font-family:{{ font }};">
 <div class="bleed" style="left:{{ spec.slug_mm }}mm;top:{{ spec.slug_mm }}mm;width:{{ 90 + 2 * spec.bleed_mm }}mm;height:{{ 54 + 2 * spec.bleed_mm }}mm;">
  <div class="deco"></div>
  <div class="trim" style="left:{{ spec.bleed_mm }}mm;top:{{ spec.bleed_mm }}mm;">
   {%- if s.border %}<div class="frame"></div>{% endif %}
   <div class="safe">
   {%- if side == "front" and s.layout == "classic" %}
    <div class="top-row">{{ logo() }}{% if s.show_avatar and card.avatar_src %}<img class="avatar" src="{{ card.avatar_src }}" alt="">{% endif %}</div>
    {{ name_block() }}
    <div class="rule"></div>
    {{ items(s.fields) }}
    {{ company_block() }}
   {%- elif side == "front" and s.layout == "centered" %}
    {{ logo() }}
    {% if s.show_avatar and card.avatar_src %}<img class="avatar" src="{{ card.avatar_src }}" alt="">{% endif %}
    {{ name_block() }}
    <div class="rule"></div>
    {{ items(s.fields, "inline") }}
    {{ company_block() }}
   {%- elif side == "front" and s.layout == "band" %}
    <div class="band-row">{{ logo() }}{{ company_block() }}</div>
    <div class="band-body">
     {% if s.show_avatar and card.avatar_src %}<img class="avatar" src="{{ card.avatar_src }}" alt="">{% endif %}
     <div>{{ name_block() }}{{ items(s.fields) }}</div>
    </div>
   {%- elif side == "front" and s.layout == "split" %}
    <div class="panel">
     {% if s.show_avatar and card.avatar_src %}<img class="avatar" src="{{ card.avatar_src }}" alt="">{% endif %}
     {{ logo() }}
    </div>
    <div class="main">{{ name_block() }}<div class="rule"></div>{{ items(s.fields) }}{{ company_block() }}</div>
   {%- elif side == "back" and s.layout == "qr_right" %}
    <div class="main">{{ logo() }}{{ name_block() if ("full_name" in s.fields or "position_name" in s.fields) }}{{ company_block() }}{{ items(s.fields) }}</div>
    {{ qr_block() }}
   {%- elif side == "back" and s.layout == "qr_center" %}
    {{ logo() }}
    {{ qr_block() }}
    {{ company_block() }}
    {{ items(s.fields, "inline") }}
   {%- else %}
    {% if s.show_avatar and card.avatar_src %}<img class="avatar" src="{{ card.avatar_src }}" alt="">{% endif %}
    {{ logo("logo logo-big") }}
    {{ name_block() if ("full_name" in s.fields or "position_name" in s.fields) }}
    {{ company_block() }}
    {{ items(s.fields, "inline") }}
   {%- endif %}
   {%- if qr_here and qr_corner %}{{ qr_block("qr qr-corner") }}{% endif %}
   </div>
  </div>
 </div>
 {%- if spec.crop_marks %}
  {%- set o = spec.slug_mm + spec.bleed_mm %}{%- set m = mark_len %}
  {%- for x in [o, o + 90] %}{%- for y in [o, o + 54] %}
  <div class="crop h" style="top:{{ y }}mm;left:{{ (x - spec.bleed_mm - m - 0.5) if x == o else (x + spec.bleed_mm + 0.5) }}mm;width:{{ m }}mm"></div>
  <div class="crop v" style="left:{{ x }}mm;top:{{ (y - spec.bleed_mm - m - 0.5) if y == o else (y + spec.bleed_mm + 0.5) }}mm;height:{{ m }}mm"></div>
  {%- endfor %}{%- endfor %}
 {%- endif %}
 {%- if spec.guides %}
  {%- set o = spec.slug_mm + spec.bleed_mm %}
  <div class="guide trim-guide" style="left:{{ o }}mm;top:{{ o }}mm;width:90mm;height:54mm"></div>
  <div class="guide safe-guide" style="left:{{ o + safe }}mm;top:{{ o + safe }}mm;width:{{ 90 - 2 * safe }}mm;height:{{ 54 - 2 * safe }}mm"></div>
 {%- endif %}
</section>
"""

_CSS = """
@page { size: %(w)smm %(h)smm; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { -webkit-print-color-adjust: exact; print-color-adjust: exact; background: transparent; }
.page { position: relative; overflow: hidden; background: #fff; color: var(--fg);
  page-break-after: always; break-after: page; line-height: 1.25; }
.page:last-child { page-break-after: auto; break-after: auto; }
.bleed { position: absolute; background: var(--bg); overflow: hidden; }
.trim { position: absolute; width: 90mm; height: 54mm; }
.safe { position: absolute; inset: %(safe)smm; display: flex; flex-direction: column; }
.frame { position: absolute; inset: 2mm; border: 0.25mm solid var(--ac); pointer-events: none; }
.bordered .safe { inset: %(safe_b)smm; }
.deco { position: absolute; inset: 0; }
.logo { max-height: 9mm; max-width: 32mm; object-fit: contain; display: block; }
.logo-big { max-height: 16mm; max-width: 50mm; }
.logo-text { font-weight: 700; font-size: 8pt; letter-spacing: .04em; color: var(--ac);
  text-transform: uppercase; max-height: none; max-width: 100%%; overflow: hidden;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.logo-big.logo-text { font-size: 13pt; }
.avatar { width: 15mm; height: 15mm; border-radius: 50%%; object-fit: cover; display: block; }
.name { font-size: 13pt; font-weight: 700; color: var(--fg); line-height: 1.15;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.position { font-size: 8pt; color: var(--ac); font-weight: 600; margin-top: .6mm; }
.department { font-size: 7pt; color: var(--mu); margin-top: .3mm; }
.company { font-size: 7.5pt; font-weight: 700; color: var(--fg); }
.brand { font-size: 6.5pt; color: var(--mu); }
.rule { width: 10mm; height: .4mm; background: var(--ac); margin: 2mm 0; }
.items { list-style: none; margin: 0; padding: 0; font-size: 6.8pt; color: var(--fg); }
.item { display: flex; align-items: center; gap: 1.2mm; margin-top: .55mm; min-width: 0; }
.item span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
.item-bio span, .item-expertise span, .item-services span { white-space: normal;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; }
.ic { width: 2.6mm; height: 2.6mm; flex: none; color: var(--ac); }
.items.inline { display: flex; flex-wrap: wrap; justify-content: center; column-gap: 3mm; }
.qr { display: flex; flex-direction: column; align-items: center; flex: none; }
.qr-code svg { width: 100%%; height: 100%%; display: block; }
.qr-caption { font-size: 5.5pt; color: var(--mu); margin-top: .8mm; text-align: center; max-width: 30mm; }
.qr-corner { position: absolute; right: 0; bottom: 0; }

/* ---- mặt trước ---- */
.side-front.layout-classic .top-row { display: flex; justify-content: space-between; align-items: flex-start; min-height: 9mm; }
.side-front.layout-classic .name-block { margin-top: 2.5mm; }
.side-front.layout-classic .company { margin-top: auto; padding-top: 1mm; }

.side-front.layout-centered .safe { align-items: center; justify-content: center; text-align: center; }
.side-front.layout-centered .logo { margin-bottom: 2mm; }
.side-front.layout-centered .avatar { margin-bottom: 1.5mm; }
.side-front.layout-centered .rule { margin: 1.8mm auto; }
.side-front.layout-centered .name { font-size: 14pt; letter-spacing: .02em; }
.side-front.layout-centered .company { margin-top: 1.5mm; }

.layout-band .deco { background: linear-gradient(to bottom, var(--ac) 0, var(--ac) calc(var(--b) + 14mm), transparent calc(var(--b) + 14mm)); }
.side-front.layout-band .band-row { height: 11mm; display: flex; align-items: center; justify-content: space-between; gap: 3mm; }
.side-front.layout-band .band-row .company, .side-front.layout-band .band-row .brand,
.side-front.layout-band .band-row .logo-text { color: var(--bg); }
.side-front.layout-band .band-row .company { text-align: right; }
.side-front.layout-band .band-body { display: flex; gap: 3mm; align-items: flex-start; margin-top: 4.5mm; }

.layout-split .deco { background: linear-gradient(to right, var(--ac) 0, var(--ac) calc(var(--b) + 28mm), transparent calc(var(--b) + 28mm)); }
.side-front.layout-split .safe { flex-direction: row; gap: 0; }
.side-front.layout-split .panel { width: 22mm; flex: none; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 2.5mm; }
.side-front.layout-split .panel .logo { max-width: 20mm; }
.side-front.layout-split .panel .logo-text { color: var(--bg); font-size: 7pt; white-space: normal; text-align: center; }
.side-front.layout-split .panel .avatar { width: 17mm; height: 17mm; border: .5mm solid var(--bg); }
.side-front.layout-split .main { margin-left: 6mm; flex: 1; min-width: 0; display: flex; flex-direction: column; justify-content: center; }
.side-front.layout-split .company { margin-top: 1.5mm; }

/* ---- mặt sau ---- */
.side-back.layout-qr_right .safe { flex-direction: row; align-items: center; gap: 4mm; }
.side-back.layout-qr_right .main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: .8mm; }
.side-back.layout-qr_right .logo { margin-bottom: 1.5mm; }

.side-back.layout-qr_center .safe, .side-back.layout-logo_center .safe {
  align-items: center; justify-content: center; text-align: center; gap: 1.2mm; }
.side-back.layout-qr_center .logo { max-height: 7mm; }

/* ---- dấu cắt và đường dẫn hướng ---- */
.crop { position: absolute; background: #000; }
.crop.h { height: .1mm; }
.crop.v { width: .1mm; }
.guide { position: absolute; pointer-events: none; }
.trim-guide { outline: .15mm solid rgba(220, 38, 38, .85); }
.safe-guide { outline: .15mm dashed rgba(37, 99, 235, .85); }
"""

_env = Environment(
    loader=DictLoader({"page.html": _PAGE}),
    autoescape=select_autoescape(default=True, default_for_string=True),
    extensions=["jinja2.ext.do"],
    trim_blocks=True,
    lstrip_blocks=True,
)
_page_tpl = _env.get_template("page.html")


def render_side(
    card: CardData,
    config: TemplateConfig,
    side: str,
    spec: PrintSpec,
    *,
    fallback_company: str | None = None,
) -> str:
    s = config.front if side == "front" else config.back
    qr_here = config.qr.side == side and bool(card.qr_url)
    # Bố cục có ô QR riêng: qr_right, qr_center; còn lại đặt QR ở góc dưới phải.
    qr_corner = not (side == "back" and s.layout in ("qr_right", "qr_center"))
    return _page_tpl.render(
        card=card,
        s=s,
        side=side,
        spec=spec,
        qr=config.qr,
        qr_here=qr_here,
        qr_corner=qr_corner,
        qr_svg=qr_svg(card.qr_url, config.qr.dark_color, config.qr.light_color)
        if qr_here
        else None,
        font=FONT_STACKS[s.font_family],
        icons=_ICONS,
        header_keys=HEADER_KEYS,
        safe=SAFE_MM,
        mark_len=CROP_MARK_MM,
        fallback_company=fallback_company,
    )


def render_document(pages: list[str], spec: PrintSpec, *, title: str = "Danh thiếp") -> str:
    """Ghép các trang thành một tài liệu HTML hoàn chỉnh (khổ trang = thành phẩm + bleed)."""
    css = _CSS % {
        "w": f"{spec.page_w:g}",
        "h": f"{spec.page_h:g}",
        "safe": SAFE_MM,
        "safe_b": SAFE_MM + 0.5,
    }
    from html import escape

    return (
        '<!DOCTYPE html><html lang="vi"><head><meta charset="utf-8">'
        f"<title>{escape(title)}</title><style>{css}</style></head><body>"
        + "".join(pages)
        + "</body></html>"
    )
