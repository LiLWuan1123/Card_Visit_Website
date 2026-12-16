import { defineRouting } from "next-intl/routing";

export const routing = defineRouting({
  locales: ["vi", "en"],
  defaultLocale: "vi", // Quyết định #11: tiếng Việt mặc định
  localePrefix: "always",
});

export type Locale = (typeof routing.locales)[number];
