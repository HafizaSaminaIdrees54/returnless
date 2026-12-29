from datetime import datetime
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

class SignupIn(BaseModel):
    store_name: str = Field(min_length=2, max_length=120)
    domain: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=100)

    @field_validator("domain")
    @classmethod
    def normalize_domain(cls, value):
        value = value.strip().lower()
        parsed = urlsplit(value if "://" in value else "https://" + value)
        if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username
                or parsed.password or parsed.path not in {"", "/"} or parsed.query or parsed.fragment):
            raise ValueError("Enter a store domain without a path or credentials")
        host = parsed.hostname
        if "." not in host and host != "localhost":
            raise ValueError("Enter a valid store domain")
        if any(not part or len(part) > 63 or part.startswith("-") or part.endswith("-")
               or not all(char.isalnum() or char == "-" for char in part) for part in host.split(".")):
            raise ValueError("Enter a valid store domain")
        return host

    @field_validator("password")
    @classmethod
    def bcrypt_length(cls, value):
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value

class LoginIn(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str

    @field_validator("email")
    @classmethod
    def normalize_login_email(cls, value):
        value = value.strip().lower()
        if value.count("@") != 1 or "." not in value.split("@", 1)[1] or any(char.isspace() for char in value):
            raise ValueError("Enter a valid email address")
        return value

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict

class SizeRowIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    id: int | None = None
    label: str = Field(min_length=1, max_length=20)
    chest: float | None = Field(default=None, gt=0)
    waist: float | None = Field(default=None, gt=0)
    hip: float | None = Field(default=None, gt=0)
    length: float | None = Field(default=None, gt=0)
    inseam: float | None = Field(default=None, gt=0)
    shoulder: float | None = Field(default=None, gt=0)
    measurements: dict[str, float | None] = Field(default_factory=dict)

    @field_validator("label")
    @classmethod
    def clean_size_label(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Size label is required")
        return value

    @field_validator("measurements")
    @classmethod
    def positive_extra_measurements(cls, values):
        for name, value in values.items():
            if value is not None and value <= 0:
                raise ValueError(f"{name.replace('_', ' ').title()} must be greater than zero")
        return values


class CustomMeasurementIn(BaseModel):
    key: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9_]+$")
    label: str = Field(min_length=1, max_length=60)

class ProductIn(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    sku: str = Field(min_length=1, max_length=80)
    category: str = "Apparel"
    description: str = ""
    cut: str = "Regular"
    stretch: bool = False
    size_unit: str = "cm"
    custom_measurements: list[CustomMeasurementIn] = Field(default_factory=list)
    size_rows: list[SizeRowIn] = Field(min_length=1)

    @field_validator("size_unit")
    @classmethod
    def valid_size_unit(cls, value):
        if value not in {"cm", "in"}:
            raise ValueError("Size unit must be cm or in")
        return value

    @model_validator(mode="after")
    def validate_size_chart(self):
        labels = [row.label.strip().casefold() for row in self.size_rows]
        if any(not label for label in labels):
            raise ValueError("Every size row needs a size label")
        if len(labels) != len(set(labels)):
            raise ValueError("Size labels must be unique")
        custom_keys = [column.key for column in self.custom_measurements]
        if len(custom_keys) != len(set(custom_keys)):
            raise ValueError("Custom measurement columns must be unique")
        reserved = {"label", "chest", "waist", "hip", "length", "inseam", "shoulder", "bust", "sleeve_length", "outseam", "dress_length"}
        if reserved.intersection(custom_keys):
            raise ValueError("A custom measurement duplicates a standard chart column")
        custom_labels = [column.label.strip().casefold() for column in self.custom_measurements]
        if len(custom_labels) != len(set(custom_labels)):
            raise ValueError("Custom measurement labels must be unique")
        category = self.category.strip().casefold()
        if "dress" in category:
            required = ("bust", "waist", "hip", "shoulder", "dress_length")
        elif any(term in category for term in ("jean", "trouser", "pant")):
            required = ("waist", "hip", "inseam", "outseam")
        elif any(term in category for term in ("shirt", "top", "blouse")):
            first = "bust" if any(term in category for term in ("top", "blouse")) else "chest"
            required = (first, "waist", "shoulder", "length", "sleeve_length")
        elif any(term in category for term in ("jacket", "coat", "outerwear")):
            required = ("chest", "waist", "shoulder", "length", "sleeve_length")
        else:
            required = ("chest", "waist", "hip", "length")
        for row in self.size_rows:
            values = row.model_dump()
            values.update(row.measurements)
            for key in required:
                if values.get(key) is None:
                    label = key.replace("_", " ").title()
                    raise ValueError(f"{row.label}: {label} is required for {self.category}")
        return self
    @field_validator("cut")
    @classmethod
    def valid_cut(cls, value):
        if value not in {"Slim", "Regular", "Relaxed"}: raise ValueError("Cut must be Slim, Regular, or Relaxed")
        return value

class RecommendationIn(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    store_key: str
    product_sku: str
    height_cm: float = Field(ge=120, le=230)
    fit_preference: str
    reference_brand: str | None = Field(default=None, max_length=120)
    reference_size: str | None = Field(default=None, max_length=20)
    reference_gender: str = "Unisex"
    reference_region: str = "US"
    body_measurements: dict[str, float] = Field(default_factory=dict)
    body_measurement_unit: str = "cm"
    session_id: str = Field(min_length=4, max_length=80)
    @field_validator("fit_preference")
    @classmethod
    def fit(cls, value):
        if value not in {"Slim", "Regular", "Relaxed"}: raise ValueError("Choose Slim, Regular, or Relaxed")
        return value

    @model_validator(mode="after")
    def reference_or_measurements(self):
        if self.reference_brand and not self.reference_size:
            raise ValueError("Choose your usual size for the selected brand")
        if not self.reference_brand and not self.body_measurements:
            raise ValueError("Choose a brand size or enter body measurements")
        for key, value in self.body_measurements.items():
            if value <= 0:
                raise ValueError(f"{key.replace('_', ' ').title()} must be greater than zero")
        if self.body_measurement_unit not in {"cm", "in"}:
            raise ValueError("Body measurement unit must be cm or in")
        return self

class BrandSizeMappingIn(BaseModel):
    brand: str = Field(min_length=1, max_length=120)
    gender: str = Field(min_length=1, max_length=20)
    category: str = Field(min_length=1, max_length=80)
    region: str = Field(min_length=1, max_length=24)
    size_label: str = Field(min_length=1, max_length=20)
    chest_min: float | None = Field(default=None, gt=0)
    chest_max: float | None = Field(default=None, gt=0)
    waist_min: float | None = Field(default=None, gt=0)
    waist_max: float | None = Field(default=None, gt=0)
    hip_min: float | None = Field(default=None, gt=0)
    hip_max: float | None = Field(default=None, gt=0)
    measurement_unit: str = "cm"
    source: str = Field(min_length=2, max_length=255)
    source_url: str | None = None
    verified: bool = False

    @field_validator("measurement_unit")
    @classmethod
    def valid_unit(cls, value):
        if value not in {"cm", "in"}:
            raise ValueError("Measurement unit must be cm or in")
        return value

    @model_validator(mode="after")
    def ranges_are_ordered(self):
        if all(getattr(self, f"{measure}_min") is None for measure in ("chest", "waist", "hip")):
            raise ValueError("Provide at least one published chest, waist, or hip measurement range")
        for measure in ("chest", "waist", "hip"):
            low, high = getattr(self, f"{measure}_min"), getattr(self, f"{measure}_max")
            if (low is None) != (high is None):
                raise ValueError(f"Provide both {measure} minimum and maximum, or leave both blank")
            if low is not None and high <= low:
                raise ValueError(f"{measure.title()} maximum must be greater than its minimum")
        return self

class RecommendationFeedbackIn(BaseModel):
    result: str
    order_id: str | None = Field(default=None, max_length=80)

    @field_validator("result")
    @classmethod
    def valid_feedback_result(cls, value):
        if value not in {"too_small", "perfect", "too_large"}:
            raise ValueError("Choose too small, perfect, or too large")
        return value

class WidgetConfigIn(BaseModel):
    primary_color: str = Field(default="#FF5A36", pattern=r"^#[0-9a-fA-F]{6}$")
    background_color: str = Field(default="#FFF6EC", pattern=r"^#[0-9a-fA-F]{6}$")
    font: str = "Inter"
    radius: int = Field(default=14, ge=0, le=32)
    language: str = "en"
    units: str = "cm"
    confidence_threshold: int = Field(default=70, ge=50, le=95)
    enabled: bool = True
    categories: str = ""
    ab_enabled: bool = False
    traffic_percentage: int = Field(default=50, ge=0, le=100)
