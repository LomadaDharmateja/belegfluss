"use client";

import { AuthenticatedTemplate } from "@azure/msal-react";
import { useEffect, useState } from "react";
import { type ActivityOut, fetchActivity, fetchOrganisation, fetchRetention, saveRetention } from "@/api/client";
import { useAuthConfig, useAuthReady } from "@/auth/AuthProvider";
import { useApiClient } from "@/auth/useApiClient";
import { Activity } from "./Activity";
import { Retention, type RetentionMonths } from "./Retention";

function Loaded() {
  const api = useApiClient();
  const [orgId, setOrgId] = useState<string | null>(null);
  const [months, setMonths] = useState<RetentionMonths | undefined>(undefined);
  const [activity, setActivity] = useState<ActivityOut | null>(null);

  useEffect(() => {
    let active = true;
    void fetchOrganisation(api).then(async (org) => {
      if (!active || org.kind !== "org") return;
      setOrgId(org.orgId);
      const [retention, firstPage] = await Promise.all([fetchRetention(api, org.orgId), fetchActivity(api, org.orgId)]);
      if (!active) return;
      if (retention.ok) setMonths(retention.months as RetentionMonths);
      setActivity(firstPage);
    });
    return () => {
      active = false;
    };
  }, [api]);

  if (!orgId) return null;
  return (
    <>
      {months !== undefined && <Retention months={months} onSave={(value) => saveRetention(api, orgId, value)} />}
      {activity && <Activity first={activity} onMore={(before) => fetchActivity(api, orgId, before)} />}
    </>
  );
}

/** "How long documents are kept" and "Activity" for the signed-in user's organisation (M9b). */
export function OrganisationRecordSections() {
  const { configured } = useAuthConfig();
  const ready = useAuthReady();
  if (!configured || !ready) return null;
  return (
    <AuthenticatedTemplate>
      <Loaded />
    </AuthenticatedTemplate>
  );
}
