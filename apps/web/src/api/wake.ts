/**
 * Wakes the API if it is scaled to zero (a cold start takes about 30 s on Container Apps, M10).
 * It asks /health and doesn't wait for the answer, so nothing else waits either; a failure is
 * ignored (locally the server can't reach the browser's API address, and that's fine).
 */
export function wakeApi(apiBaseUrl: string, fetchImpl: typeof fetch = fetch): void {
  fetchImpl(`${apiBaseUrl}/health`, { cache: "no-store" }).catch(() => undefined);
}
