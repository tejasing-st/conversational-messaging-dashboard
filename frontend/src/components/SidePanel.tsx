/**
 * The panel that opens on the right of the screen, shared by "AI takeaways" and the answers on
 * "Ask a question", so both look and behave the same.
 *
 * While open it puts a class on the body so wide pages move left and the panel doesn't cover
 * them, and it closes on Escape. It can move focus to its close button when it opens; the Ask
 * page turns that off, so changing a dropdown doesn't pull focus away from the dropdown.
 */
import { useEffect, useRef, type ReactNode } from "react";

/** Class put on the body while a panel is open, so the page can make room for it. */
export const PANEL_OPEN_CLASS = "side-panel-open";

/** Props for the panel. */
interface SidePanelProps {
  /** Element id, for the opening button's aria-controls. */
  id: string;
  /** Accessible name of the panel, e.g. "AI takeaways panel". */
  label: string;
  /** Heading shown at the top. */
  title: ReactNode;
  /** Accessible name of the close button, e.g. "Close AI takeaways". */
  closeLabel: string;
  /** One line under the heading. */
  note?: ReactNode;
  /** Called on the close button or Escape. */
  onClose: () => void;
  /** Move focus to the close button when the panel opens (default true). */
  focusOnOpen?: boolean;
  /** The panel body. */
  children: ReactNode;
}

/**
 * The side panel: heading, close button, note and body.
 * @param props - Id, labels, heading, note, close handler, focus rule and body.
 * @returns The panel.
 */
export default function SidePanel({
  id, label, title, closeLabel, note, onClose, focusOnOpen = true, children,
}: SidePanelProps) {
  const closeRef = useRef<HTMLButtonElement>(null);
  const onCloseRef = useRef(onClose);
  onCloseRef.current = onClose;

  // Runs once per opening: make room for the panel, maybe move focus into it, close on Escape.
  // The close handler is read through a ref, so a new handler each render doesn't re-run this.
  useEffect(() => {
    document.body.classList.add(PANEL_OPEN_CLASS);
    if (focusOnOpen) closeRef.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onCloseRef.current();
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.classList.remove(PANEL_OPEN_CLASS);
      document.removeEventListener("keydown", onKey);
    };
  }, [focusOnOpen]);

  return (
    <aside id={id} className="side-panel" aria-label={label}>
      <div className="side-panel-head">
        <h3>{title}</h3>
        <button ref={closeRef} type="button" className="side-panel-close" aria-label={closeLabel} onClick={onClose}>
          ×
        </button>
      </div>
      {note && <p className="side-panel-note">{note}</p>}
      <div className="side-panel-body">{children}</div>
    </aside>
  );
}
