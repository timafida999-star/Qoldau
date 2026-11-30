export type AuthRedirectState = {
  from?: { pathname: string; search?: string };
  sessionExpired?: boolean;
};

const AUTH_PAGES = new Set(["/login", "/register"]);

/** Where to go after logging in or signing up: back to the page that asked for it. */
export function returnPath(state: unknown): string {
  const from = (state as AuthRedirectState | null)?.from;
  if (!from?.pathname || AUTH_PAGES.has(from.pathname)) return "/";
  return `${from.pathname}${from.search ?? ""}`;
}
