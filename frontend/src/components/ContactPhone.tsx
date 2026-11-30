import { Phone } from "lucide-react";
import { useTranslation } from "react-i18next";

import { cn } from "@/lib/utils";
import { phoneHref } from "@/utils/phone";

interface ContactPhoneProps {
  phone: string;
  className?: string;
}

/** The other side's number, shown only after the reservation is accepted. */
export function ContactPhone({ phone, className }: ContactPhoneProps) {
  const { t } = useTranslation();
  return (
    <a
      href={phoneHref(phone)}
      className={cn(
        "inline-flex min-h-[44px] items-center gap-2 rounded-md text-sm font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        className
      )}
      aria-label={t("contact.callAria", { phone })}
    >
      <Phone className="h-4 w-4 shrink-0" aria-hidden="true" />
      <span className="whitespace-nowrap">{phone}</span>
    </a>
  );
}
