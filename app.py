from __future__ import print_function

import json
import os
import uuid
from datetime import datetime, timedelta

from flask import Flask, jsonify, request, send_from_directory, render_template


app = Flask(__name__, static_folder="static", template_folder="templates")

DATA_PATH = os.path.join(os.path.dirname(__file__), "data.json")

VALID_FOLLOWUP_TYPES = {
    "phone": "电话沟通",
    "online_meeting": "线上会议",
    "visit": "上门拜访",
    "email": "邮件沟通",
    "other": "其他",
}


def _now_iso_local():
    # Local time without timezone to keep browser <-> backend comparisons simple.
    return datetime.now().strftime("%Y-%m-%dT%H:%M")


def _parse_dt(s):
    """
    Parse datetime-local strings (YYYY-MM-DDTHH:MM) or dates (YYYY-MM-DD).
    Returns datetime or None.
    """
    if not s:
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%dT%H:%M")
    except Exception:
        pass
    try:
        return datetime.strptime(s, "%Y-%m-%d")
    except Exception:
        return None


def _seed_data():
    sales = [
        {"id": "s1", "name": "张三"},
        {"id": "s2", "name": "李四"},
        {"id": "s3", "name": "王五"},
    ]
    customers = [
        {
            "id": "c1",
            "name": "Acme 科技有限公司",
            "industry": "SaaS",
            "stage": "需求收集",
            "owner_sales_id": "s1",
            "contact": "张总",
            "phone": "13800000001",
        },
        {
            "id": "c2",
            "name": "绿城建设集团",
            "industry": "建筑工程",
            "stage": "方案评估",
            "owner_sales_id": "s2",
            "contact": "陈经理",
            "phone": "13800000002",
        },
        {
            "id": "c3",
            "name": "星河贸易（上海）",
            "industry": "贸易",
            "stage": "洽谈中",
            "owner_sales_id": "s3",
            "contact": "李总",
            "phone": "13800000003",
        },
    ]

    followups = [
        {
            "id": str(uuid.uuid4()),
            "customer_id": "c1",
            "sales_id": "s1",
            "type": "phone",
            "occurred_at": "2026-03-18T10:20",
            "summary": "初步确认需求与采购周期",
            "content": "对方关注交付周期与预算区间，约定下周补充材料。",
            "next_followup_at": "2026-03-25T14:00",
            "created_at": "2026-03-18T10:25",
        },
        {
            "id": str(uuid.uuid4()),
            "customer_id": "c1",
            "sales_id": "s1",
            "type": "online_meeting",
            "occurred_at": "2026-03-20T15:10",
            "summary": "线上对齐功能范围",
            "content": "演示了关键流程，双方对权限/审批流达成共识。",
            "next_followup_at": "2026-03-28T11:00",
            "created_at": "2026-03-20T15:20",
        },
        {
            "id": str(uuid.uuid4()),
            "customer_id": "c2",
            "sales_id": "s2",
            "type": "visit",
            "occurred_at": "2026-03-15T09:30",
            "summary": "上门调研现状与痛点",
            "content": "了解了现有系统架构，梳理了数据迁移风险点。",
            "next_followup_at": "",
            "created_at": "2026-03-15T09:45",
        },
    ]
    return {"sales": sales, "customers": customers, "followups": followups}


