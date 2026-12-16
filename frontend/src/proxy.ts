import createMiddleware from "next-intl/middleware";
import { routing } from "./i18n/routing";

// Tự thêm tiền tố ngôn ngữ: /card/abc → /vi/card/abc (đường dẫn in trên QR không có locale).
export default createMiddleware(routing);

export const config = {
  // Bỏ qua /api, file tĩnh và nội bộ Next.js.
  matcher: "/((?!api|_next|_vercel|media|.*\\..*).*)",
};
