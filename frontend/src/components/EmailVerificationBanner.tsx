import { MailWarning } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/useAuth";
import { useResendVerification } from "@/hooks/useResendVerification";

export function EmailVerificationBanner() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { state, message, resend } = useResendVerification();

  // Without a mail server the link never arrives, so asking for it only confuses.
  if (!user || user.email_verified || !user.email_delivery_enabled) return null;

  return (
    <div className="border-b border-border bg-secondary text-secondary-foreground">
      <div className="container flex flex-wrap items-center gap-x-4 gap-y-2 py-3 text-sm">
        <MailWarning className="h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
        <p className="min-w-0 flex-[1_1_12rem] break-words">
          {user.email_verification_required
            ? t("verify.bannerRequired", { email: user.email })
            : t("verify.banner", { email: user.email })}
        </p>
        {state === "sent" ? (
          <p role="status" className="text-sm font-medium text-primary">
            {message}
          </p>
        ) : (
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <Button type="button" variant="outline" size="sm" disabled={state === "sending"} onClick={resend}>
              {state === "sending" ? t("verify.sending") : t("verify.resend")}
            </Button>
            {state === "error" && (
              <p role="alert" className="text-sm text-destructive">
                {message}
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
