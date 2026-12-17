import { useLayoutEffect, useRef, useState, type RefObject } from "react";
import { useLocation } from "react-router-dom";

interface AnimatedNavIndicatorProps {
  navRef: RefObject<HTMLElement | null>;
  layoutKey?: string | number | boolean;
}

interface IndicatorRect {
  top: number;
  height: number;
  visible: boolean;
  animated: boolean;
}

export function AnimatedNavIndicator({ navRef, layoutKey }: AnimatedNavIndicatorProps) {
  const { pathname } = useLocation();
  const hasMountedRef = useRef(false);
  const lastLayoutKeyRef = useRef(layoutKey);
  const [rect, setRect] = useState<IndicatorRect>({
    top: 0,
    height: 0,
    visible: false,
    animated: false,
  });

  useLayoutEffect(() => {
    const navEl = navRef.current;
    if (!navEl) return;

    const layoutChanged = lastLayoutKeyRef.current !== layoutKey;
    lastLayoutKeyRef.current = layoutKey;

    const measure = (allowAnimation: boolean) => {
      const activeEl = navEl.querySelector<HTMLElement>('[aria-current="page"]');
      if (!activeEl) {
        setRect((prev) => (prev.visible ? { ...prev, visible: false } : prev));
        return;
      }
      const navBox = navEl.getBoundingClientRect();
      const itemBox = activeEl.getBoundingClientRect();
      const top = itemBox.top - navBox.top;
      const height = itemBox.height;
      setRect({
        top,
        height,
        visible: height > 0,
        animated: allowAnimation,
      });
    };

    // No flight animation on initial mount or layout collapse/open; animate on route transitions
    const shouldAnimate = hasMountedRef.current && !layoutChanged;
    measure(shouldAnimate);
    hasMountedRef.current = true;

    const onResize = () => measure(false);
    window.addEventListener("resize", onResize);
    let ro: ResizeObserver | null = null;
    if (typeof ResizeObserver !== "undefined") {
      ro = new ResizeObserver(() => measure(false));
      ro.observe(navEl);
    }
    return () => {
      window.removeEventListener("resize", onResize);
      ro?.disconnect();
    };
  }, [navRef, pathname, layoutKey]);

  if (!rect.visible) return null;

  return (
    <div
      aria-hidden="true"
      className="tactile-selected pointer-events-none absolute inset-x-0 top-0 z-0 rounded-[var(--radius-md)]"
      style={{
        height: `${rect.height}px`,
        transform: `translate3d(0, ${rect.top}px, 0)`,
        transition: rect.animated
          ? "transform 260ms var(--motion-ease-spring), height 200ms var(--motion-ease-standard)"
          : "none",
      }}
    />
  );
}
