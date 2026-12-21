import asyncio

from mongomock_motor import AsyncMongoMockClient
from app.services.resource_summary_service import get_resource_summary


def test_quantity_readiness_and_division_join():
    async def run():
        db = AsyncMongoMockClient().summary_test
        await db.sections.insert_one({"section_id": "SEC-1", "division": "Ranchi", "origin_station": "A", "destination_station": "B"})
        await db.resources.insert_many([
            {"section_id": "SEC-1", "resource_type": "Crew", "status": "Available", "quantity": 2},
            {"section_id": "SEC-1", "resource_type": "Crew", "status": "Reserved", "quantity": 8},
            {"section_id": "JH-UNKNOWN", "resource_type": "Material", "status": "Available", "quantity": 3, "skill_or_item": "Module"},
        ])
        result = await get_resource_summary(db)
        assert result["overall"] == {"total": 13, "available": 5, "readiness_pct": 38.5}
        assert result["by_type"]["Crew"]["readiness_pct"] == 20
        assert result["by_status"] == {"Available": 5, "Reserved": 8}
        assert result["unassigned_records"] == 1
        assert result["shortages"][0]["reason"] == "Only 2 of 10 Crew available"
    asyncio.run(run())


def test_empty_resource_summary():
    result = asyncio.run(get_resource_summary(AsyncMongoMockClient().empty_summary))
    assert result["overall"] == {"total": 0, "available": 0, "readiness_pct": None}
    assert result["shortages"] == []
    assert result["unassigned_records"] == 0


def test_guest_can_read_resource_summary(client, monkeypatch):
    monkeypatch.setenv("GUEST_ACCESS_ENABLED", "true")
    token = client.post("/api/auth/guest").json()["access_token"]
    response = client.get("/api/resources/summary", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200, response.text
    assert "overall" in response.json()
