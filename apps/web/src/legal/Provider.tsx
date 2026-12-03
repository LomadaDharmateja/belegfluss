import type { Impressum } from "./impressum";

/** The provider's name, postal address and email, as configured at runtime (impressum.ts). */
export function Provider({
  impressum,
  emailLabel,
  missing,
}: {
  impressum: Impressum;
  emailLabel: string;
  missing: string;
}) {
  if (!impressum.configured) {
    return (
      <p role="status" className="rounded-md bg-amber-50 p-3 text-sm text-amber-900">
        {missing}
      </p>
    );
  }
  return (
    <address className="not-italic">
      {impressum.name}
      {impressum.address.map((line) => (
        <span key={line}>
          <br />
          {line}
        </span>
      ))}
      <br />
      {emailLabel}: <a href={`mailto:${impressum.email}`}>{impressum.email}</a>
    </address>
  );
}
