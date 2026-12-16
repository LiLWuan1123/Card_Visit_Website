import uuid
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

FieldGroup = Literal["PERSONAL", "BUSINESS", "CONTACT", "EXTRA"]
InputGroup = Literal["PERSONAL", "CONTACT", "EXTRA"]
FieldType = Literal[
    "TEXT", "TEXTAREA", "EMAIL", "PHONE", "URL", "IMAGE", "SELECT", "MULTI_TEXT", "LINKS"
]


class LabelI18n(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vi: str = Field(min_length=1, max_length=100)
    en: str | None = Field(None, max_length=100)


class ValidationRules(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_length: int | None = Field(None, ge=1, le=2000)
    max_items: int | None = Field(None, ge=1, le=50)
    options: list[str] | None = Field(None, max_length=50)


class FieldDefinitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    field_key: str
    group_code: str
    field_type: str
    source: str
    label_i18n: dict
    validation_rules: dict
    is_system: bool
    sort_order: int


class FieldDefinitionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,49}$")
    group_code: InputGroup
    field_type: FieldType
    label_i18n: LabelI18n
    validation_rules: ValidationRules = ValidationRules()
    sort_order: int = Field(1000, ge=0, le=100000)


class FieldDefinitionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label_i18n: LabelI18n | None = None
    validation_rules: ValidationRules | None = None
    sort_order: int | None = Field(None, ge=0, le=100000)


class EffectiveFieldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    field_key: str
    group_code: str
    field_type: str
    source: str
    label_i18n: dict
    validation_rules: dict
    is_system: bool
    is_input: bool
    is_enabled: bool
    is_required: bool
    visible_on_card: bool
    visible_on_public_page: bool
    employee_can_edit: bool
    display_order: int
    default_value: Any


class BrandOption(BaseModel):
    id: uuid.UUID
    name: str


class ProfileFieldsConfig(BaseModel):
    """Mọi thứ frontend cần để dựng form hồ sơ của một công ty."""

    company_id: uuid.UUID
    company_name: str
    fields: list[EffectiveFieldOut]
    brands: list[BrandOption]


class FieldSettingIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    field_id: uuid.UUID
    is_enabled: bool = True
    is_required: bool = False
    visible_on_card: bool = True
    visible_on_public_page: bool = True
    employee_can_edit: bool = True
    display_order: int = Field(0, ge=0, le=100000)
    default_value: Any = None


class FieldSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    items: list[FieldSettingIn] = Field(max_length=200)
