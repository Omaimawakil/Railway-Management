import { useEffect, useState } from "react";
import { Collapsible } from "@animate-ui/react/primitives/base-ui/collapsible";
import useEmblaCarousel, { CarouselCounter, CarouselDots } from "@animate-ui/react/primitives/carousel";
import { motion, useReducedMotion } from "motion/react";

const soft = { duration: 0.35, ease: [0.16, 1, 0.3, 1] };

export function CollapsiblePanel({ title, action, children }) {
  const [open, setOpen] = useState(title === "Critical alerts");
  const reduce = useReducedMotion();
  return <section className="panel panel-wide dashboard-collapse" aria-label={title}>
    <Collapsible.Root open={open} onOpenChange={setOpen}>
      <div className="section-head">
        <h2>{title}</h2>
        {action}
        <Collapsible.Trigger className="collapse-trigger" aria-label={`Toggle ${title.toLowerCase()}`}>
          <motion.svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
            aria-hidden="true" animate={{ rotate: open ? 180 : 0 }} transition={reduce ? { duration: 0 } : soft}>
            <path d="m6 9 6 6 6-6" />
          </motion.svg>
        </Collapsible.Trigger>
      </div>
      <Collapsible.Panel className="dashboard-collapse-panel" transition={soft}>
        {children}
      </Collapsible.Panel>
    </Collapsible.Root>
  </section>;
}

export function PlanCarousel({ options, recommended, renderCard }) {
  const reduce = useReducedMotion();
  const [viewport, api] = useEmblaCarousel({
    align: "start", containScroll: "trimSnaps", loop: false,
    startIndex: Math.max(0, options.findIndex((p) => p.label === recommended)),
  });
  const [edges, setEdges] = useState({ prev: false, next: options.length > 1 });
  useEffect(() => {
    if (!api) return;
    const update = () => setEdges({ prev: api.canScrollPrev(), next: api.canScrollNext() });
    update();
    api.on("select", update).on("reInit", update);
    return () => { api.off("select", update).off("reInit", update); };
  }, [api]);
  if (!options.length) return <p className="muted">No plan options returned.</p>;
  return <div className="dashboard-carousel" data-slot="carousel" data-slide-count={options.length}>
    <div className="plan-carousel-viewport" ref={viewport}>
      <div className="plan-carousel-track">
        {options.map((option) => <div key={option.label} className="plan-carousel-slide">{renderCard(option)}</div>)}
      </div>
    </div>
    <div className="carousel-controls" aria-label="Plan carousel controls">
      <button type="button" className="btn btn-quiet" aria-label="Previous plan" disabled={!edges.prev} onClick={() => api?.scrollPrev(!!reduce)}>‹</button>
      <CarouselDots className="carousel-dots" />
      <CarouselCounter className="carousel-counter" />
      <button type="button" className="btn btn-quiet" aria-label="Next plan" disabled={!edges.next} onClick={() => api?.scrollNext(!!reduce)}>›</button>
    </div>
  </div>;
}

export function PlanCard({ className, children, details }) {
  const [focused, setFocused] = useState(false);
  const [hovered, setHovered] = useState(false);
  const [touch, setTouch] = useState(() => window.matchMedia?.("(hover: none)").matches ?? true);
  const reduce = useReducedMotion();
  useEffect(() => {
    const media = window.matchMedia?.("(hover: none)");
    if (!media) return;
    const update = () => setTouch(media.matches);
    media.addEventListener?.("change", update);
    return () => media.removeEventListener?.("change", update);
  }, []);
  const reveal = focused || hovered || touch;
  return <motion.div className={className} onHoverStart={() => setHovered(true)} onHoverEnd={() => setHovered(false)}
    onFocusCapture={() => setFocused(true)} onBlurCapture={(e) => { if (!e.currentTarget.contains(e.relatedTarget)) setFocused(false); }}
    animate={{ y: reveal && !reduce ? -2 : 0 }} transition={{ duration: reduce ? 0 : 0.22 }}>
    {children}
    <motion.div className="plan-card-details" initial={false} animate={{ height: reveal ? "auto" : 0, opacity: reveal ? 1 : 0, y: reveal || reduce ? 0 : 2 }}
      transition={{ duration: reduce ? 0 : 0.22 }}>
      {details}
    </motion.div>
  </motion.div>;
}

const TASK_GROUPS = [
  ["tasks_considered", "Tasks considered", "Tasks considered during planning."],
  ["tasks_ready", "Tasks ready", "Tasks with the resources needed to start."],
  ["tasks_not_ready_or_excluded", "Tasks not ready or excluded", "Tasks left out because they were not ready or were excluded."],
  ["tasks_in_plan_a", "Tasks in plan A", "Tasks included in Plan A."],
];

export function TaskCountRows({ summary }) {
  const groups = TASK_GROUPS.filter(([key]) => typeof summary?.[key] === "number");
  if (!groups.length) return null;
  return <dl className="task-count-rows">
    {groups.map(([key, name, description]) => <div key={key}>
      <dt>{name} <strong>{summary[key]}</strong></dt>
      <dd>{description}</dd>
    </div>)}
  </dl>;
}
