"use client";

import { ChevronRight, IdCard, Plus } from "lucide-react";
import { useTranslations } from "next-intl";
import { Alert, Button, Card, EmptyState, LoadingBlock, PageHeader } from "@/components/ui";
import { Link } from "@/i18n/navigation";
import { useApi, useDateTime, useErrorMessage } from "@/lib/hooks";
import type { ProfileOption, ProfileSummary } from "@/lib/types";
import { ProfileStatusBadge, QrStatusBadge } from "./profile-detail";

/** /my-cards: hồ sơ của tôi ở mọi công ty + công ty chưa có hồ sơ (tạo mới). */
export function MyCardsView() {
  const t = useTranslations("Profiles");
  const tn = useTranslations("Nav");
  const fmt = useDateTime();
  const errorMessage = useErrorMessage();
  const mine = useApi<ProfileSummary[]>("/me/profiles", { noCompany: true });
  const options = useApi<ProfileOption[]>("/me/profile-options", { noCompany: true });

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader title={tn("myCards")} description={t("myCardsDescription")} />
      {!!(mine.error || options.error) && <Alert>{errorMessage(mine.error || options.error)}</Alert>}
      {!mine.data || !options.data ? (
        <LoadingBlock />
      ) : (
        <>
          {options.data.length > 0 && (
            <Card title={t("createFor")}>
              <div className="flex flex-wrap gap-2">
                {options.data.map((o) => (
                  <Link key={o.company_id} href={{ pathname: "/my-cards/new", query: { company: o.company_id } }}>
                    <Button variant="secondary">
                      <Plus className="size-4" /> {o.company_name}
                    </Button>
                  </Link>
                ))}
              </div>
            </Card>
          )}
          {mine.data.length === 0 ? (
            <Card>
              <EmptyState>{options.data.length ? t("noProfilesYet") : t("noCompanies")}</EmptyState>
            </Card>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {mine.data.map((p) => (
                <Link key={p.id} href={`/my-cards/${p.id}`} className="group block">
                  <Card className="h-full transition-shadow group-hover:shadow-md">
                    <div className="flex items-start gap-3">
                      <div className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-navy-800 text-gold-400">
                        <IdCard className="size-5" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="font-semibold text-navy-800">{p.company_name}</p>
                        <p className="truncate text-sm text-slate-600">{[p.full_name, p.position_name].filter(Boolean).join(" · ")}</p>
                        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs">
                          <ProfileStatusBadge status={p.status} />
                          <QrStatusBadge status={p.qr?.status} />
                          <span className="text-slate-500">
                            v{p.version_number} · {fmt(p.updated_at)}
                          </span>
                        </div>
                      </div>
                      <ChevronRight className="size-5 text-slate-300 group-hover:text-navy-600" />
                    </div>
                  </Card>
                </Link>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
