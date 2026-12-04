import type { Metadata } from "next";

import { WeeklyReportView } from "@/components/reports/weekly-report-view";
import { PageHeader } from "@/components/ui/page-header";

export const metadata: Metadata = { title: "Weekly report · Reelmind" };

export default function ReportsPage() {
  return (
    <>
      <PageHeader eyebrow="Every Monday" title="Weekly report" description="Last week's wins and losses, what your comments asked for, and up to 5 ideas for next week." />
        <WeeklyReportView />
    </>
  );
}
