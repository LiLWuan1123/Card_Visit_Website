import { NextResponse, type NextRequest } from "next/server";
import createMiddleware from "next-intl/middleware";
import { routing } from "./i18n/routing";

// Tự thêm tiền tố ngôn ngữ: /card/abc → /vi/card/abc (đường dẫn in trên QR không có locale).
const intl = createMiddleware(routing);

// Trang không cần đăng nhập (sau khi bỏ tiền tố ngôn ngữ).
const PUBLIC_PATHS = ["/", "/login", "/forgot-password", "/change-password"];
const PUBLIC_PREFIXES = ["/card/"];
const REFRESH_COOKIE = "dbc_refresh";

function stripLocale(pathname: string): { locale: string | null; path: string } {
  const [, first, ...rest] = pathname.split("/");
  if ((routing.locales as readonly string[]).includes(first)) {
    return { locale: first, path: `/${rest.join("/")}` };
  }
  return { locale: null, path: pathname };
}

export default function proxy(request: NextRequest) {
  const { locale, path } = stripLocale(request.nextUrl.pathname);
  const isPublic = PUBLIC_PATHS.includes(path) || PUBLIC_PREFIXES.some((p) => path.startsWith(p));

  // Kiểm tra lạc quan: chưa có cookie phiên ⇒ về trang đăng nhập ngay, không tải dashboard.
  // Phân quyền thật sự luôn do backend kiểm tra ở từng API.
  if (locale && !isPublic && !request.cookies.has(REFRESH_COOKIE)) {
    const url = request.nextUrl.clone();
    url.pathname = `/${locale}/login`;
    url.search = `?next=${encodeURIComponent(path)}`;
    return NextResponse.redirect(url);
  }
  return intl(request);
}

export const config = {
  // Bỏ qua /api, file tĩnh và nội bộ Next.js.
  matcher: "/((?!api|_next|_vercel|media|.*\\..*).*)",
};
