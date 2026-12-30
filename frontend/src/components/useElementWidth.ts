/**
 * Width of an element, kept up to date as the page resizes, so charts can fill their column.
 */
import { useLayoutEffect, useRef, useState, type RefObject } from "react";

/**
 * Measure an element's width with a ResizeObserver.
 *
 * Where the browser can't measure (tests run in jsdom, which has no layout), the fallback width
 * is used, so charts still render at a fixed size.
 * @param fallback - Width in pixels used until (or unless) the element can be measured.
 * @returns A ref to put on the element, and its current width in pixels.
 */
export default function useElementWidth<T extends HTMLElement>(fallback: number): [RefObject<T | null>, number] {
  const ref = useRef<T | null>(null);
  const [width, setWidth] = useState(fallback);

  useLayoutEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === "undefined") return undefined;
    const update = () => {
      const measured = Math.floor(element.clientWidth);
      if (measured > 0) setWidth(measured);
    };
    update();
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  return [ref, width];
}
