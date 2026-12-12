/**
 * Runs once when a web server instance starts (Next.js instrumentation). A cold web start means a
 * visitor is waiting, and the API is probably scaled to zero too: waking it now lets both cold
 * starts overlap instead of following each other. `register` must finish before the server takes
 * requests, so it doesn't wait for the API (https://nextjs.org/docs/app/guides/instrumentation).
 */
export async function register() {
  if (process.env.NEXT_RUNTIME !== "nodejs") return;
  const { readAuthConfig } = await import("./auth/config");
  const { wakeApi } = await import("./api/wake");
  wakeApi(readAuthConfig().apiBaseUrl);
}
