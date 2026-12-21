import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api } from "../api/client";

export function planUrl(id) {
  return `/optimize?${new URLSearchParams({ plan: id })}`;
}

export default function useRecentPlans({ booting, authVersion }) {
  const [params, setParams] = useSearchParams();
  const id = params.get("plan");
  const [list, setList] = useState({ items: [], loading: true, error: "" });
  const [detail, setDetail] = useState({ id: null, plan: null, loading: false, error: "" });
  const [notice, setNotice] = useState("");
  const [listRetry, retryList] = useState(0);
  const [detailRetry, retryDetail] = useState(0);
  const fresh = useRef(null);
  const inserted = useRef([]);

  function setId(next, replace = false) {
    setParams((current) => {
      const updated = new URLSearchParams(current);
      if (next) updated.set("plan", next); else updated.delete("plan");
      return updated;
    }, { replace });
  }

  useEffect(() => {
    if (booting) return;
    let cancelled = false;
    setList((s) => ({ ...s, loading: true, error: "" }));
    api("/plans", { params: { skip: 0, limit: 20 } }).then((items) => {
      if (!Array.isArray(items)) throw new Error("Unexpected saved plans response.");
      if (!cancelled) {
        inserted.current = inserted.current.filter((p) => !items.some((item) => item.plan_id === p.plan_id));
        setList({ items: [...inserted.current, ...items].slice(0, 20), loading: false, error: "" });
      }
    }).catch((e) => { if (!cancelled) setList({ items: [], loading: false, error: e.message }); });
    return () => { cancelled = true; };
  }, [booting, authVersion, listRetry]);

  useEffect(() => {
    if (!booting && !id && !list.loading && list.items.length) setId(list.items[0].plan_id, true);
  }, [booting, id, list]);

  useEffect(() => {
    if (booting || !id) return;
    if (fresh.current?.plan_id === id) {
      setDetail({ id, plan: fresh.current, loading: false, error: "" });
      fresh.current = null;
      return;
    }
    let cancelled = false;
    setDetail({ id, plan: null, loading: true, error: "" });
    api(`/plans/${encodeURIComponent(id)}`).then((plan) => {
      if (!cancelled) setDetail({ id, plan, loading: false, error: "" });
    }).catch((e) => {
      if (!cancelled) setDetail({ id, plan: null, loading: false, error: e.message, missing: e.status === 404 });
    });
    return () => { cancelled = true; };
  }, [booting, authVersion, id, detailRetry]);

  useEffect(() => {
    if (detail.id !== id || !detail.missing || list.loading) return;
    setNotice(`Plan ${id} was not found.${list.items.length ? " Showing the latest saved plan instead." : ""}`);
    setList((s) => ({ ...s, items: s.items.filter((p) => p.plan_id !== id) }));
    setId(list.items.find((p) => p.plan_id !== id)?.plan_id || null, true);
    setDetail({ id: null, plan: null, loading: false, error: "" });
  }, [detail, id, list]);

  function select(next) {
    setNotice("");
    setId(next);
  }

  function addPlan(plan) {
    fresh.current = plan;
    inserted.current = [plan, ...inserted.current.filter((p) => p.plan_id !== plan.plan_id)];
    setNotice("");
    setDetail({ id: plan.plan_id, plan, loading: false, error: "" });
    setList((s) => ({ ...s, items: [plan, ...s.items.filter((p) => p.plan_id !== plan.plan_id)].slice(0, 20) }));
    setId(plan.plan_id);
    retryList((n) => n + 1);
  }

  return { id, list, detail: detail.id === id ? detail : { plan: null, loading: !!id, error: "" }, notice,
    select, addPlan, retryList: () => retryList((n) => n + 1), retryDetail: () => retryDetail((n) => n + 1) };
}
