import { type RefObject, useEffect, useLayoutEffect, useRef, useState } from "react";

/** True when the user asked for less motion, or the browser can't tell us (tests, SSR). */
export function prefersReducedMotion(): boolean {
  if (import.meta.env.MODE === "test") return true;
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") return true;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

const easeOutCubic = (t: number) => 1 - (1 - t) ** 3;

/**
 * A number that glides from its previous value to the new one, e.g. a protein total
 * counting up when a card appears or a serving changes. Jumps straight to the value when
 * motion is reduced.
 */
export function useCountUp(value: number, duration = 700): number {
  const [shown, setShown] = useState(() => (prefersReducedMotion() ? value : 0));
  const from = useRef(shown);

  useEffect(() => {
    if (prefersReducedMotion()) {
      setShown(value);
      return;
    }
    const start = performance.now();
    const origin = from.current;
    let frame = requestAnimationFrame(function step(now) {
      const t = Math.min(1, (now - start) / duration);
      const next = origin + (value - origin) * easeOutCubic(t);
      from.current = next;
      setShown(next);
      if (t < 1) frame = requestAnimationFrame(step);
    });
    return () => cancelAnimationFrame(frame);
  }, [value, duration]);

  return shown;
}

/**
 * Moves a highlight pill under the active item of a tab bar or segmented control. The
 * container gets --ind-x and --ind-w, which the CSS animates.
 */
export function useIndicator<T extends HTMLElement>(
  activeSelector: string,
  deps: unknown[],
): RefObject<T | null> {
  const ref = useRef<T>(null);

  useLayoutEffect(() => {
    const container = ref.current;
    if (!container) return;
    const place = () => {
      const active = container.querySelector<HTMLElement>(activeSelector);
      container.style.setProperty("--ind-x", `${active?.offsetLeft ?? 0}px`);
      container.style.setProperty("--ind-w", `${active?.offsetWidth ?? 0}px`);
      container.style.setProperty("--ind-y", `${active?.offsetTop ?? 0}px`);
      container.style.setProperty("--ind-h", `${active?.offsetHeight ?? 0}px`);
      container.dataset.ready = active ? "true" : "false";
    };
    place();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(place);
    observer.observe(container);
    return () => observer.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return ref;
}
