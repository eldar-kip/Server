from pydantic import BaseModel, ConfigDict, Field


class ManufacturerSchema(BaseModel):
    """Схема производителя шин из справочника."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    country: str | None = None


class ManufacturerCreate(BaseModel):
    """Запрос на создание производителя шин."""

    name: str = Field(..., min_length=1, max_length=50)
    country: str | None = Field(default=None, max_length=50)


class PatternSchema(BaseModel):
    """Схема модели / линейки шины из справочника."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    manufacturer_id: int
    name: str
    seasonality_id: int | None = None


class PatternCreate(BaseModel):
    """Запрос на создание модели / линейки шины."""

    manufacturer_id: int
    name: str = Field(..., min_length=1, max_length=100)
    seasonality_id: int | None = None


class SeasonalitySchema(BaseModel):
    """Схема сезонности шины."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class ConstructionTypeSchema(BaseModel):
    """Схема типа конструкции шины."""

    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str


class LoadIndexSchema(BaseModel):
    """Схема индекса нагрузки шины."""

    model_config = ConfigDict(from_attributes=True)

    code: int
    max_load_kg: int


class SpeedIndexSchema(BaseModel):
    """Схема индекса скорости шины."""

    model_config = ConfigDict(from_attributes=True)

    code: str
    max_speed_kmh: int


class TreadPatternSchema(BaseModel):
    """Схема типа рисунка протектора."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class TechnologySchema(BaseModel):
    """Схема технологии шины (RunFlat, XL, Studded и др.)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    description: str | None = None


class CatalogReferencesResponse(BaseModel):
    """Полный набор справочников для создания и редактирования позиций каталога."""

    manufacturers: list[ManufacturerSchema]
    patterns: list[PatternSchema]
    seasonalities: list[SeasonalitySchema]
    construction_types: list[ConstructionTypeSchema]
    load_indices: list[LoadIndexSchema]
    speed_indices: list[SpeedIndexSchema]
    tread_patterns: list[TreadPatternSchema]
    technologies: list[TechnologySchema]


class TireCatalogCreate(BaseModel):
    """Запрос на создание эталонной позиции номенклатуры предприятия."""

    sku: str = Field(..., min_length=1, max_length=100)
    width_mm: int = Field(..., ge=100, le=500)
    profile_ratio: int = Field(..., ge=20, le=100)
    diameter_inch: int = Field(..., ge=10, le=30)
    construction_type_code: str | None = Field(default=None, max_length=1)
    load_index_code: int | None = None
    speed_index_code: str | None = Field(default=None, max_length=2)
    seasonality_id: int | None = None
    tread_pattern_id: int | None = None
    pattern_id: int | None = None
    search_text: str | None = None


class TireCatalogUpdate(BaseModel):
    """Запрос на частичное обновление эталонной позиции номенклатуры предприятия."""

    sku: str | None = Field(default=None, min_length=1, max_length=100)
    width_mm: int | None = Field(default=None, ge=100, le=500)
    profile_ratio: int | None = Field(default=None, ge=20, le=100)
    diameter_inch: int | None = Field(default=None, ge=10, le=30)
    construction_type_code: str | None = Field(default=None, max_length=1)
    load_index_code: int | None = None
    speed_index_code: str | None = Field(default=None, max_length=2)
    seasonality_id: int | None = None
    tread_pattern_id: int | None = None
    pattern_id: int | None = None
    search_text: str | None = None


class TireCatalogResponse(BaseModel):
    """Эталонная позиция номенклатуры предприятия."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    width_mm: int
    profile_ratio: int
    diameter_inch: int
    construction_type_code: str | None = None
    load_index_code: int | None = None
    speed_index_code: str | None = None
    seasonality_id: int | None = None
    tread_pattern_id: int | None = None
    pattern_id: int | None = None
    search_text: str | None = None
