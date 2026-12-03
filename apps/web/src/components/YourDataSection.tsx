"use client";

import { AuthenticatedTemplate, useMsal } from "@azure/msal-react";
import { useEffect, useState } from "react";
import { deleteMyAccount, downloadMyData, setResearchConsent, type MeOut } from "@/api/client";
import { useAuthConfig, useAuthReady } from "@/auth/AuthProvider";
import { useApiClient } from "@/auth/useApiClient";
import { YourData } from "./YourData";

function Loaded() {
  const api = useApiClient();
  const { instance } = useMsal();
  const [me, setMe] = useState<MeOut | null>(null);

  useEffect(() => {
    let active = true;
    void api.GET("/me").then(({ data }) => {
      if (active && data) setMe(data);
    });
    return () => {
      active = false;
    };
  }, [api]);

  if (!me) return null;
  return (
    <YourData
      researchConsent={me.research_consent}
      onDownload={() => downloadMyData(api)}
      onConsentChange={(granted) => setResearchConsent(api, granted, me.terms_version)}
      onDelete={async () => {
        const result = await deleteMyAccount(api);
        // The account is gone: end the sign-in session too.
        if (result.ok) await instance.logoutRedirect();
        return result;
      }}
    />
  );
}

/** "Your data" for the signed-in user; nothing when signed out or sign-in isn't configured. */
export function YourDataSection() {
  const { configured } = useAuthConfig();
  const ready = useAuthReady();
  if (!configured || !ready) return null;
  return (
    <AuthenticatedTemplate>
      <Loaded />
    </AuthenticatedTemplate>
  );
}
