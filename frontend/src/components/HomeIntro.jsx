import { useLayoutEffect, useState } from "react";
import { createPortal } from "react-dom";
import { motion, useReducedMotion } from "motion/react";
import "../styles/home.css";

function HomePattern() {
  return <svg className="home-pattern" viewBox="0 0 1440 800" preserveAspectRatio="xMidYMid slice"
    aria-hidden="true" focusable="false">
    <defs>
      <clipPath id="home-pattern-frame"><path d="M180 36H1260V570H180Z" /></clipPath>
    </defs>
    <g clipPath="url(#home-pattern-frame)">
      <path d="M230 400C315 126 599 5 881 58C1092 98 1236 246 1276 434L1128 489C1076 276 913 157 727 164C557 171 420 268 363 450Z" fill="#101010" />
      <path d="M300 408C371 190 588 77 805 93C1027 110 1196 256 1235 434L1202 447C1156 264 995 141 801 125C596 108 403 219 337 420Z" fill="var(--crimson)" opacity="0.22" />
      <path d="M384 429C435 238 629 140 813 153C1014 167 1152 301 1186 453L1153 464C1115 306 976 194 810 181C641 169 462 256 414 438Z" fill="var(--crimson)" opacity="0.42" />
      <path d="M476 454C517 300 665 219 810 229C955 238 1074 331 1110 474L1081 485C1043 349 933 265 806 256C674 246 543 325 505 465Z" fill="var(--crimson)" opacity="0.2" />
      <path d="M818 58L1044 96L1170 212L1033 178L930 108Z" fill="var(--crimson)" opacity="0.72" />
      <path d="M285 386L433 301L373 427L251 484Z" fill="var(--crimson)" opacity="0.5" />
      <path d="M229 489L389 416L525 456L391 515L241 532Z" fill="#141414" />
      <path d="M423 457L557 392L676 419L548 481Z" fill="var(--crimson)" opacity="0.3" />
      <path d="M1070 182L1210 247L1282 360L1176 319Z" fill="#141414" />
      <path d="M1008 169L1154 227L1222 323L1143 289Z" fill="var(--crimson)" opacity="0.56" />
      <path d="M355 311C464 147 676 91 851 119M873 120C1026 137 1142 242 1182 363M268 487L391 431L507 462M1034 182L1150 229L1215 316" fill="none" stroke="var(--crimson)" strokeWidth="2" opacity="0.65" />
      <path d="M364 307C477 151 671 99 845 124M927 144C1043 181 1122 261 1160 355M275 490L391 438L492 465" fill="none" stroke="var(--silver)" strokeWidth="1" opacity="0.13" />
      <path d="M306 320C503 253 666 251 831 268C987 284 1105 310 1212 341L1181 389C1053 347 927 324 808 315C637 302 485 314 332 372Z" fill="#0d0d0d" opacity="0.86" />
    </g>
  </svg>;
}

// The shared shell supplies the existing account actions. Place them beside
// the home page's user label without changing the shared top bar.
export default function HomeIntro({ actions }) {
  const [target, setTarget] = useState(null);
  useLayoutEffect(() => {
    setTarget(document.querySelector(".home-shell .topbar-right"));
  }, []);
  return target ? createPortal(<div className="home-intro-actions">{actions}</div>, target) : null;
}

export function HomeIntroContent() {
  const reduce = useReducedMotion();
  const lines = ["Automatic block planning", "for train operations"];
  return <>
    <HomePattern />
    <div className="home-intro-story">
      <h1 aria-label="Automatic block planning for train operations.">
        {lines.map((line, index) => <span className="home-line-mask" aria-hidden="true" key={line}>
          <motion.span initial={reduce ? false : { y: "100%" }} animate={{ y: 0 }}
            transition={{ duration: reduce ? 0 : 0.9, delay: reduce ? 0 : index * 0.09, ease: [0.16, 1, 0.3, 1] }}>
            {line}
          </motion.span>
          {index === lines.length - 1 && <motion.span className="home-period" initial={reduce ? false : { y: "100%" }} animate={{ y: 0 }}
            transition={{ duration: reduce ? 0 : 0.9, delay: reduce ? 0 : 0.18, ease: [0.16, 1, 0.3, 1] }}>.</motion.span>}
        </span>)}
      </h1>
    </div>
    <footer className="home-intro-footer">An AI-powered railway maintenance block planning system built on simulated Jharkhand railway data. It helps optimize maintenance schedules while considering train traffic, section health, and resource availability. An interactive dashboard provides operational insights, risk alerts, and intelligent planning recommendations.</footer>
  </>;
}
