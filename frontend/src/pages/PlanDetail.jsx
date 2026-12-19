import { Link, useParams } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { canPlan } from "../auth/roles";
import PlanView from "../components/PlanView";
import ReplanPanel from "../components/ReplanPanel";
import { useApi } from "../hooks/useApi";

export default function PlanDetail() {
  const { planId } = useParams();
  const { user } = useAuth();
  const { data: plan, error, loading } = useApi(`/plans/${encodeURIComponent(planId)}`);

  return (
    <>
      <p><Link to="/plans">← All saved plans</Link></p>
      <h1>Plan {planId}</h1>
      {error && <p className="message message-error" role="alert">{error}</p>}
      {!plan && loading && <p role="status">Loading plan…</p>}
      {plan && plan.plan_id === planId && (
        <>
          <PlanView key={`view-${plan.plan_id}`} plan={plan} />
          {canPlan(user) && plan.status === "Generated" && <ReplanPanel key={`replan-${plan.plan_id}`} plan={plan} />}
          {canPlan(user) && plan.status === "Superseded" && (
            <p className="message message-info">This plan was already replanned. Open the newest plan for this section to replan again.</p>
          )}
        </>
      )}
    </>
  );
}
