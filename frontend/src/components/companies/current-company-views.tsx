"use client";

import { useTranslations } from "next-intl";
import { useState } from "react";
import { MembersPanel } from "@/components/members/members-panel";
import { OrgPanel, type OrgKind } from "@/components/org/org-panel";
import { Card, PageHeader, Tabs } from "@/components/ui";
import { Link } from "@/i18n/navigation";
import { useAuth } from "@/lib/auth";

function NoCompany() {
  const t = useTranslations("Companies");
  return (
    <Card>
      <p className="text-sm text-slate-600">
        {t("pickCompanyFirst")}{" "}
        <Link href="/companies" className="font-medium text-gold-600 hover:underline">
          {t("title")}
        </Link>
      </p>
    </Card>
  );
}

/** /employees: nhân viên của công ty đang chọn ở thanh trên cùng. */
export function EmployeesView() {
  const t = useTranslations("Nav");
  const { company } = useAuth();
  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader title={t("employees")} description={company?.name} />
      {company ? <MembersPanel key={company.id} companyId={company.id} /> : <NoCompany />}
    </div>
  );
}

/** /organization: phòng ban, chức danh, thương hiệu của công ty đang chọn. */
export function OrganizationView() {
  const t = useTranslations("Nav");
  const tc = useTranslations("Companies");
  const { company } = useAuth();
  const [tab, setTab] = useState<OrgKind>("departments");
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader title={t("organization")} description={company?.name} />
      {company ? (
        <>
          <Tabs<OrgKind>
            value={tab}
            onChange={setTab}
            tabs={[
              { key: "departments", label: tc("tabDepartments") },
              { key: "positions", label: tc("tabPositions") },
              { key: "brands", label: tc("tabBrands") },
            ]}
          />
          <OrgPanel key={`${company.id}-${tab}`} companyId={company.id} kind={tab} />
        </>
      ) : (
        <NoCompany />
      )}
    </div>
  );
}
