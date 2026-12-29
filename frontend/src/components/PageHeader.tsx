/**
 * Page title row: the page heading on the left and page-wide controls (such as the version
 * switch) on the right.
 */
import type { ReactNode } from "react";

/** Props for the page header. */
interface PageHeaderProps {
  /** The page title. */
  title: string;
  /** Controls shown at the right of the title. */
  children?: ReactNode;
}

/**
 * Heading plus right-aligned controls on one row; wraps under the title on narrow screens.
 * @param props - Title and controls.
 * @returns The header row.
 */
export default function PageHeader({ title, children }: PageHeaderProps) {
  return (
    <div className="page-header">
      <h2>{title}</h2>
      {children}
    </div>
  );
}
