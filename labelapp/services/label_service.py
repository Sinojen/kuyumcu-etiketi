"""Label preview, PDF generation, and validation."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from labelapp.core.paths import OUTPUT_DIR
from labelapp.core.settings import settings
from labelapp.repositories.printer_config_repository import PrinterConfigRepository
from labelapp.services.naming_service import NamingService
from generate import LabelData, generate_label
from labelapp.domain.currency import CurrencyConfig, currency_from_config
from label_dims import LabelDims, dims_from_config
from layout import LayoutPlan, plan_layout


@dataclass
class PreviewResult:
    plan: LayoutPlan
    name_valid: bool
    canonical_name: str | None
    name_error: str | None
    suggestions: list[str]
    dims: LabelDims


class LabelService:
    """Orchestrates layout planning and PDF output."""

    def __init__(
        self,
        config_repo: PrinterConfigRepository | None = None,
        naming: NamingService | None = None,
    ) -> None:
        self.config_repo = config_repo or PrinterConfigRepository()
        self.naming = naming or NamingService()

    def current_dims(self) -> LabelDims:
        return dims_from_config(self.config_repo.load())

    def current_currency(self) -> CurrencyConfig:
        return currency_from_config(self.config_repo.load())

    def preview(self, name: str, price: int, processing: str | None, stone: str) -> PreviewResult:
        if processing is not None and stone:
            name = self.naming.compose(str(processing), stone)
            check = self.naming.validate_composed(str(processing), stone)
        else:
            check = self.naming.validate_name(name)

        dims = self.current_dims()
        currency = self.current_currency()
        plan = plan_layout(name, price, dims=dims, currency=currency)
        return PreviewResult(
            plan=plan,
            name_valid=check.valid,
            canonical_name=check.canonical,
            name_error=check.error,
            suggestions=list(check.suggestions),
            dims=dims,
        )

    def generate_pdf(self, name: str, price: int, processing: str | None, stone: str) -> tuple[Path, LayoutPlan, list[str]]:
        if processing is not None and stone:
            check = self.naming.validate_composed(str(processing), stone)
            name = check.canonical or self.naming.compose(str(processing), stone)
        else:
            check = self.naming.validate_name(name)
            name = check.canonical or name

        dims = self.current_dims()
        currency = self.current_currency()
        label = LabelData.from_name_price(name, price, currency=currency)
        safe = re.sub(r'[<>:"/\\|?*]', "_", label.name)
        OUTPUT_DIR.mkdir(exist_ok=True)
        out_path = OUTPUT_DIR / f"{settings.app_name} - {safe}.pdf"
        plan = generate_label(label, out_path, dims=dims, currency=currency)

        if plan.mode == "2line":
            lines = [plan.left_lines[0], plan.price_text]
        else:
            lines = plan.left_lines + [plan.price_text]
        return out_path, plan, lines

    def health_check(self) -> tuple[bool, str | None]:
        try:
            dims = self.current_dims()
            p_short = plan_layout("Firuze", 2200, dims=dims)
            if not p_short.left_lines or p_short.name_size < 6.8:
                return False, "Firuze layout invalid"
            p3 = plan_layout("B. Kaplangözü", 2200, dims=dims)
            if p3.mode != "3line" or p3.y_bottom is None:
                return False, "3line layout invalid"
            return True, None
        except Exception as exc:
            return False, str(exc)
