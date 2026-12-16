import { Fragment, type ReactNode } from "react";

/** Render a chat answer: **text** becomes bold, a lone "* " list marker becomes "• ".
 *  Everything stays plain text (no HTML), so an answer cannot inject markup. */
export function chatText(text: string): ReactNode {
  const lines = text.replace(/^\s*[*-]\s+/gm, "• ").split(/(\*\*[^*\n]+?\*\*)/g);
  return lines.map((part, i) =>
    part.length > 4 && part.startsWith("**") && part.endsWith("**")
      ? <strong key={i}>{part.slice(2, -2)}</strong>
      : <Fragment key={i}>{part.replace(/\*\*/g, "")}</Fragment>,
  );
}
