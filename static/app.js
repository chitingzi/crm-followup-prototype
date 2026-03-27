const $ = (id) => document.getElementById(id);

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatLocalDateTime(s) {
  if (!s) return "";
  // Backend stores "YYYY-MM-DDTHH:MM" without timezone; Date will interpret as local.
  const d = new Date(s);
  if (Number.isNaN(d.getTime())) return s;
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")} ${String(
    d.getHours()
  ).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

let state = {
  customers: [],
  sales: [],
  selectedCustomerId: null,
  followups: [],
};

async function apiGet(path) {
  const res = await fetch(path, { method: "GET" });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data && data.error ? data.error : `GET ${path} failed`);
  }
  return data;
}

async function apiPost(path, payload) {
  const res = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const msg = data && data.error ? `${data.error}` : `POST ${path} failed`;
    throw new Error(msg);
  }
  return data;
}

function setError(msg) {
  $("formError").textContent = msg || "";
}

function initDefaultDatetime() {
  const el = $("occurredAt");
  if (!el.value) {
    const now = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    el.value = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}T${pad(now.getHours())}:${pad(
      now.getMinutes()
    )}`;
  }
}

function renderCustomerList() {
  const list = $("customerList");
  const q = ($("customerSearch").value || "").trim().toLowerCase();
  const filtered = state.customers.filter((c) => {
    if (!q) return true;
    const hay = `${c.name || ""} ${c.contact || ""}`.toLowerCase();
    return hay.includes(q);
  });

  list.innerHTML = "";
  if (filtered.length === 0) {
    const div = document.createElement("div");
    div.className = "muted";
    div.textContent = "没有匹配客户";
    list.appendChild(div);
    return;
  }

  filtered.forEach((c) => {
    const item = document.createElement("div");
    item.className = "customer-item" + (c.id === state.selectedCustomerId ? " active" : "");
    item.innerHTML = `<div class="customer-name">${escapeHtml(c.name || "")}</div><div class="customer-contact">${escapeHtml(
      c.contact || ""
    )}</div>`;
    item.addEventListener("click", () => selectCustomer(c.id));
    list.appendChild(item);
  });
}

async function loadSales() {
  const data = await apiGet("/api/sales");
  state.sales = data.sales || [];

  const sel = $("salesId");
  sel.innerHTML = "";
  state.sales.forEach((s) => {
    const opt = document.createElement("option");
    opt.value = s.id;
    opt.textContent = s.name;
    sel.appendChild(opt);
  });
}

async function loadCustomers() {
  const data = await apiGet("/api/customers");
  state.customers = data.customers || [];
}

async function loadCustomerDetail(customerId) {
  const data = await apiGet(`/api/customers/${customerId}`);
  const meta = $("customerMeta");
  meta.textContent = `${data.owner_sales_name ? `负责人：${data.owner_sales_name}` : ""}  `;

  $("customerDetail").innerHTML = `
    <div class="kv"><div class="k">客户名称</div><div class="v">${escapeHtml(data.name || "")}</div></div>
    <div class="kv"><div class="k">联系人</div><div class="v">${escapeHtml(data.contact || "")}</div></div>
    <div class="kv"><div class="k">行业</div><div class="v">${escapeHtml(data.industry || "")}</div></div>
    <div class="kv"><div class="k">阶段</div><div class="v">${escapeHtml(data.stage || "")}</div></div>
    <div class="kv"><div class="k">电话</div><div class="v">${escapeHtml(data.phone || "")}</div></div>
    <div class="kv"><div class="k">负责人</div><div class="v">${escapeHtml(data.owner_sales_name || "")}</div></div>
  `;
}

function renderTimeline() {
  const box = $("timeline");
  box.innerHTML = "";
  $("historyCount").textContent = `${state.followups.length} 条`;

  if (state.followups.length === 0) {
    const empty = document.createElement("div");
    empty.className = "muted";
    empty.textContent = "暂无跟进记录。填写表单并保存以追加新事件。";
    box.appendChild(empty);
    return;
  }

  state.followups.forEach((f) => {
    const card = document.createElement("div");
    card.className = "event-card";
    card.innerHTML = `
      <div class="event-top">
        <div>
          <div class="event-type">${escapeHtml(f.type_label || f.type || "")}</div>
          <div class="event-meta">发生时间：${escapeHtml(formatLocalDateTime(f.occurred_at))}</div>
        </div>
        <div class="event-meta">
          ${f.sales_name ? `销售：${escapeHtml(f.sales_name)}` : ""}
        </div>
      </div>
      ${f.summary ? `<div class="event-summary">${escapeHtml(f.summary)}</div>` : ""}
      <div class="event-content">${escapeHtml(f.content || "")}</div>
      ${
        f.next_followup_at
          ? `<div class="event-next">下次跟进：${escapeHtml(formatLocalDateTime(f.next_followup_at))}</div>`
          : ""
      }
    `;
    box.appendChild(card);
  });
}

async function loadFollowups(customerId) {
  const data = await apiGet(`/api/customers/${customerId}/followups`);
  state.followups = data.followups || [];
  renderTimeline();
}

async function selectCustomer(customerId) {
  state.selectedCustomerId = customerId;
  renderCustomerList();
  try {
    await loadCustomerDetail(customerId);
    await loadFollowups(customerId);
    setError("");
  } catch (e) {
    setError(e.message || "加载失败");
  }
}

async function refreshAll() {
  const prev = state.selectedCustomerId;
  await Promise.all([loadCustomers(), loadSales()]);
  renderCustomerList();
  if (prev) {
    const stillExists = state.customers.some((c) => c.id === prev);
    if (stillExists) await selectCustomer(prev);
    else if (state.customers[0]) await selectCustomer(state.customers[0].id);
  } else if (state.customers[0]) {
    await selectCustomer(state.customers[0].id);
  }
}

async function loadKpiPreview() {
  const windowDays = $("kpiWindowDays").value || "7";
  const data = await apiGet(`/api/kpi/summary?window_days=${encodeURIComponent(windowDays)}`);
  const box = $("kpiBox");
  const rows = (data.by_sales || []).map((s) => {
    return `<tr>
      <td>${escapeHtml(s.sales_name || s.sales_id || "")}</td>
      <td>${s.total_events ?? 0}</td>
      <td>${s.phone_calls ?? 0}</td>
      <td>${s.online_meetings ?? 0}</td>
      <td>${s.visits ?? 0}</td>
      <td>${s.distinct_customers ?? 0}</td>
      <td>${s.last_event_at ? escapeHtml(formatLocalDateTime(s.last_event_at)) : ""}</td>
      <td>${s.next_followups_due ?? 0}</td>
    </tr>`;
  });

  box.innerHTML = `
    <table>
      <thead>
        <tr>
          <th>销售</th>
          <th>总事件数</th>
          <th>电话</th>
          <th>线上会议</th>
          <th>上门拜访</th>
          <th>覆盖客户数</th>
          <th>最近一次</th>
          <th>窗口内“下次跟进”数量</th>
        </tr>
      </thead>
      <tbody>
        ${rows.join("")}
      </tbody>
    </table>
  `;
}

async function init() {
  initDefaultDatetime();

  $("refreshBtn").addEventListener("click", async () => {
    try {
      await refreshAll();
    } catch (e) {
      setError(e.message || "刷新失败");
    }
  });

  $("customerSearch").addEventListener("input", () => renderCustomerList());

  $("kpiRefreshBtn").addEventListener("click", async () => {
    try {
      await loadKpiPreview();
    } catch (e) {
      alert(e.message || "KPI 加载失败");
    }
  });

  $("followupForm").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    setError("");
    if (!state.selectedCustomerId) {
      setError("请先选择一个客户。");
      return;
    }

    const payload = {
      type: $("followupType").value,
      occurred_at: $("occurredAt").value,
      sales_id: $("salesId").value,
      summary: ($("summary").value || "").trim(),
      content: ($("content").value || "").trim(),
      next_followup_at: ($("nextFollowupAt").value || "").trim(),
    };

    try {
      const res = await apiPost(`/api/customers/${state.selectedCustomerId}/followups`, payload);
      if (!res.ok) {
        setError("保存失败，请重试。");
        return;
      }
      $("content").value = "";
      $("summary").value = "";
      // Keep happenedAt & nextFollowupAt so the user can quickly record multiple events.
      await loadFollowups(state.selectedCustomerId);
    } catch (e) {
      setError(e.message || "保存失败");
    }
  });

  try {
    await Promise.all([loadCustomers(), loadSales()]);
    renderCustomerList();
    if (state.customers[0]) {
      await selectCustomer(state.customers[0].id);
    }
    await loadKpiPreview();
  } catch (e) {
    setError(e.message || "初始化失败");
  }
}

init();

