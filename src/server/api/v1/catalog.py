from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.ml_worker.vector_search import build_tire_search_text
from src.server.api.deps import get_current_user, require_role
from src.server.core.database import get_db
from src.server.models.references import (
    ConstructionType,
    LoadIndex,
    Manufacturer,
    Pattern,
    Seasonality,
    SpeedIndex,
    Technology,
    TreadPattern,
)
from src.server.models.tire import Tire
from src.server.models.user import RoleEnum, User
from src.server.schemas.catalog import (
    CatalogReferencesResponse,
    TireCatalogCreate,
    TireCatalogResponse,
    TireCatalogUpdate,
)

router = APIRouter(prefix="/api/v1/catalog", tags=["Номенклатура предприятия"])


async def _load_tire_with_relations(db: AsyncSession, tire_id: int) -> Tire:
    """Загружает шину со связанными pattern/manufacturer/seasonality/technologies для генерации search_text."""
    stmt = (
        select(Tire)
        .where(Tire.id == tire_id)
        .execution_options(populate_existing=True)
        .options(
            selectinload(Tire.pattern).selectinload(Pattern.manufacturer),
            selectinload(Tire.seasonality),
            selectinload(Tire.technologies),
        )
    )
    res = await db.execute(stmt)
    return res.scalar_one()


@router.get("/tires", response_model=list[TireCatalogResponse])
async def list_catalog_tires(
    search: str | None = Query(None, description="Поиск по SKU или search_text (регистронезависимый)"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Tire]:
    """Возвращает список эталонных позиций номенклатуры предприятия с опциональным поиском."""
    stmt = select(Tire)
    if search and search.strip():
        pattern_str = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Tire.sku.ilike(pattern_str),
                Tire.search_text.ilike(pattern_str),
            )
        )
    stmt = stmt.order_by(Tire.id.asc()).offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.get("/references", response_model=CatalogReferencesResponse)
async def get_catalog_references(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CatalogReferencesResponse:
    """Возвращает все справочники каталога шин для форм создания и редактирования."""
    manufacturers = list(
        (await db.execute(select(Manufacturer).order_by(Manufacturer.name.asc()))).scalars().all()
    )
    patterns = list(
        (await db.execute(select(Pattern).order_by(Pattern.name.asc()))).scalars().all()
    )
    seasonalities = list(
        (await db.execute(select(Seasonality).order_by(Seasonality.id.asc()))).scalars().all()
    )
    construction_types = list(
        (await db.execute(select(ConstructionType).order_by(ConstructionType.code.asc()))).scalars().all()
    )
    load_indices = list(
        (await db.execute(select(LoadIndex).order_by(LoadIndex.code.asc()))).scalars().all()
    )
    speed_indices = list(
        (await db.execute(select(SpeedIndex).order_by(SpeedIndex.code.asc()))).scalars().all()
    )
    tread_patterns = list(
        (await db.execute(select(TreadPattern).order_by(TreadPattern.id.asc()))).scalars().all()
    )
    technologies = list(
        (await db.execute(select(Technology).order_by(Technology.id.asc()))).scalars().all()
    )

    return CatalogReferencesResponse(
        manufacturers=manufacturers,
        patterns=patterns,
        seasonalities=seasonalities,
        construction_types=construction_types,
        load_indices=load_indices,
        speed_indices=speed_indices,
        tread_patterns=tread_patterns,
        technologies=technologies,
    )


@router.post(
    "/tires",
    response_model=TireCatalogResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_catalog_tire(
    payload: TireCatalogCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(RoleEnum.FULL_ADMIN, RoleEnum.ADMIN)),
) -> Tire:
    """Создает новую эталонную позицию шины в каталоге предприятия."""
    normalized_sku = payload.sku.strip()
    if not normalized_sku:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="SKU не может быть пустым",
        )

    existing = await db.execute(select(Tire).where(Tire.sku == normalized_sku))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Позиция с SKU '{normalized_sku}' уже существует в каталоге",
        )

    explicit_search_text = payload.search_text.strip() if payload.search_text else None
    tire = Tire(
        sku=normalized_sku,
        width_mm=payload.width_mm,
        profile_ratio=payload.profile_ratio,
        diameter_inch=payload.diameter_inch,
        construction_type_code=payload.construction_type_code,
        load_index_code=payload.load_index_code,
        speed_index_code=payload.speed_index_code,
        seasonality_id=payload.seasonality_id,
        tread_pattern_id=payload.tread_pattern_id,
        pattern_id=payload.pattern_id,
        search_text=explicit_search_text,
    )
    db.add(tire)
    await db.flush()

    if not explicit_search_text:
        tire = await _load_tire_with_relations(db, tire.id)
        tire.search_text = build_tire_search_text(tire)

    await db.commit()
    await db.refresh(tire)
    return tire


@router.patch("/tires/{tire_id}", response_model=TireCatalogResponse)
async def update_catalog_tire(
    tire_id: int,
    payload: TireCatalogUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(RoleEnum.FULL_ADMIN, RoleEnum.ADMIN)),
) -> Tire:
    """Обновляет характеристики эталонной позиции шины в каталоге предприятия."""
    res = await db.execute(select(Tire).where(Tire.id == tire_id))
    tire = res.scalar_one_or_none()
    if tire is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Позиция каталога с id={tire_id} не найдена",
        )

    update_data = payload.model_dump(exclude_unset=True)
    if "sku" in update_data:
        if update_data["sku"] is None or not str(update_data["sku"]).strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="SKU не может быть пустым",
            )
        new_sku = str(update_data["sku"]).strip()
        if new_sku != tire.sku:
            dup = await db.execute(select(Tire).where(Tire.sku == new_sku))
            if dup.scalar_one_or_none() is not None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Позиция с SKU '{new_sku}' уже существует в каталоге",
                )
        update_data["sku"] = new_sku

    explicit_search_text: str | None = None
    has_explicit_search_text = False
    if "search_text" in update_data:
        raw_st = update_data["search_text"]
        if raw_st is not None and str(raw_st).strip():
            explicit_search_text = str(raw_st).strip()
            update_data["search_text"] = explicit_search_text
            has_explicit_search_text = True
        else:
            update_data["search_text"] = None

    for field_name, value in update_data.items():
        setattr(tire, field_name, value)

    await db.flush()

    if not has_explicit_search_text:
        tire = await _load_tire_with_relations(db, tire.id)
        tire.search_text = build_tire_search_text(tire)

    await db.commit()
    await db.refresh(tire)
    return tire


@router.delete("/tires/{tire_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_catalog_tire(
    tire_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(RoleEnum.FULL_ADMIN, RoleEnum.ADMIN)),
) -> None:
    """Удаляет эталонную позицию шины из каталога предприятия."""
    res = await db.execute(select(Tire).where(Tire.id == tire_id))
    tire = res.scalar_one_or_none()
    if tire is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Позиция каталога с id={tire_id} не найдена",
        )

    await db.delete(tire)
    await db.commit()
