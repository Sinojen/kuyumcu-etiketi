"""Kuyumcu Etiketi — PDF label generator."""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass
from pathlib import Path

from reportlab.lib.colors import black, white
from reportlab.pdfgen import canvas

from config import APP_SLUG
from labelapp.domain.currency import CurrencyConfig, currency_from_config
from label_dims import DEFAULT_DIMS, LabelDims, dims_from_config
from layout import (
    FONT,
    LEFT_X,
    LayoutPlan,
    left_zone_x,
    plan_layout,
    _clean_name,
)
from printer_send import load_config


@dataclass
class LabelData:
    name: str
    price_text: str

    @classmethod
    def from_name_price(
        cls,
        name: str,
        price: int | str,
        currency: CurrencyConfig | None = None,
    ) -> "LabelData":
        name = _clean_name(name)
        currency = currency or currency_from_config(None)
        if isinstance(price, str):
            amount = currency.parse_amount(price)
        else:
            amount = int(price)
        return cls(name=name, price_text=currency.format_price(amount))

    @classmethod
    def from_batch_item(cls, item: dict) -> "LabelData":
        if item.get("layout") == "2line":
            name = item["line1"]
            if name.lower().endswith(" tesbih"):
                name = name[: -len(" tesbih")].strip()
        else:
            name = item["line1"]
        price = item["line2"].replace(" TL", "").strip()
        return cls.from_name_price(name, price)


def generate_label(
    data: LabelData,
    output_path: str | Path,
    dims: LabelDims | None = None,
    currency: CurrencyConfig | None = None,
) -> LayoutPlan:
    dims = dims or DEFAULT_DIMS
    currency = currency or currency_from_config(None)

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    amount = currency.parse_amount(data.price_text) if data.price_text else 0
    plan = plan_layout(data.name, amount, dims=dims, currency=currency)
    c = canvas.Canvas(str(output_path), pagesize=(dims.page_w, dims.page_h))
    c.setFillColor(white)
    c.rect(0, 0, dims.page_w, dims.page_h, fill=1, stroke=0)
    c.setFillColor(black)

    if plan.mode == "2line":
        c.setFont(FONT, plan.name_size)
        for line, y in zip(plan.left_lines, plan.y_lines):
            x = left_zone_x(line, plan.name_size, dims) if plan.name_centered else (plan.name_x or LEFT_X)
            c.drawString(x, y, line)
        c.setFont(FONT, plan.price_size)
        price_x = plan.price_x if plan.price_x is not None else LEFT_X
        c.drawString(price_x, plan.y_price, plan.price_text)
    else:
        c.setFont(FONT, plan.name_size)
        for line, y in zip(plan.left_lines, plan.y_lines):
            c.drawString(left_zone_x(line, plan.name_size, dims), y, line)
        c.setFont(FONT, plan.price_size)
        price_x = plan.price_x if plan.price_x is not None else LEFT_X
        c.drawString(price_x, plan.y_price, plan.price_text)

    c.showPage()
    c.save()
    return plan


def generate_batch(items: list[dict], output_dir: str | Path, dims: LabelDims | None = None) -> list[Path]:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for item in items:
        data = LabelData.from_batch_item(item)
        safe_name = re.sub(r'[<>:"/\\|?*]', "_", data.name)
        out = output_dir / f"{APP_SLUG} - {safe_name}.pdf"
        generate_label(data, out, dims=dims)
        results.append(out)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Kuyumcu Etiketi PDF label generator")
    parser.add_argument("--name", help="Product name")
    parser.add_argument("--price", type=int, help="Price (TL)")
    parser.add_argument("--output", "-o", help="Output PDF path")
    parser.add_argument("--batch", help="Batch from products.json")
    parser.add_argument("--output-dir", default="output", help="Batch output directory")
    args = parser.parse_args()

    cfg = load_config()
    dims = dims_from_config(cfg)

    if args.batch:
        paths = generate_batch(
            json.loads(Path(args.batch).read_text(encoding="utf-8")),
            args.output_dir,
            dims=dims,
        )
        print(f"{len(paths)} PDF created: {args.output_dir}")
        return

    if not args.name or args.price is None:
        parser.error("--name and --price required")

    data = LabelData.from_name_price(args.name, args.price)
    out = Path(args.output) if args.output else Path("output") / f"{APP_SLUG} - {data.name}.pdf"
    plan = generate_label(data, out, dims=dims)
    print(f"PDF: {out}")
    print(f"  Layout: {plan.mode}")
    if plan.mode == "2line":
        print(f"  {plan.left_line}  |  {plan.price_text}")
    else:
        print(f"  {plan.name}  |  {plan.price_text}  |  {plan.bottom}")


if __name__ == "__main__":
    main()
