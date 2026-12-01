"use client";

import { ArrowRight, Unplug } from "lucide-react";
import { useQueryClient } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { queryKeys, useFinishInstagramConnect, useImportInstagram, useJob, useSelectInstagramAccount } from "@/lib/api/hooks";
import type { InstagramSelection } from "@/lib/api/types";
import { Button, ButtonLink } from "@/components/ui/button";
import { CardHeader, GlassCard } from "@/components/ui/card";
import { JobProgress } from "@/components/ui/job-progress";
import { EmptyState, LoadingBlock } from "@/components/ui/states";

type ImportResult = { reels: number; comments: number };

function ImportProgress({ jobId, username }: { jobId: string; username: string }) {
  const queryClient = useQueryClient();
  const [activeJobId, setActiveJobId] = useState(jobId);
  const retry = useImportInstagram();
  const job = useJob<ImportResult>(activeJobId);
  const result = job.data?.status === "done" ? job.data.result : null;
  useEffect(() => {
    if (job.data?.status !== "done") return;
    void queryClient.invalidateQueries({ queryKey: queryKeys.reels });
    void queryClient.invalidateQueries({ queryKey: queryKeys.overview });
    void queryClient.invalidateQueries({ queryKey: queryKeys.me });
  }, [job.data?.status, queryClient]);
  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">
        Connected <span className="font-medium text-ink">@{username}</span>. Your reels are being imported in the
        background, so you can carry on.
      </p>
      <JobProgress
        label={result ? `Imported ${result.reels} reels and ${result.comments} comments` : "Importing reels, insights and comments"}
        job={job.data}
        requestError={job.error}
        onRetry={() => {
          if (job.data?.status === "failed") retry.mutate(undefined, { onSuccess: (accepted) => setActiveJobId(accepted.job_id) });
          else void job.refetch();
        }}
      />
      {retry.isError && <p role="alert" className="text-sm text-danger">{retry.error.message}</p>}
      <ButtonLink href="/dashboard">
        Go to dashboard
        <ArrowRight aria-hidden />
      </ButtonLink>
    </div>
  );
}

function AccountSelection({ selection }: { selection: InstagramSelection }) {
  const select = useSelectInstagramAccount();
  if (select.isSuccess) return <ImportProgress jobId={select.data.job_id} username={select.data.instagram.username} />;
  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">Choose the Instagram account you want to connect to this studio.</p>
      {selection.accounts.map((account) => (
        <Button key={account.id} variant="secondary" className="w-full" disabled={select.isPending}
          onClick={() => select.mutate({ connection_id: selection.connection_id, account_id: account.id })}>
          @{account.username}
        </Button>
      ))}
      {select.isPending && <LoadingBlock label="Connecting your account" />}
      {select.isError && <p role="alert" className="text-sm text-danger">{select.error.message}</p>}
      <ButtonLink href="/onboarding" variant="ghost">Back to setup</ButtonLink>
    </div>
  );
}

/** Instagram redirects here with `code` and `state`. The API checks both and stores the token encrypted. */
export function InstagramCallback() {
  const params = useSearchParams();
  const code = params.get("code");
  const state = params.get("state");
  const deniedOnInstagram = !code || !state;
  const { mutate, ...finish } = useFinishInstagramConnect();
  const started = useRef(false);

  useEffect(() => {
    // A code works once, and Strict Mode runs effects twice.
    if (started.current || !code || !state) return;
    started.current = true;
    mutate({ code, state }, {
      onSuccess: () => window.history.replaceState(null, "", "/connect/instagram"),
    });
  }, [code, state, mutate]);

  return (
    <GlassCard className="mx-auto max-w-xl">
      <CardHeader title="Connecting Instagram" />
      {finish.isSuccess ? (
        "accounts" in finish.data ? <AccountSelection selection={finish.data} /> :
          <ImportProgress jobId={finish.data.job_id} username={finish.data.instagram.username} />
      ) : finish.isError || deniedOnInstagram ? (
        <EmptyState
          icon={Unplug}
          title="Instagram didn't connect"
          description={finish.isError ? finish.error.message : "Access was not given on Instagram. Try again when you're ready."}
          action={<ButtonLink href="/onboarding" variant="secondary">Back to setup</ButtonLink>}
        />
      ) : (
        <LoadingBlock label="Checking with Instagram" />
      )}
    </GlassCard>
  );
}
