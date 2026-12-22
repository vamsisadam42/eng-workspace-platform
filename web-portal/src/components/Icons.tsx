import React from "react";

type IconProps = { size?: number };

const base = (size: number) => ({
  width: size,
  height: size,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.8,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  style: { flexShrink: 0 },
});

export const IconHome = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><path d="M3 10.5 12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" /></svg>
);
export const IconTasks = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><rect x="3" y="4" width="18" height="16" rx="2" /><path d="m8 12 2.5 2.5L16 9" /></svg>
);
export const IconReview = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><path d="M14 2v6h6M8 13h8M8 17h5" /></svg>
);
export const IconCatalog = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></svg>
);
export const IconCalendar = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><rect x="3" y="4" width="18" height="18" rx="2" /><path d="M16 2v4M8 2v4M3 10h18" /></svg>
);
export const IconCalc = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><rect x="4" y="2" width="16" height="20" rx="2" /><path d="M8 6h8M8 11h2M14 11h2M8 15h2M14 15h2M8 19h8" /></svg>
);
export const IconShield = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><path d="M12 2 4 5v6c0 5.25 3.4 9.74 8 11 4.6-1.26 8-5.75 8-11V5z" /><path d="m9 12 2 2 4-4" /></svg>
);
export const IconSpark = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z" /></svg>
);
export const IconBolt = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><path d="M13 2 3 14h7l-1 8 10-12h-7z" /></svg>
);
export const IconChart = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><path d="M3 3v18h18" /><path d="M7 15v3M12 10v8M17 6v12" /></svg>
);
export const IconServer = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><rect x="3" y="4" width="18" height="6" rx="1.5" /><rect x="3" y="14" width="18" height="6" rx="1.5" /><circle cx="7" cy="7" r="1" /><circle cx="7" cy="17" r="1" /></svg>
);
export const IconPulse = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><path d="M3 12h4l2.5-6 4 12 2.5-6H21" /></svg>
);
export const IconAudit = ({ size = 16 }: IconProps) => (
  <svg {...base(size)}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg>
);
export const IconLogout = ({ size = 15 }: IconProps) => (
  <svg {...base(size)}><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" /></svg>
);
export const IconSend = ({ size = 15 }: IconProps) => (
  <svg {...base(size)}><path d="m22 2-7 20-4-9-9-4zM22 2 11 13" /></svg>
);
export const IconSearch = ({ size = 15 }: IconProps) => (
  <svg {...base(size)}><circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" /></svg>
);
export const IconPlus = ({ size = 15 }: IconProps) => (
  <svg {...base(size)}><path d="M12 5v14M5 12h14" /></svg>
);
export const IconTrash = ({ size = 14 }: IconProps) => (
  <svg {...base(size)}><path d="M3 6h18M8 6V4h8v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" /></svg>
);

export function ToolIcon({ slug, size = 16 }: { slug: string; size?: number }) {
  switch (slug) {
    case "catalog-sample": return <IconCatalog size={size} />;
    case "schedule-hub": return <IconCalendar size={size} />;
    case "cost-estimator": return <IconCalc size={size} />;
    case "compliance-assist": return <IconShield size={size} />;
    case "assistant-ui": return <IconSpark size={size} />;
    case "job-runner": return <IconBolt size={size} />;
    case "ops-reports": return <IconChart size={size} />;
    case "timesheet-analytics": return <IconAudit size={size} />;
    case "fat-suite": return <IconTasks size={size} />;
    case "crm-sync": return <IconPulse size={size} />;
    case "systems-map": return <IconCatalog size={size} />;
    case "onboarding-hub": return <IconTasks size={size} />;
    case "shared-drive": return <IconReview size={size} />;
    case "my-sandbox": return <IconShield size={size} />;
    case "vm-access-stub": return <IconServer size={size} />;
    default: return <IconCatalog size={size} />;
  }
}
