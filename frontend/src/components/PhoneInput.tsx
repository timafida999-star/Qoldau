import * as React from "react";

import { Input, type InputProps } from "@/components/ui/input";
import { formatPhoneInput } from "@/utils/phone";

/** A text input that keeps its value in the +7 7XX XXX XX XX shape while typing. */
export const PhoneInput = React.forwardRef<HTMLInputElement, InputProps>(({ onChange, ...props }, ref) => (
  <Input
    ref={ref}
    type="tel"
    inputMode="tel"
    autoComplete="tel"
    maxLength={16}
    {...props}
    onChange={(e) => {
      e.target.value = formatPhoneInput(e.target.value);
      onChange?.(e);
    }}
  />
));
PhoneInput.displayName = "PhoneInput";
