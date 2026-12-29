/**
 * Tests for the AI-written label (spec 4 T003; FR-325).
 */
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import AiLabel from "../src/components/AiLabel";

describe("AiLabel", () => {
  it("marks content as AI-written", () => {
    render(<AiLabel />);
    expect(screen.getByText("AI-written")).toBeInTheDocument();
    expect(screen.getByLabelText(/written by AI/i)).toBeInTheDocument();
  });
});
