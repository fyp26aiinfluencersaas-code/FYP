"use client";

import { useQueryClient } from "@tanstack/react-query";
import { usePathname, useRouter } from "next/navigation";
import { Suspense, useEffect, useState, type ReactNode } from "react";

import { useMe } from "@/lib/api/hooks";
import { getSupabase } from "@/lib/auth/supabase";
import { USE_MOCKS } from "@/lib/config";
import { GlassCard } from "@/components/ui/card";
import { EmptyState, ErrorState, LoadingBlock } from "@/components/ui/states";

type GuardState = "checking" | "signed-in" | "not-configured";

function ProfileGuard({ children }: { children: ReactNode }) {
  const me = useMe();
  const pathname = usePathname();
  const router = useRouter();
  const needsProfile = !me.isPending && !me.isError && !me.data.profile
    && pathname !== "/onboarding" && pathname !== "/connect/instagram";
  useEffect(() => {
    if (needsProfile) router.replace("/onboarding");
  }, [needsProfile, router]);
  if (me.isError) return <ErrorState error={me.error} onRetry={() => void me.refetch()} />;
  if (me.isPending || needsProfile) return <LoadingBlock label="Loading your profile" />;
  return children;
}

/**
 * Keeps signed-out visitors off app pages. This is for the experience only: the API
 * checks the token on every request, which is what actually protects the data.
 */
export function AuthGuard({ children }: { children: ReactNode }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [state, setState] = useState<GuardState>(() => {
    if (USE_MOCKS) return "signed-in";
    return getSupabase() ? "checking" : "not-configured";
  });

  useEffect(() => {
    const supabase = getSupabase();
    if (!supabase) return;
    let active = true;
    let sessionOwner: string | null = null;
    // window.location, not usePathname: that suspends on dynamic routes under cacheComponents.
    const toLogin = () => {
      setState("checking");
      router.replace(`/login?next=${encodeURIComponent(window.location.pathname + window.location.search)}`);
    };

    void supabase.auth.getSession().then(({ data, error }) => {
      if (!active) return;
      if (data.session && !error) {
        sessionOwner = data.session.user.id;
        queryClient.clear();
        setState("signed-in");
      } else toLogin();
    }).catch(() => { if (active) toLogin(); });
    const { data } = supabase.auth.onAuthStateChange((event, session) => {
      if (event === "SIGNED_OUT") {
        // Nothing from the last account may show for the next one.
        queryClient.clear();
        toLogin();
      } else if (event === "SIGNED_IN" && session) {
        if (sessionOwner !== session.user.id) queryClient.clear();
        sessionOwner = session.user.id;
        setState("signed-in");
      }
    });
    return () => {
      active = false;
      data.subscription.unsubscribe();
    };
  }, [queryClient, router]);

  if (state === "signed-in") {
    if (USE_MOCKS) return children;
    return <Suspense fallback={<LoadingBlock label="Loading your profile" />}><ProfileGuard>{children}</ProfileGuard></Suspense>;
  }
  if (state === "not-configured") {
    return (
      <GlassCard className="mx-auto mt-16 max-w-lg">
        <EmptyState
          title="Sign-in is not configured"
          description="Sign-in is temporarily unavailable. Please contact the team."
        />
      </GlassCard>
    );
  }
  return (
    <GlassCard className="mx-auto mt-16 max-w-lg">
      <LoadingBlock label="Checking your session" />
    </GlassCard>
  );
}
