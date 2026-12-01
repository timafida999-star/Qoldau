import { useTranslation } from "react-i18next";

import { ListingForm } from "@/components/ListingForm";
import { VerifyEmailNotice } from "@/components/VerifyEmailNotice";
import { useAuth } from "@/hooks/useAuth";
import { mustVerifyEmail } from "@/hooks/useResendVerification";

export default function CreateListingPage() {
  const { t } = useTranslation();
  const { user } = useAuth();

  return (
    <div className="container max-w-2xl py-12">
      <h1 className="mb-8 text-2xl font-semibold">{t("createListing.title")}</h1>
      {mustVerifyEmail(user) ? <VerifyEmailNotice /> : <ListingForm />}
    </div>
  );
}
