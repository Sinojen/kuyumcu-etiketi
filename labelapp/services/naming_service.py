"""Product name composition and validation."""

from __future__ import annotations

from product_names import (
    NameValidation,
    compose_label_name,
    validate_composed_name,
    validate_product_name,
    validation_error_payload,
)


class NamingService:
    """Wraps domain naming rules for services and HTTP layer."""

    def compose(self, processing_id: str, stone: str) -> str:
        return compose_label_name(processing_id, stone)

    def validate_composed(self, processing_id: str, stone: str) -> NameValidation:
        return validate_composed_name(processing_id, stone)

    def validate_name(self, name: str) -> NameValidation:
        return validate_product_name(name)

    def error_payload(self, validation: NameValidation) -> dict:
        return validation_error_payload(validation)

    def resolve_from_request(self, data: dict) -> tuple[str, str | None, str]:
        processing = data.get("processing")
        stone = (data.get("stone") or "").strip()
        name = (data.get("name") or "").strip()
        if processing is not None and stone:
            name = self.compose(str(processing), stone)
        return name, processing, stone
