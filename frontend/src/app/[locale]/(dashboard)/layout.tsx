import { DashboardShell } from "@/components/layout/dashboard-shell";
import { AuthProvider } from "@/lib/auth";

export default function DashboardLayout({ children }: LayoutProps<"/[locale]">) {
  return (
    <AuthProvider>
      <DashboardShell>{children}</DashboardShell>
    </AuthProvider>
  );
}
