import type { ReactNode } from "react";

/** The frame of a legal page: title, date of the text, and readable spacing for the sections. */
export function LegalPage({
  title,
  dated,
  note,
  children,
}: {
  title: string;
  dated?: string;
  note?: string;
  children: ReactNode;
}) {
  return (
    <article className="max-w-3xl space-y-4 text-slate-700 [&_a]:text-emerald-800 [&_a]:underline [&_h2]:mt-8 [&_h2]:text-lg [&_h2]:font-semibold [&_h2]:text-slate-900 [&_h3]:mt-4 [&_h3]:font-medium [&_h3]:text-slate-900 [&_li]:ml-5 [&_li]:list-disc">
      <h1 className="text-2xl font-semibold text-slate-900">{title}</h1>
      {dated && <p className="text-sm text-slate-500">{dated}</p>}
      {note && <p className="rounded-md bg-slate-100 p-3 text-sm">{note}</p>}
      {children}
    </article>
  );
}
