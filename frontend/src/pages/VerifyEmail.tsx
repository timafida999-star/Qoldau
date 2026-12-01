import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, Loader2, MailX } from "lucide-react";
import { useTranslation } from "react-i18next";

import { verifyEmail } from "@/api/auth";
import { buttonVariants } from "@/components/ui/button";
import { VerifyEmailNotice } from "@/components/VerifyEmailNotice";
import { useAuth } from "@/hooks/useAuth";
import { cn } from "@/lib/utils";

type VerifyState = "verifying" | "verified" | "invalid";

export default function VerifyEmailPage() {
  const { t } = useTranslation();
  const [searchParams] = useSearchParams();
  const { user, refreshUser } = useAuth();
  const token = searchParams.get("token");
  const [state, setState] = useState<VerifyState>(token ? "verifying" : "invalid");

  useEffect(() => {
    if (!token) {
      setState("invalid");
      return;
    }
    let cancelled = false;
    setState("verifying");
    verifyEmail(token)
      .then(async () => {
        if (cancelled) return;
        setState("verified");
        await refreshUser();
      })
      .catch(() => {
        if (!cancelled) setState("invalid");
      });
    return () => {
      cancelled = true;
    };
    // refreshUser is a new function on every auth render; one verification per token is enough.
  }, [token]);

  return (
    <div className="container flex max-w-lg flex-col items-center gap-5 py-16 text-center">
      <h1 className="text-2xl font-semibold">{t("verify.pageTitle")}</h1>

      {state === "verifying" && (
        <p role="status" className="flex items-center gap-2 text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          {t("verify.verifying")}
        </p>
      )}

      {state === "verified" && (
        <>
          <CheckCircle2 className="h-12 w-12 text-primary" aria-hidden="true" />
          <p role="status">{t("verify.success")}</p>
          <div className="flex w-full flex-col gap-3 sm:w-auto sm:flex-row">
            <Link to="/listings/new" className={cn(buttonVariants(), "rounded-full font-semibold")}>
              {t("nav.giveItem")}
            </Link>
            <Link to="/" className={cn(buttonVariants({ variant: "outline" }), "rounded-full")}>
              {t("verify.goHome")}
            </Link>
          </div>
        </>
      )}

      {state === "invalid" && (
        <>
          <MailX className="h-12 w-12 text-destructive" aria-hidden="true" />
          <p role="alert">{t("verify.invalid")}</p>
          {user && !user.email_verified ? (
            <VerifyEmailNotice />
          ) : user ? (
            <Link to="/" className={buttonVariants({ variant: "outline" })}>
              {t("verify.goHome")}
            </Link>
          ) : (
            <>
              <p className="text-sm text-muted-foreground">{t("verify.invalidLoginHint")}</p>
              <Link
                to="/login"
                state={{ from: { pathname: "/" } }}
                className={buttonVariants({ variant: "outline" })}
              >
                {t("nav.login")}
              </Link>
            </>
          )}
        </>
      )}
    </div>
  );
}
