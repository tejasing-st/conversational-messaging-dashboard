/**
 * Tests for the confidence badge (spec 3 T028; FR-225 to FR-227).
 */
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import ConfidenceBadge, { CONFIDENCE_EXPLANATION } from "../src/components/ConfidenceBadge";

describe("ConfidenceBadge", () => {
  it("shows the level and its reason from the response", () => {
    render(
      <ConfidenceBadge
        confidence={{ level: "Low", reason: "Low: based on 22 calls", calls: 22, missing_outcome: 0 }}
      />,
    );
    const badge = screen.getByText("Low");
    expect(badge).toHaveAttribute("title", "Low: based on 22 calls");
    expect(screen.getByLabelText("Confidence Low: based on 22 calls")).toBeInTheDocument();
  });

  it("shows the reason as text when detailed", () => {
    render(
      <ConfidenceBadge
        detailed
        confidence={{ level: "High", reason: "High: based on 183 calls", calls: 183, missing_outcome: 2 }}
      />,
    );
    expect(screen.getByText("High: based on 183 calls")).toBeInTheDocument();
  });

  it("renders nothing when confidence is absent", () => {
    const { container } = render(<ConfidenceBadge confidence={null} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("explains the levels in one line", () => {
    expect(CONFIDENCE_EXPLANATION).toMatch(/High.*100.*10%.*Low.*30.*25%/);
  });
});
