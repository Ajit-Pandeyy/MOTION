import { useEffect, useId, useRef, useState, type RefObject } from "react";
import { useLocation } from "react-router-dom";

interface AnimatedNavIndicatorProps {
  navRef: RefObject<HTMLElement | null>;
  layoutKey?: string | number | boolean;
}

interface IndicatorState {
  width: number;
  navHeight: number;
  top: number;
  height: number;
  visible: boolean;
}

function springEase(t: number): number {
  const inv = 1 - t;
  return 1 - inv * inv * inv * Math.cos(t * Math.PI * 1.15);
}

export function AnimatedNavIndicator({ navRef, layoutKey }: AnimatedNavIndicatorProps) {
  const uid = useId().replace(/:/g, "");
  const gradId = `nav-grad-${uid}`;
  const innerShadowId = `nav-inner-shadow-${uid}`;
  const clipId = `nav-clip-${uid}`;
  const { pathname } = useLocation();
  const prevPathRef = useRef<string | null>(null);
  const rafRef = useRef<number | null>(null);
  const currentRef = useRef({ top: 0, height: 0 });
  const [state, setState] = useState<IndicatorState>({
    width: 0,
    navHeight: 0,
    top: 0,
    height: 0,
    visible: false,
  });

  useEffect(() => {
    const navEl = navRef.current;
    if (!navEl) return;

    const pathChanged = prevPathRef.current !== null && prevPathRef.current !== pathname;
    prevPathRef.current = pathname;

    const measureAndUpdate = (allowAnimation: boolean) => {
      const activeEl = navEl.querySelector<HTMLElement>('[aria-current="page"]');
      const navBox = navEl.getBoundingClientRect();
      const width = Math.round(navBox.width);
      const navHeight = Math.round(navBox.height);

      if (!activeEl || width <= 12 || navHeight <= 0) {
        return;
      }

      const itemBox = activeEl.getBoundingClientRect();
      const targetTop = itemBox.top - navBox.top;
      const targetHeight = itemBox.height;
      if (targetHeight <= 0) return;

      const reducedMotion =
        typeof window !== "undefined" &&
        (window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches ?? false);

      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }

      if (!allowAnimation || reducedMotion || currentRef.current.height <= 0) {
        currentRef.current = { top: targetTop, height: targetHeight };
        setState({
          width,
          navHeight,
          top: targetTop,
          height: targetHeight,
          visible: true,
        });
        return;
      }

      const startTop = currentRef.current.top;
      const startHeight = currentRef.current.height;
      const startTime = performance.now();
      const duration = 270;

      const tick = (now: number) => {
        const elapsed = Math.min(1, (now - startTime) / duration);
        const eased = elapsed >= 1 ? 1 : springEase(elapsed);
        const nextTop = startTop + (targetTop - startTop) * eased;
        const nextHeight = startHeight + (targetHeight - startHeight) * eased;
        currentRef.current = { top: nextTop, height: nextHeight };
        setState({
          width,
          navHeight,
          top: nextTop,
          height: nextHeight,
          visible: true,
        });
        if (elapsed < 1) {
          rafRef.current = requestAnimationFrame(tick);
        } else {
          rafRef.current = null;
        }
      };

      rafRef.current = requestAnimationFrame(tick);
    };

    measureAndUpdate(pathChanged);
    const initRaf = requestAnimationFrame(() => measureAndUpdate(false));

    const onResize = () => measureAndUpdate(false);
    window.addEventListener("resize", onResize);

    let ro: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(() => measureAndUpdate(false));
      ro.observe(navEl);
    }

    let mo: MutationObserver | null = null;
    if (typeof MutationObserver !== "undefined") {
      mo = new MutationObserver(() => measureAndUpdate(false));
      mo.observe(navEl, { attributes: true, attributeFilter: ["aria-current"], subtree: true });
    }

    return () => {
      cancelAnimationFrame(initRaf);
      window.removeEventListener("resize", onResize);
      ro?.disconnect();
      mo?.disconnect();
      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
    };
  }, [navRef, pathname, layoutKey]);

  if (!state.visible || state.width <= 12 || state.navHeight <= 0) {
    return null;
  }

  const w = state.width;
  const h = state.navHeight;
  const xRail = 4;
  const xRight = w - 1;
  const y0 = Math.max(0, state.top);
  const y1 = Math.min(h, state.top + state.height);
  const fillet = Math.min(11, Math.max(4, y0));
  const bottomFillet = Math.min(11, Math.max(4, h - y1));
  const rc = Math.min(10, Math.floor((y1 - y0) / 2), Math.floor((xRight - xRail) / 3));

  const fillPath = [
    `M 0 0`,
    `L ${xRail} 0`,
    `L ${xRail} ${y0 - fillet}`,
    `C ${xRail} ${y0}, ${xRail} ${y0}, ${xRail + fillet} ${y0}`,
    `L ${xRight - rc} ${y0}`,
    `Q ${xRight} ${y0}, ${xRight} ${y0 + rc}`,
    `L ${xRight} ${y1 - rc}`,
    `Q ${xRight} ${y1}, ${xRight - rc} ${y1}`,
    `L ${xRail + bottomFillet} ${y1}`,
    `C ${xRail} ${y1}, ${xRail} ${y1}, ${xRail} ${y1 + bottomFillet}`,
    `L ${xRail} ${h}`,
    `L 0 ${h}`,
    `Z`,
  ].join(" ");

  const edgePath = [
    `M ${xRail} 0`,
    `L ${xRail} ${y0 - fillet}`,
    `C ${xRail} ${y0}, ${xRail} ${y0}, ${xRail + fillet} ${y0}`,
    `L ${xRight - rc} ${y0}`,
    `Q ${xRight} ${y0}, ${xRight} ${y0 + rc}`,
    `L ${xRight} ${y1 - rc}`,
    `Q ${xRight} ${y1}, ${xRight - rc} ${y1}`,
    `L ${xRail + bottomFillet} ${y1}`,
    `C ${xRail} ${y1}, ${xRail} ${y1}, ${xRail} ${y1 + bottomFillet}`,
    `L ${xRail} ${h}`,
  ].join(" ");

  return (
    <svg
      aria-hidden="true"
      data-sculpted-indicator="true"
      width={w}
      height={h}
      viewBox={`0 0 ${w} ${h}`}
      fill="none"
      className="pointer-events-none absolute inset-0 z-0 overflow-visible"
    >
      <defs>
        <linearGradient id={gradId} x1="0" y1={y0} x2="0" y2={y1} gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="var(--sidebar-contour-fill-top)" />
          <stop offset="100%" stopColor="var(--sidebar-contour-fill-bottom)" />
        </linearGradient>
        <clipPath id={clipId}>
          <path d={fillPath} />
        </clipPath>
        <filter id={innerShadowId} x="-10%" y="-10%" width="120%" height="120%">
          <feOffset dx="0" dy="2" />
          <feGaussianBlur stdDeviation="2.5" result="offset-blur" />
          <feComposite operator="out" in="SourceGraphic" in2="offset-blur" result="inverse" />
          <feFlood floodColor="var(--sidebar-contour-inner-shadow)" result="color" />
          <feComposite operator="in" in="color" in2="inverse" result="shadow" />
          <feComposite operator="over" in="shadow" in2="SourceGraphic" />
        </filter>
      </defs>

      {/* Recessed sculpted fill with contour-following inner shadow */}
      <path d={fillPath} fill={`url(#${gradId})`} filter={`url(#${innerShadowId})`} />

      {/* Subtle lower-edge inner highlight clipped to the recessed contour */}
      <g clipPath={`url(#${clipId})`}>
        <line
          x1={xRail + bottomFillet}
          y1={y1 - 0.75}
          x2={xRight - rc}
          y2={y1 - 0.75}
          stroke="var(--sidebar-contour-highlight)"
          strokeWidth="1.25"
        />
      </g>

      {/* Strengthened continuous 2px dimensional contour edge */}
      <path
        d={edgePath}
        stroke="var(--sidebar-contour-stroke)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
