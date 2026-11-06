import { QueryClient } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { refreshWorkspaceAuth } from "@/lib/workspace-auth";

describe("workspace authentication cache boundary", () => {
  it.each(["SIGNED_IN", "SIGNED_OUT"] as const)("removes private cached records on %s", (event) => {
    const client = new QueryClient();
    client.setQueryData(["clinics", "synthetic-user-A"], [{ id: "synthetic-clinic-A" }]);
    client.setQueryData(["import", "synthetic-clinic-A", "synthetic-import"], { source_text: "SYNTHETIC PRIVATE RECORD" });
    const invalidate = vi.fn();
    refreshWorkspaceAuth(event, client, invalidate);
    expect(client.getQueryCache().getAll()).toHaveLength(0);
    expect(invalidate).toHaveBeenCalledOnce();
  });
  it("preserves data on token refresh and invalidates updated user details", () => {
    const client = new QueryClient();
    const key = ["profile", "synthetic-user"];
    client.setQueryData(key, { display_name: "Synthetic" });
    const invalidate = vi.fn();
    refreshWorkspaceAuth("TOKEN_REFRESHED", client, invalidate);
    expect(client.getQueryData(key)).toEqual({ display_name: "Synthetic" });
    expect(invalidate).not.toHaveBeenCalled();
    refreshWorkspaceAuth("USER_UPDATED", client, invalidate);
    expect(client.getQueryState(key)?.isInvalidated).toBe(true);
    expect(invalidate).toHaveBeenCalledOnce();
  });
});
