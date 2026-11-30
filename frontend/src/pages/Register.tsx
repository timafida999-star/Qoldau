import { useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { PhoneInput } from "@/components/PhoneInput";
import { useAuth } from "@/hooks/useAuth";
import { apiErrorMessage } from "@/lib/apiError";
import { returnPath } from "@/lib/redirect";
import { isCompletePhone } from "@/utils/phone";

type RegisterForm = { full_name: string; email: string; password: string; phone?: string };

export default function RegisterPage() {
  const { register: registerUser } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const { t } = useTranslation();
  const [serverError, setServerError] = useState<string | null>(null);

  const registerSchema = z.object({
    full_name: z.string().trim().min(2, t("auth.enterFullName")).max(100),
    email: z.string().email(t("auth.invalidEmail")),
    password: z.string().min(8, t("auth.shortPassword")).max(128),
    phone: z
      .string()
      .optional()
      .refine((value) => !value || isCompletePhone(value), t("contact.invalidPhone")),
  });

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({ resolver: zodResolver(registerSchema) });

  async function onSubmit(values: RegisterForm) {
    setServerError(null);
    try {
      await registerUser({ ...values, phone: values.phone || undefined });
      navigate(returnPath(location.state), { replace: true });
    } catch (err: any) {
      if (err?.response?.status === 429) {
        setServerError(t("errors.tooManyRequests"));
      } else {
        setServerError(apiErrorMessage(err, t("auth.registerFailed")));
      }
    }
  }

  return (
    <div className="flex min-h-[80vh] items-center justify-center px-4">
      <Card className="w-full max-w-md">
        <CardHeader>
          <CardTitle className="text-2xl">{t("auth.registerTitle")}</CardTitle>
          <CardDescription>{t("auth.registerSubtitle")}</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-2">
              <Label htmlFor="full_name">{t("auth.fullNameLabel")}</Label>
              <Input id="full_name" maxLength={100} placeholder={t("auth.namePlaceholder")} {...register("full_name")} />
              {errors.full_name && <p className="text-sm text-destructive">{errors.full_name.message}</p>}
            </div>
            <div className="space-y-2">
              <Label htmlFor="email">{t("auth.emailLabel")}</Label>
              <Input id="email" type="email" maxLength={254} placeholder={t("auth.emailPlaceholder")} {...register("email")} />
              {errors.email && <p className="text-sm text-destructive">{errors.email.message}</p>}
            </div>
            <div className="space-y-2">
              <Label htmlFor="password">{t("auth.passwordLabel")}</Label>
              <Input id="password" type="password" maxLength={128} placeholder="••••••••" {...register("password")} />
              {errors.password && <p className="text-sm text-destructive">{errors.password.message}</p>}
            </div>
            <div className="space-y-2">
              <Label htmlFor="phone">{t("auth.phoneOptional")}</Label>
              <PhoneInput id="phone" placeholder={t("profile.phonePlaceholder")} aria-describedby="phone-hint" {...register("phone")} />
              <p id="phone-hint" className="text-xs text-muted-foreground">{t("contact.phoneHint")}</p>
              {errors.phone && <p className="text-sm text-destructive">{errors.phone.message}</p>}
            </div>
            {serverError && <p className="text-sm text-destructive">{serverError}</p>}
            <Button type="submit" className="w-full" disabled={isSubmitting}>
              {isSubmitting ? t("auth.creatingAccount") : t("auth.registerSubmit")}
            </Button>
          </form>
          <p className="mt-6 text-center text-sm text-muted-foreground">
            {t("auth.haveAccount")}{" "}
            <Link to="/login" state={location.state} className="font-medium text-primary hover:underline">
              {t("auth.loginSubmit")}
            </Link>
          </p>
        </CardContent>
      </Card>
    </div>
  );
}
