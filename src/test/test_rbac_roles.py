from unittest.mock import patch

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.server.models import (
    MLTrainingJob,
    ProcurementSession,
    RawOfferItem,
    TaskStatusEnum,
    Tire,
    TrainingStatusEnum,
    User,
)


async def test_register_defaults_to_pending_user_and_auth_me_returns_roles(
    client: AsyncClient,
    pending_user: User,
    buyer_user: User,
    admin_user: User,
    full_admin_user: User,
    pending_token: str,
    buyer_token: str,
    admin_token: str,
    full_admin_token: str,
) -> None:
    """Регистрация создает пользователя в роли user (ожидает подтверждения), а /auth/me возвращает точную роль."""
    reg_resp = await client.post(
        "/auth/register",
        json={"email": "newpending@tradesync.com", "password": "strongpassword"},
    )
    assert reg_resp.status_code == 201
    reg_data = reg_resp.json()
    assert reg_data["email"] == "newpending@tradesync.com"
    assert reg_data["role"] == "user"

    login_resp = await client.post(
        "/auth/login",
        json={"email": "newpending@tradesync.com", "password": "strongpassword"},
    )
    assert login_resp.status_code == 200
    new_token = login_resp.json()["access_token"]

    expected_profiles = [
        (new_token, "newpending@tradesync.com", "user"),
        (pending_token, pending_user.email, "user"),
        (buyer_token, buyer_user.email, "manager"),
        (admin_token, admin_user.email, "admin"),
        (full_admin_token, full_admin_user.email, "full_admin"),
    ]
    for token, expected_email, expected_role in expected_profiles:
        me_resp = await client.get(
            "/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert me_resp.status_code == 200
        me_data = me_resp.json()
        assert me_data["email"] == expected_email
        assert me_data["role"] == expected_role


async def test_pending_user_blocked_until_promoted_by_full_admin(
    client: AsyncClient,
    pending_token: str,
    full_admin_token: str,
) -> None:
    """Новый пользователь с ролью user блокируется (403) до назначения роли manager главным администратором."""
    reg_resp = await client.post(
        "/auth/register",
        json={"email": "awaiting@tradesync.com", "password": "strongpassword"},
    )
    assert reg_resp.status_code == 201
    user_id = reg_resp.json()["id"]
    assert reg_resp.json()["role"] == "user"

    login_resp = await client.post(
        "/auth/login",
        json={"email": "awaiting@tradesync.com", "password": "strongpassword"},
    )
    assert login_resp.status_code == 200
    user_token = login_resp.json()["access_token"]
    user_headers = {"Authorization": f"Bearer {user_token}"}

    # Проверяем блокировку всех бизнес-ручек для newly registered user и pending_token
    for token_headers in (user_headers, {"Authorization": f"Bearer {pending_token}"}):
        assert (await client.get("/api/v1/procurement/sessions", headers=token_headers)).status_code == 403
        assert (await client.get("/api/v1/catalog/tires", headers=token_headers)).status_code == 403
        assert (await client.get("/api/v1/ml/models", headers=token_headers)).status_code == 403
        assert (await client.get("/api/v1/users", headers=token_headers)).status_code == 403
        assert (
            await client.post(
                "/api/v1/ai/match-tables",
                headers=token_headers,
                json={
                    "enterprise_table": [{"sku": "Michelin PS4 225/45 R17"}],
                    "supplier_table": [{"raw_name": "Michelin PS4 225/45R17", "price": 10000.0}],
                },
            )
        ).status_code == 403

    # full_admin назначает роль manager
    full_admin_headers = {"Authorization": f"Bearer {full_admin_token}"}
    promote_resp = await client.patch(
        f"/api/v1/users/{user_id}/role",
        headers=full_admin_headers,
        json={"role": "manager"},
    )
    assert promote_resp.status_code == 200
    assert promote_resp.json()["role"] == "manager"

    # Тем же токеном теперь доступны /auth/me (manager), закупочные сессии и каталог
    me_after = await client.get("/auth/me", headers=user_headers)
    assert me_after.status_code == 200
    assert me_after.json()["role"] == "manager"

    assert (await client.get("/api/v1/procurement/sessions", headers=user_headers)).status_code == 200
    assert (await client.get("/api/v1/catalog/tires", headers=user_headers)).status_code == 200

    # full_admin может вернуть пользователя обратно в статус ожидания (user)
    demote_resp = await client.patch(
        f"/api/v1/users/{user_id}/role",
        headers=full_admin_headers,
        json={"role": "user"},
    )
    assert demote_resp.status_code == 200
    assert demote_resp.json()["role"] == "user"
    assert (await client.get("/api/v1/procurement/sessions", headers=user_headers)).status_code == 403


async def test_full_admin_can_list_users_and_manage_roles(
    client: AsyncClient,
    buyer_user: User,
    admin_user: User,
    full_admin_user: User,
    full_admin_token: str,
) -> None:
    """full_admin управляет списком пользователей и ролями, включая алиас meneger и запрет самопонижения."""
    headers = {"Authorization": f"Bearer {full_admin_token}"}

    list_resp = await client.get("/api/v1/users", headers=headers)
    assert list_resp.status_code == 200
    users_data = list_resp.json()
    emails = {u["email"]: u["role"] for u in users_data}
    assert emails[buyer_user.email] == "manager"
    assert emails[admin_user.email] == "admin"
    assert emails[full_admin_user.email] == "full_admin"

    for requested_role, expected_role in [
        ("admin", "admin"),
        ("meneger", "manager"),
        ("full_admin", "full_admin"),
        ("manager", "manager"),
    ]:
        patch_resp = await client.patch(
            f"/api/v1/users/{buyer_user.id}/role",
            headers=headers,
            json={"role": requested_role},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["role"] == expected_role

    for demote_role in ("admin", "manager", "user"):
        self_demote_resp = await client.patch(
            f"/api/v1/users/{full_admin_user.id}/role",
            headers=headers,
            json={"role": demote_role},
        )
        assert self_demote_resp.status_code == 400


async def test_admin_and_manager_forbidden_from_user_management(
    client: AsyncClient,
    other_buyer_user: User,
    buyer_token: str,
    admin_token: str,
) -> None:
    """admin и manager получают 403 Forbidden на чтение и изменение пользователей."""
    for token in (admin_token, buyer_token):
        headers = {"Authorization": f"Bearer {token}"}
        list_resp = await client.get("/api/v1/users", headers=headers)
        assert list_resp.status_code == 403

        patch_resp = await client.patch(
            f"/api/v1/users/{other_buyer_user.id}/role",
            headers=headers,
            json={"role": "admin"},
        )
        assert patch_resp.status_code == 403


async def test_catalog_tires_rbac(
    client: AsyncClient,
    db_session: AsyncSession,
    buyer_token: str,
    admin_token: str,
    full_admin_token: str,
) -> None:
    """admin и full_admin могут создавать/редактировать/удалять шины каталога, manager — только читать."""
    existing_tire = Tire(
        sku="BASE-TIRE-205-55-R16",
        width_mm=205,
        profile_ratio=55,
        diameter_inch=16,
    )
    db_session.add(existing_tire)
    await db_session.commit()
    await db_session.refresh(existing_tire)

    manager_headers = {"Authorization": f"Bearer {buyer_token}"}
    get_resp = await client.get("/api/v1/catalog/tires", headers=manager_headers)
    assert get_resp.status_code == 200
    assert any(t["sku"] == "BASE-TIRE-205-55-R16" for t in get_resp.json())

    mgr_post = await client.post(
        "/api/v1/catalog/tires",
        headers=manager_headers,
        json={"sku": "MGR-DENIED-225-45-R17", "width_mm": 225, "profile_ratio": 45, "diameter_inch": 17},
    )
    assert mgr_post.status_code == 403

    mgr_patch = await client.patch(
        f"/api/v1/catalog/tires/{existing_tire.id}",
        headers=manager_headers,
        json={"width_mm": 215},
    )
    assert mgr_patch.status_code == 403

    mgr_delete = await client.delete(
        f"/api/v1/catalog/tires/{existing_tire.id}",
        headers=manager_headers,
    )
    assert mgr_delete.status_code == 403

    for idx, token in enumerate((admin_token, full_admin_token), start=1):
        headers = {"Authorization": f"Bearer {token}"}
        create_resp = await client.post(
            "/api/v1/catalog/tires",
            headers=headers,
            json={
                "sku": f"ROLE-CREATED-{idx}",
                "width_mm": 225,
                "profile_ratio": 45,
                "diameter_inch": 17,
            },
        )
        assert create_resp.status_code == 201
        created_id = create_resp.json()["id"]

        patch_resp = await client.patch(
            f"/api/v1/catalog/tires/{created_id}",
            headers=headers,
            json={"width_mm": 235},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["width_mm"] == 235

        del_resp = await client.delete(
            f"/api/v1/catalog/tires/{created_id}",
            headers=headers,
        )
        assert del_resp.status_code == 204


async def test_ml_train_and_activate_rbac(
    client: AsyncClient,
    db_session: AsyncSession,
    admin_user: User,
    buyer_token: str,
    admin_token: str,
    full_admin_token: str,
) -> None:
    """admin и full_admin могут запускать обучение и активировать модели; manager получает 403."""
    completed_job = MLTrainingJob(
        user_id=admin_user.id,
        model_name="tradesync-bi-encoder",
        model_version="1.2.0",
        base_model="intfloat/multilingual-e5-large",
        batch_size=16,
        epochs=2,
        learning_rate=2e-5,
        val_split=0.2,
        dataset_size=20,
        status=TrainingStatusEnum.COMPLETED,
        s3_uri="s3://tradesync-models/tradesync-bi-encoder/1.2.0",
    )
    db_session.add(completed_job)
    await db_session.commit()
    await db_session.refresh(completed_job)

    manager_headers = {"Authorization": f"Bearer {buyer_token}"}
    mgr_train = await client.post(
        "/api/v1/ml/train",
        headers=manager_headers,
        json={"model_name": "denied-model", "model_version": "0.1.0"},
    )
    assert mgr_train.status_code == 403

    mgr_activate = await client.post(
        f"/api/v1/ml/models/{completed_job.id}/activate",
        headers=manager_headers,
    )
    assert mgr_activate.status_code == 403

    with (
        patch("src.server.api.v1.ml_ops.run_training_job.delay") as mock_delay,
        patch("src.server.api.v1.ml_ops.set_active_model_uri") as mock_set_uri,
    ):
        for idx, token in enumerate((admin_token, full_admin_token), start=1):
            headers = {"Authorization": f"Bearer {token}"}
            train_resp = await client.post(
                "/api/v1/ml/train",
                headers=headers,
                json={"model_name": f"rbac-model-{idx}", "model_version": f"1.0.{idx}"},
            )
            assert train_resp.status_code == 201
            train_data = train_resp.json()
            assert train_data["status"] == "PENDING"

            activate_resp = await client.post(
                f"/api/v1/ml/models/{completed_job.id}/activate",
                headers=headers,
            )
            assert activate_resp.status_code == 200
            assert activate_resp.json()["active_model_uri"] == completed_job.s3_uri

        assert mock_delay.call_count == 2
        assert mock_set_uri.call_count == 2
        mock_set_uri.assert_called_with(completed_job.s3_uri)


async def test_manager_procurement_workflow_and_session_visibility(
    client: AsyncClient,
    db_session: AsyncSession,
    other_buyer_user: User,
    buyer_token: str,
    other_buyer_token: str,
    admin_token: str,
    full_admin_token: str,
) -> None:
    """manager выполняет upload -> rematch -> approve -> optimize и видит только свои сессии; admin/full_admin видят все."""
    tire = Tire(
        sku="Continental PremiumContact 6 205/55 R16",
        width_mm=205,
        profile_ratio=55,
        diameter_inch=16,
    )
    db_session.add(tire)
    await db_session.commit()
    await db_session.refresh(tire)

    csv_content = "Наименование;Цена;Количество\nContinental PC6 205/55R16;7500;10\n".encode("utf-8-sig")
    manager_headers = {"Authorization": f"Bearer {buyer_token}"}

    with patch("src.server.api.v1.procurement.process_procurement_session.delay") as mock_proc_delay:
        upload_resp = await client.post(
            "/api/v1/procurement/upload",
            headers=manager_headers,
            files={"file": ("price.csv", csv_content, "text/csv")},
        )
    assert upload_resp.status_code == 200
    upload_data = upload_resp.json()
    session_id = upload_data["session_id"]
    assert upload_data["total_items"] == 1
    mock_proc_delay.assert_called_once_with(session_id)

    other_session = ProcurementSession(
        user_id=other_buyer_user.id,
        title="Сессия второго менеджера",
        status=TaskStatusEnum.PENDING,
        total_items=1,
        matched_items=0,
    )
    db_session.add(other_session)
    await db_session.commit()
    await db_session.refresh(other_session)

    # Видимость сессий по ролям
    mgr1_sessions = await client.get("/api/v1/procurement/sessions", headers=manager_headers)
    assert mgr1_sessions.status_code == 200
    assert [s["id"] for s in mgr1_sessions.json()] == [session_id]

    mgr2_sessions = await client.get(
        "/api/v1/procurement/sessions",
        headers={"Authorization": f"Bearer {other_buyer_token}"},
    )
    assert mgr2_sessions.status_code == 200
    assert [s["id"] for s in mgr2_sessions.json()] == [other_session.id]

    for priv_token in (admin_token, full_admin_token):
        priv_sessions = await client.get(
            "/api/v1/procurement/sessions",
            headers={"Authorization": f"Bearer {priv_token}"},
        )
        assert priv_sessions.status_code == 200
        returned_ids = {s["id"] for s in priv_sessions.json()}
        assert returned_ids == {session_id, other_session.id}

    # Переводим сессию в COMPLETED после фоновой обработки, чтобы выполнить rematch -> approve -> optimize
    session_obj = (
        await db_session.execute(select(ProcurementSession).where(ProcurementSession.id == session_id))
    ).scalar_one()
    session_obj.status = TaskStatusEnum.COMPLETED
    await db_session.commit()

    offer_item = (
        await db_session.execute(select(RawOfferItem).where(RawOfferItem.session_id == session_id))
    ).scalar_one()

    rematch_resp = await client.patch(
        f"/api/v1/procurement/items/{offer_item.id}",
        headers=manager_headers,
        json={"tire_id": tire.id},
    )
    assert rematch_resp.status_code == 200
    rematch_data = rematch_resp.json()
    assert rematch_data["match_status"] == "MANUAL"
    assert rematch_data["confidence_score"] == 1.0
    assert rematch_data["matched_tire"]["id"] == tire.id

    approve_resp = await client.post(
        f"/api/v1/procurement/{session_id}/approve",
        headers=manager_headers,
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "APPROVED"

    optimize_resp = await client.post(
        f"/api/v1/procurement/{session_id}/optimize",
        headers=manager_headers,
        json={"demand": [{"tire_id": tire.id, "required_qty": 4}]},
    )
    assert optimize_resp.status_code == 200
    opt_data = optimize_resp.json()
    assert opt_data["session_id"] == session_id
    assert len(opt_data["allocations"]) == 1
    assert opt_data["allocations"][0]["qty"] == 4
    assert opt_data["total_cost"] == 30000.0