def _load_data():
    if not os.path.exists(DATA_PATH):
        data = _seed_data()
        with open(DATA_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        return data
    with open(DATA_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_data(data):
    tmp_path = DATA_PATH + ".tmp"
    with open(tmp_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp_path, DATA_PATH)


def _find_customer(data, customer_id):
    for c in data["customers"]:
        if c["id"] == customer_id:
            return c
    return None


def _find_sales(data, sales_id):
    for s in data["sales"]:
        if s["id"] == sales_id:
            return s
    return None


def _type_label(type_key):
    return VALID_FOLLOWUP_TYPES.get(type_key, type_key)


def _followups_for_customer(data, customer_id):
    items = [f for f in data["followups"] if f["customer_id"] == customer_id]
    # Sort: occurred_at desc (fallback created_at), immutable history.
    def _key(x):
        return (x.get("occurred_at") or "", x.get("created_at") or "")

    items.sort(key=_key, reverse=True)
    # Add computed display label without mutating stored objects.
    return [
        {
            **f,
            "type_label": _type_label(f.get("type")),
            "sales_name": (_find_sales(data, f.get("sales_id")) or {}).get("name", ""),
        }
        for f in items
    ]


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/crm/followups")
def followups_page():
    return render_template("index.html")


@app.route("/api/sales", methods=["GET"])
def api_sales():
    data = _load_data()
    return jsonify({"sales": data["sales"]})


@app.route("/api/customers", methods=["GET"])
def api_customers():
    data = _load_data()
    customers = []
    for c in data["customers"]:
        owner = _find_sales(data, c.get("owner_sales_id")) or {}
        customers.append(
            {
                **c,
                "owner_sales_name": owner.get("name", ""),
            }
        )
    # Keep stable ordering for prototype readability.
    return jsonify({"customers": customers})


@app.route("/api/customers/<customer_id>", methods=["GET"])
def api_customer_detail(customer_id):
    data = _load_data()
    customer = _find_customer(data, customer_id)
    if not customer:
        return jsonify({"error": "customer_not_found"}), 404
    owner = _find_sales(data, customer.get("owner_sales_id")) or {}
    return jsonify({**customer, "owner_sales_name": owner.get("name", "")})


@app.route("/api/customers/<customer_id>/followups", methods=["GET"])
def api_followups(customer_id):
    data = _load_data()
    if not _find_customer(data, customer_id):
        return jsonify({"error": "customer_not_found"}), 404
    return jsonify({"followups": _followups_for_customer(data, customer_id)})


@app.route("/api/customers/<customer_id>/followups", methods=["POST"])
def api_create_followup(customer_id):
    data = _load_data()
    if not _find_customer(data, customer_id):
        return jsonify({"error": "customer_not_found"}), 404

    payload = request.get_json(silent=True) or {}
    type_key = payload.get("type")
    occurred_at = payload.get("occurred_at") or ""
    sales_id = payload.get("sales_id") or ""
    summary = (payload.get("summary") or "").strip()
    content = (payload.get("content") or "").strip()
    next_followup_at = (payload.get("next_followup_at") or "").strip()

    if type_key not in VALID_FOLLOWUP_TYPES:
        return jsonify({"error": "invalid_type", "valid_types": list(VALID_FOLLOWUP_TYPES.keys())}), 400

    if not occurred_at or not _parse_dt(occurred_at):
        return jsonify({"error": "invalid_occurred_at"}), 400

    if not _find_sales(data, sales_id):
        return jsonify({"error": "invalid_sales_id"}), 400

    if not content:
        return jsonify({"error": "content_required"}), 400

    created_at = _now_iso_local()
    event = {
        "id": str(uuid.uuid4()),
        "customer_id": customer_id,
        "sales_id": sales_id,
        "type": type_key,
        "occurred_at": occurred_at,
        "summary": summary,
        "content": content,
        "next_followup_at": next_followup_at,
        "created_at": created_at,
    }
    data["followups"].append(event)
    _save_data(data)

    return jsonify({"ok": True, "followup": {**event, "type_label": _type_label(type_key), "sales_name": _find_sales(data, sales_id).get("name", "")}})


def _kpi_summary(data, window_days=7):
    """
    KPI 预览（原型版）：
    - 总跟进次数
    - 电话/线上会议/上门拜访 分类型计数
    - 覆盖客户数（不同客户去重）
    - 最近一次跟进时间
    - 接下来 window_days 内有“下次跟进日期”的事件数
    """
    now = datetime.now()
    window_end = now + timedelta(days=window_days)

    followups = data["followups"]
    by_sales = {}
    for s in data["sales"]:
        by_sales[s["id"]] = {
            "sales_id": s["id"],
            "sales_name": s.get("name", ""),
            "total_events": 0,
            "phone_calls": 0,
            "online_meetings": 0,
            "visits": 0,
            "distinct_customers": set(),
            "last_event_at": "",
            "next_followups_due": 0,
        }

    for f in followups:
        sid = f.get("sales_id")
        if sid not in by_sales:
            continue
        st = by_sales[sid]
        st["total_events"] += 1
        st["distinct_customers"].add(f.get("customer_id"))

        if f.get("type") == "phone":
            st["phone_calls"] += 1
        elif f.get("type") == "online_meeting":
            st["online_meetings"] += 1
        elif f.get("type") == "visit":
            st["visits"] += 1

        occurred_dt = _parse_dt(f.get("occurred_at") or "")
        last_dt = _parse_dt(st["last_event_at"]) if st["last_event_at"] else None
        if occurred_dt and (not last_dt or occurred_dt > last_dt):
            st["last_event_at"] = f.get("occurred_at") or ""

        nf_dt = _parse_dt(f.get("next_followup_at") or "")
        if nf_dt and now <= nf_dt <= window_end:
            st["next_followups_due"] += 1

    result = []
    for sid, st in by_sales.items():
        result.append(
            {
                "sales_id": st["sales_id"],
                "sales_name": st["sales_name"],
                "total_events": st["total_events"],
                "phone_calls": st["phone_calls"],
                "online_meetings": st["online_meetings"],
                "visits": st["visits"],
                "distinct_customers": len(st["distinct_customers"]),
                "last_event_at": st["last_event_at"],
                "next_followups_due": st["next_followups_due"],
            }
        )
    # Desc by total_events for readability.
    result.sort(key=lambda x: x.get("total_events", 0), reverse=True)
    return result


@app.route("/api/kpi/summary", methods=["GET"])
def api_kpi_summary():
    data = _load_data()
    window_days = request.args.get("window_days", default="7")
    try:
        window_days = int(window_days)
    except Exception:
        window_days = 7
    return jsonify({"kpi_window_days": window_days, "by_sales": _kpi_summary(data, window_days=window_days)})


@app.route("/healthz", methods=["GET"])
def healthz():
    return jsonify({"ok": True})


if __name__ == "__main__":
    # For prototype convenience; in real deployment, use gunicorn/uwsgi.
    app.run(host="0.0.0.0", port=5000, debug=True)

