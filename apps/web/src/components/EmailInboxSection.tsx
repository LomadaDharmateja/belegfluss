"use client";

import { AuthenticatedTemplate } from "@azure/msal-react";
import { useCallback, useEffect, useState } from "react";
import {
  fetchInbound,
  fetchOrganisation,
  issueInboundAddress,
  turnOffInbound,
  type InboundStatusOut,
} from "@/api/client";
import { useAuthConfig, useAuthReady } from "@/auth/AuthProvider";
import { useApiClient } from "@/auth/useApiClient";
import { EmailInbox } from "./EmailInbox";

function Loaded() {
  const api = useApiClient();
  const [orgId, setOrgId] = useState<string | null>(null);
  const [status, setStatus] = useState<InboundStatusOut | null>(null);

  const reload = useCallback(
    async (id: string) => {
      const result = await fetchInbound(api, id);
      if (result.ok) setStatus(result.status);
    },
    [api],
  );

  useEffect(() => {
    let active = true;
    void fetchOrganisation(api).then(async (org) => {
      if (!active || org.kind !== "org") return;
      setOrgId(org.orgId);
      await reload(org.orgId);
    });
    return () => {
      active = false;
    };
  }, [api, reload]);

  // Not set up on this server yet (no mail domain): show nothing rather than a dead feature.
  if (!orgId || !status || !status.available) return null;
  return (
    <EmailInbox
      status={status}
      onIssue={() => issueInboundAddress(api, orgId)}
      onTurnOff={() => turnOffInbound(api, orgId)}
      onReload={() => reload(orgId)}
    />
  );
}

/** "Email inbox" for the signed-in user's organisation; nothing when signed out. */
export function EmailInboxSection() {
  const { configured } = useAuthConfig();
  const ready = useAuthReady();
  if (!configured || !ready) return null;
  return (
    <AuthenticatedTemplate>
      <Loaded />
    </AuthenticatedTemplate>
  );
}
