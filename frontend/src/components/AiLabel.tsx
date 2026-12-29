/**
 * "AI-written" label shown on every block of AI-written text (spec 4 FR-325).
 */

/**
 * A small grey tag saying the text next to it was written by AI.
 * @returns The label.
 */
export default function AiLabel() {
  return (
    <span
      aria-label="This text was written by AI"
      style={{
        background: "#ede9fe",
        color: "#4c1d95",
        borderRadius: 4,
        padding: "0 6px",
        fontSize: 12,
        fontWeight: 600,
        marginLeft: 6,
      }}
    >
      AI-written
    </span>
  );
}
