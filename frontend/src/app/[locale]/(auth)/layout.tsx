import { LocaleSwitcher } from "@/components/layout/locale-switcher";
import { AuthProvider } from "@/lib/auth";

export default function AuthLayout({ children }: LayoutProps<"/[locale]">) {
  return (
    <AuthProvider>
      <div className="flex min-h-screen flex-col bg-gradient-to-br from-navy-900 via-navy-800 to-navy-700">
        <div className="flex justify-end p-4 [&_span]:text-white [&_svg]:text-white">
          <LocaleSwitcher />
        </div>
        <main className="flex flex-1 items-center justify-center p-4">{children}</main>
      </div>
    </AuthProvider>
  );
}
