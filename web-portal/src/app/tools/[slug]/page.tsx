"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import React, { Suspense } from "react";
import { useAuth } from "@/components/AuthProvider";
import { AssistantWorkspace } from "@/components/tools/AssistantWorkspace";
import { ComplianceStudioView } from "@/components/tools/ComplianceStudioView";
import {
  MySandboxView,
  OnboardingHubView,
  SharedDriveView,
  SystemsMapView,
  VmConsolesView,
} from "@/components/tools/CorporateSuiteViews";
import { CostEstimatorView } from "@/components/tools/CostEstimatorView";
import { CrmSyncView } from "@/components/tools/CrmSyncView";
import { FatSuiteView } from "@/components/tools/FatSuiteView";
import { OpsReportsView } from "@/components/tools/OpsReportsView";
import {
  CatalogSampleView,
  JobRunnerView,
} from "@/components/tools/OtherToolViews";
import { ScheduleHubView } from "@/components/tools/ScheduleHubView";
import { TimesheetAnalyticsView } from "@/components/tools/TimesheetAnalyticsView";

export default function ToolPage() {
  const params = useParams<{ slug: string }>();
  const slug = String(params?.slug || "");
  const { user, loading } = useAuth();

  if (loading) return <div className="card">Loading application…</div>;
  if (!user) {
    return (
      <div className="card" style={{ maxWidth: 480, margin: "40px auto", textAlign: "center", padding: 32 }}>
        <p style={{ margin: "0 0 16px" }}>Please sign in to open this application.</p>
        <Link href="/login" className="btn btn-primary">Sign in</Link>
      </div>
    );
  }

  switch (slug) {
    case "assistant-ui":
      return (
        <Suspense fallback={<div className="card">Loading AI Assistant…</div>}>
          <AssistantWorkspace />
        </Suspense>
      );
    case "ops-reports":
      return <OpsReportsView />;
    case "schedule-hub":
      return <ScheduleHubView />;
    case "cost-estimator":
      return <CostEstimatorView />;
    case "catalog-sample":
      return <CatalogSampleView />;
    case "compliance-assist":
      return <ComplianceStudioView />;
    case "timesheet-analytics":
      return <TimesheetAnalyticsView />;
    case "job-runner":
      return <JobRunnerView />;
    case "vm-access-stub":
      return <VmConsolesView />;
    case "systems-map":
      return <SystemsMapView />;
    case "onboarding-hub":
      return <OnboardingHubView />;
    case "shared-drive":
      return <SharedDriveView />;
    case "my-sandbox":
      return <MySandboxView />;
    case "fat-suite":
      return <FatSuiteView />;
    case "crm-sync":
      return <CrmSyncView />;
    case "knowledge-search":
      return (
        <div className="card">
          <h1 style={{ marginTop: 0 }}>Access Restricted</h1>
          <div className="alert alert-error" style={{ marginBottom: 0 }}>
            This internal search service is not directly accessible. Use the Engineering Assistant instead.
          </div>
        </div>
      );
    default:
      return (
        <div className="card">
          <h1 style={{ marginTop: 0 }}>Application Not Found</h1>
          <Link href="/" className="btn">Back to Engineering Hub</Link>
        </div>
      );
  }
}
