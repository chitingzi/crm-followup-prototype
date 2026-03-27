from app import app


def run():
    client = app.test_client()

    customers = client.get("/api/customers").get_json()["customers"]
    assert customers
    cid = customers[0]["id"]

    sales = client.get("/api/sales").get_json()["sales"]
    assert sales
    sid = sales[0]["id"]

    f0 = client.get(f"/api/customers/{cid}/followups").get_json()["followups"]
    assert isinstance(f0, list)

    payload = {
        "type": "phone",
        "occurred_at": "2026-03-27T10:00",
        "sales_id": sid,
        "summary": "测试摘要",
        "content": "测试内容：用于验证创建与追溯",
        "next_followup_at": "2026-03-28T10:00",
    }
    resp = client.post(f"/api/customers/{cid}/followups", json=payload)
    assert resp.status_code == 200, resp.get_data(as_text=True)

    f1 = client.get(f"/api/customers/{cid}/followups").get_json()["followups"]
    assert len(f1) == len(f0) + 1

    kpi = client.get("/api/kpi/summary?window_days=7").get_json()["by_sales"]
    assert isinstance(kpi, list)

    print("selftest OK")


if __name__ == "__main__":
    run()

