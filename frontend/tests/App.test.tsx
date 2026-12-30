/**
 * App shell: the Dashboard is the page the app opens on (spec 1 FR-019a).
 */
import { render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../src/App";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("App shell", () => {
  it("opens on the Dashboard", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise<Response>(() => {})));
    render(<App />);
    const nav = screen.getByRole("navigation", { name: "Main" });
    expect(within(nav).getByRole("button", { name: "Dashboard" })).toHaveAttribute("aria-current", "page");
    expect(within(nav).getByRole("button", { name: "Upload data" })).not.toHaveAttribute("aria-current");
  });
});
