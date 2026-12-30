/**
 * Tests for useElementWidth: charts take their column's width in the browser and fall back to a
 * fixed width where nothing can be measured.
 */
import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import useElementWidth from "../src/components/useElementWidth";

/**
 * Shows the measured width.
 * @returns A box with its width as text.
 */
function Probe() {
  const [ref, width] = useElementWidth<HTMLDivElement>(640);
  return <div ref={ref} data-testid="box">{width}</div>;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("useElementWidth", () => {
  it("uses the fallback width when the element has no measured width", () => {
    render(<Probe />);
    expect(screen.getByTestId("box")).toHaveTextContent("640");
  });

  it("uses the fallback width when the browser has no ResizeObserver", () => {
    vi.stubGlobal("ResizeObserver", undefined);
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockReturnValue(500);
    render(<Probe />);
    expect(screen.getByTestId("box")).toHaveTextContent("640");
  });

  it("follows the element's width as it resizes, and stops watching on unmount", () => {
    let width = 512.6;
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(() => width);
    let notify: () => void = () => {};
    const disconnect = vi.fn();
    vi.stubGlobal("ResizeObserver", class {
      constructor(callback: () => void) { notify = callback; }
      observe() {}
      disconnect() { disconnect(); }
    });
    const { unmount } = render(<Probe />);
    expect(screen.getByTestId("box")).toHaveTextContent("512");
    width = 300;
    act(() => notify());
    expect(screen.getByTestId("box")).toHaveTextContent("300");
    unmount();
    expect(disconnect).toHaveBeenCalled();
  });
});
