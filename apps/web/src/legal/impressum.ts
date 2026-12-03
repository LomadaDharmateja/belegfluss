/**
 * The provider's details for the Impressum (§ 5 DDG), read on the server at runtime, like the
 * sign-in config. They come from GitHub environment secrets through Terraform into the web app's
 * settings, so they are never in git (ADR-0027). The address is one line with "|" between lines.
 */
export type Impressum = {
  configured: boolean;
  name: string;
  address: string[];
  email: string;
};

export function readImpressum(env: Record<string, string | undefined> = process.env): Impressum {
  const name = (env.IMPRESSUM_NAME ?? "").trim();
  const address = (env.IMPRESSUM_ADDRESS ?? "")
    .split("|")
    .map((line) => line.trim())
    .filter(Boolean);
  const email = (env.IMPRESSUM_EMAIL ?? "").trim();
  return { configured: Boolean(name && address.length > 0 && email), name, address, email };
}
