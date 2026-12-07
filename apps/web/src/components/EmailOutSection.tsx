"use client";

import { AuthenticatedTemplate } from "@azure/msal-react";
import { useCallback, useEffect, useState } from "react";
import {
  fetchEmailStatus,
  fetchOrganisation,
  setEmailAddress,
  turnOffEmail,
  type EmailStatusOut,
} from "@/api/client";
import { useAuthConfig, useAuthReady } from "@/auth/AuthProvider";
import { useApiClient } from "@/auth/useApiClient";
import { EmailOut } from "./EmailOut";

function Loaded() {
  const api = useApiClient();
  const [orgId, setOrgId] = useState<string | null>(null);
  const [status, setStatus] = useState<EmailStatusOut | null>(null);

  const reload = useCallback(
    async (id: string) => {
      const result = await fetchEmailStatus(api, id);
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

  // Sending isn't set up on this server: show nothing rather than a dead feature.
  if (!orgId || !status || !status.available) return null;
  return (
    <EmailOut
      status={status}
      onSave={(kind, address, language) => setEmailAddress(api, orgId, kind, address, language)}
      onTurnOff={(kind) => turnOffEmail(api, orgId, kind)}
      onReload={() => reload(orgId)}
    />
  );
}

/** "Emails from Belegfluss" for the signed-in user's organisation; nothing when signed out. */
export function EmailOutSection() {
  const { configured } = useAuthConfig();
  const ready = useAuthReady();
  if (!configured || !ready) return null;
  return (
    <AuthenticatedTemplate>
      <Loaded />
    </AuthenticatedTemplate>
  );
}
