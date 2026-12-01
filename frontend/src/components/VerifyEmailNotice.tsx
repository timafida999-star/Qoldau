import { MailWarning } from "lucide-react";
import { useTranslation } from "react-i18next";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/useAuth";
import { useResendVerification } from "@/hooks/useResendVerification";

/** Shown in place of the publish form or the reserve button until the email is verified. */
export function VerifyEmailNotice() {
  const { t } = useTranslation();
  const { user } = useAuth();
  const { state, message, resend } = useResendVerification();

  return (
    <div className="flex w-full flex-col gap-3 rounded-xl border border-border bg-secondary p-5 text-secondary-foreground">
      <div className="flex items-center gap-2 font-semibold">
        <MailWarning className="h-5 w-5 shrink-0 text-primary" aria-hidden="true" />
        {t("verify.requiredTitle")}
      </div>
      <p className="break-words text-sm">{t("verify.requiredForAction", { email: user?.email ?? "" })}</p>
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
  );
}
