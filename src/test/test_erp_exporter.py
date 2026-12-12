# [1C/ERP DISABLED] Тесты экспорта в 1С CommerceML 2.08 и ERP Webhook временно закомментированы.
# Для повторного включения раскомментируйте код ниже, а также роуты в src/server/api/v1/procurement.py.
#
# import json
# from unittest.mock import AsyncMock, MagicMock, patch
# import xml.etree.ElementTree as ET
# from httpx import AsyncClient
# from sqlalchemy.ext.asyncio import AsyncSession
#
# from src.server.models import (
#     MatchStatusEnum,
#     OptimizationResult,
#     ProcurementSession,
#     RawOfferItem,
#     Supplier,
#     TaskStatusEnum,
#     Tire,
#     User,
# )
# from src.server.services.erp_exporter import ERPExporterService
#
#
# async def test_commerceml_xml_json_export_and_webhook(
#     client: AsyncClient,
#     db_session: AsyncSession,
#     buyer_user: User,
#     buyer_token: str,
# ) -> None:
#     """Проверяет валидность CommerceML XML, JSON-снапшот, скачивание через API и HMAC Webhook."""
#     ...
