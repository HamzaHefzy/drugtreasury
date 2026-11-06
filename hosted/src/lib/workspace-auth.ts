import type { AuthChangeEvent } from "@supabase/supabase-js";
import type { QueryClient } from "@tanstack/react-query";

/** A new sign-in can replace the principal without an intervening sign-out. */
export function refreshWorkspaceAuth(event: AuthChangeEvent, client: QueryClient, invalidateRoutes: () => unknown) {
  if (event !== "SIGNED_IN" && event !== "SIGNED_OUT" && event !== "USER_UPDATED") return;
  if (event === "SIGNED_IN" || event === "SIGNED_OUT") client.clear();
  else void client.invalidateQueries();
  invalidateRoutes();
}
