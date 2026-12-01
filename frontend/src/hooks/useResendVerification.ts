import { useState } from "react";
import { useTranslation } from "react-i18next";

import { resendVerificationEmail } from "@/api/auth";
import { useAuth } from "@/hooks/useAuth";
import { apiErrorStatus } from "@/lib/apiError";
import type { User } from "@/types";

type ResendState = "idle" | "sending" | "sent" | "error";

export function mustVerifyEmail(user: User | null): boolean {
  return Boolean(user && user.email_verification_required && !user.email_verified);
}

export function useResendVerification() {
  const { t } = useTranslation();
  const { refreshUser } = useAuth();
  const [state, setState] = useState<ResendState>("idle");
  const [message, setMessage] = useState<string | null>(null);

  async function resend() {
    setState("sending");
    setMessage(null);
    try {
      await resendVerificationEmail();
      setState("sent");
      setMessage(t("verify.sent"));
    } catch (err) {
      const status = apiErrorStatus(err);
      if (status === 400) {
        // Already verified, e.g. in another tab: pick that up instead of erroring.
        await refreshUser();
        setState("idle");
        return;
      }
      setState("error");
      setMessage(status === 429 ? t("verify.tooMany") : t("verify.resendFailed"));
    }
  }

  return { state, message, resend };
}
