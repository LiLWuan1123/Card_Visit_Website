"use client";

import { Check, ChevronLeft, ChevronRight, Info } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useMemo, useState } from "react";
import { Alert, Button, Card, Field, Input, LoadingBlock, PageHeader, Select } from "@/components/ui";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { useApi, useErrorMessage } from "@/lib/hooks";
import { api } from "@/lib/session";
import type {
  EffectiveField,
  FieldValue,
  LinkItem,
  ProfileDetail,
  ProfileFieldsConfig,
  ProfileOption,
  User,
  Visibility,
} from "@/lib/types";
import { TemplatePicker } from "@/components/templates/template-picker";
import { FieldInput, FieldValueView, GROUP_KEY, isEmptyValue, useFieldLabel } from "./fields";

type InputGroup = "personal" | "contact" | "extra";
type FormState = {
  personal: Record<string, FieldValue>;
  contact: Record<string, FieldValue>;
  extra: Record<string, FieldValue>;
  visibility: Visibility;
  brand_id: string;
  template_version_id: string; // rỗng ⇒ giữ mẫu hiện tại / mẫu mặc định
  change_note: string;
};

const STEPS = ["personal", "company", "contact", "extra", "review", "template"] as const;
type Step = (typeof STEPS)[number];
const STEP_GROUP: Partial<Record<Step, InputGroup>> = { personal: "personal", contact: "contact", extra: "extra" };

type Props = {
  mode: "create" | "edit";
  basePath: "/my-cards" | "/profiles";
  companyId?: string;
  userId?: string; // Super Admin tạo hộ
  profileId?: string;
};

/** Màn hình tạo / sửa hồ sơ nhiều bước. Tải dữ liệu rồi mới dựng form (khởi tạo state 1 lần). */
export function ProfileWizard(props: Props) {
  const t = useTranslations("Profiles");
  const { me } = useAuth();
  const profile = useApi<ProfileDetail>(props.mode === "edit" ? `/profiles/${props.profileId}` : null, { noCompany: true });
  const companyId = props.mode === "edit" ? profile.data?.company_id : props.companyId;
  const config = useApi<ProfileFieldsConfig>(companyId ? `/companies/${companyId}/profile-fields` : null, { noCompany: true });
  const options = useApi<ProfileOption[]>(props.mode === "create" && !props.userId ? "/me/profile-options" : null, { noCompany: true });
  const target = useApi<User>(props.mode === "create" && props.userId ? `/users/${props.userId}` : null, { noCompany: true });
  const errorMessage = useErrorMessage();

  const error = profile.error || config.error || options.error || target.error;
  const title = props.mode === "edit" ? t("editTitle") : t("createTitle");
  if (error) {
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <PageHeader title={title} />
        <Alert>{errorMessage(error)}</Alert>
      </div>
    );
  }
  if (props.mode === "create" && !companyId) {
    return (
      <div className="mx-auto max-w-3xl space-y-6">
        <PageHeader title={title} />
        <Alert>{t("pickCompany")}</Alert>
      </div>
    );
  }
  const ready = config.data && (props.mode === "edit" ? profile.data : props.userId ? target.data : options.data);
  if (!ready || !config.data || !me) return <LoadingBlock />;

  let prefill: Record<string, FieldValue> = {};
  if (props.mode === "create") {
    if (props.userId && target.data) prefill = { full_name: target.data.full_name, avatar_path: target.data.avatar_path };
    else {
      const opt = options.data?.find((o) => o.company_id === companyId);
      if (!opt) {
        return (
          <div className="mx-auto max-w-3xl space-y-6">
            <PageHeader title={title} />
            <Alert tone="info">{t("alreadyHasProfile")}</Alert>
          </div>
        );
      }
      prefill = opt.prefill.personal ?? {};
    }
  }
  const draftKey = `dbc.profileDraft.${props.mode}.${companyId}.${props.profileId ?? props.userId ?? me.id}`;
  return (
    <WizardForm
      key={draftKey}
      {...props}
      title={title}
      draftKey={draftKey}
      config={config.data}
      profile={profile.data}
      prefill={prefill}
      isAdmin={me.is_super_admin}
      ownerName={props.mode === "edit" ? profile.data?.full_name : target.data?.full_name ?? me.full_name}
    />
  );
}

function initialState(config: ProfileFieldsConfig, profile: ProfileDetail | null, prefill: Record<string, FieldValue>): FormState {
  const data = profile?.current_version?.data;
  const state: FormState = {
    personal: {},
    contact: {},
    extra: {},
    visibility: {},
    brand_id: profile?.brand_id ?? "",
    template_version_id: "",
    change_note: "",
  };
  for (const f of config.fields) {
    if (!f.is_enabled) continue;
    if (f.is_input) {
      const g = GROUP_KEY[f.group_code] as InputGroup;
      let v: FieldValue = data ? ((data[g]?.[f.field_key] as FieldValue) ?? null) : ((f.default_value as FieldValue) ?? null);
      if (!data && g === "personal" && prefill[f.field_key] != null) v = prefill[f.field_key];
      state[g][f.field_key] = v;
    }
    const vis = data?.visibility?.[f.field_key];
    state.visibility[f.field_key] = { card: vis?.card ?? f.visible_on_card, public: vis?.public ?? f.visible_on_public_page };
  }
  return state;
}

type Draft = { lock_version: number | null; form: FormState };

function readDraft(key: string, lockVersion: number | null): FormState | null {
  try {
    const raw = window.localStorage.getItem(key);
    if (!raw) return null;
    const draft = JSON.parse(raw) as Draft;
    return draft.lock_version === lockVersion ? { ...draft.form, template_version_id: draft.form.template_version_id ?? "" } : null;
  } catch {
    return null;
  }
}

/** Chuẩn hóa trước khi gửi: bỏ dòng trống, chỉ gửi trường được phép sửa. */
function buildPayload(form: FormState, fields: EffectiveField[], isAdmin: boolean) {
  const data: Record<InputGroup, Record<string, FieldValue>> = { personal: {}, contact: {}, extra: {} };
  for (const f of fields) {
    if (!f.is_enabled || !f.is_input) continue;
    if (!isAdmin && !f.employee_can_edit) continue;
    const g = GROUP_KEY[f.group_code] as InputGroup;
    let v = form[g][f.field_key] ?? null;
    if (f.field_type === "MULTI_TEXT" && Array.isArray(v)) v = (v as string[]).map((s) => s.trim()).filter(Boolean);
    if (f.field_type === "LINKS" && Array.isArray(v)) v = (v as LinkItem[]).filter((l) => l.url.trim() || l.label.trim());
    if (typeof v === "string") v = v.trim();
    data[g][f.field_key] = v;
  }
  return { ...data, visibility: form.visibility };
}

function WizardForm({
  mode,
  companyId,
  userId,
  title,
  draftKey,
  config,
  profile,
  prefill,
  isAdmin,
  ownerName,
}: Props & {
  title: string;
  draftKey: string;
  config: ProfileFieldsConfig;
  profile: ProfileDetail | null;
  prefill: Record<string, FieldValue>;
  isAdmin: boolean;
  ownerName?: string | null;
}) {
  const t = useTranslations("Profiles");
  const tc = useTranslations("Common");
  const te = useTranslations("FieldErrors");
  const label = useFieldLabel();
  const errorMessage = useErrorMessage();
  const { me } = useAuth();
  const lockVersion = profile?.lock_version ?? null;

  // Form chỉ dựng sau khi tải dữ liệu ở trình duyệt ⇒ đọc localStorage ngay khi khởi tạo.
  const [init] = useState(() => {
    const draft = typeof window !== "undefined" ? readDraft(draftKey, lockVersion) : null;
    return { form: draft ?? initialState(config, profile, prefill), restored: draft !== null };
  });
  const [restored, setRestored] = useState(init.restored);
  const [form, setForm] = useState<FormState>(init.form);
  const [step, setStep] = useState<Step>("personal");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [conflict, setConflict] = useState(false);
  const [saving, setSaving] = useState(false);

  // Lưu nháp ở trình duyệt cho tới khi bấm Hoàn tất (không có nháp trên server).
  useEffect(() => {
    try {
      window.localStorage.setItem(draftKey, JSON.stringify({ lock_version: lockVersion, form } satisfies Draft));
    } catch {
      /* hết dung lượng / chế độ riêng tư: bỏ qua */
    }
  }, [draftKey, lockVersion, form]);

  const fields = useMemo(() => config.fields.filter((f) => f.is_enabled), [config.fields]);
  const groupFields = (g: InputGroup) => fields.filter((f) => f.is_input && GROUP_KEY[f.group_code] === g);
  const canEditField = (f: EffectiveField) => isAdmin || f.employee_can_edit;

  function setValue(g: InputGroup, key: string, v: FieldValue) {
    setForm((s) => ({ ...s, [g]: { ...s[g], [key]: v } }));
    setFieldErrors((e) => {
      if (!e[key]) return e;
      const next = { ...e };
      delete next[key];
      return next;
    });
  }

  function validateStep(s: Step): boolean {
    const g = STEP_GROUP[s];
    if (!g) return true;
    const errs: Record<string, string> = {};
    for (const f of groupFields(g)) {
      if (f.is_required && canEditField(f) && isEmptyValue(form[g][f.field_key])) errs[f.field_key] = "REQUIRED";
    }
    setFieldErrors((e) => ({ ...e, ...errs }));
    return Object.keys(errs).length === 0;
  }

  const idx = STEPS.indexOf(step);
  const go = (s: Step) => {
    setError(null);
    setStep(s);
  };

  function discardDraft() {
    window.localStorage.removeItem(draftKey);
    setForm(initialState(config, profile, prefill));
    setRestored(false);
  }

  async function submit() {
    for (const s of STEPS) {
      if (!validateStep(s)) {
        go(s);
        return;
      }
    }
    setSaving(true);
    setError(null);
    const data = buildPayload(form, config.fields, isAdmin);
    try {
      const res =
        mode === "create"
          ? await api<ProfileDetail>("/profiles", {
              method: "POST",
              noCompany: true,
              json: {
                company_id: companyId,
                user_id: userId || undefined,
                brand_id: form.brand_id || null,
                template_version_id: form.template_version_id || null,
                data,
                change_note: form.change_note || null,
              },
            })
          : await api<ProfileDetail>(`/profiles/${profile!.id}`, {
              method: "PUT",
              noCompany: true,
              json: {
                lock_version: lockVersion,
                brand_id: form.brand_id || null,
                template_version_id: form.template_version_id || undefined,
                data,
                change_note: form.change_note || null,
              },
            });
      window.localStorage.removeItem(draftKey);
      // Điều hướng cứng để trang chi tiết tải lại dữ liệu mới nhất.
      window.location.assign(window.location.pathname.replace(/\/(new|[^/]+\/edit)$/, `/${res.id}`) + "?saved=1");
    } catch (err) {
      setSaving(false);
      if (err instanceof ApiError && err.code === "PROFILE_VALIDATION_FAILED") {
        const errs = ((err.details as { fields?: Record<string, string> })?.fields ?? {}) as Record<string, string>;
        setFieldErrors(errs);
        const first = fields.find((f) => errs[f.field_key]);
        const firstStep = first ? (STEPS.find((s) => STEP_GROUP[s] === GROUP_KEY[first.group_code]) ?? "review") : "review";
        setError(t("fixErrors"));
        setStep(firstStep);
        return;
      }
      if (err instanceof ApiError && err.code === "PROFILE_VERSION_CONFLICT") {
        setConflict(true);
        return;
      }
      setError(errorMessage(err));
    }
  }

  const business = profile?.current_version?.data.business ?? {};
  const canChooseTemplate =
    mode === "edit" ? !!profile?.can_change_template : isAdmin || !!me?.companies.find((c) => c.id === companyId)?.permissions.includes("template.use");
  const fieldErrorText = (key: string) => (fieldErrors[key] ? (te.has(fieldErrors[key] as never) ? te(fieldErrors[key] as "REQUIRED") : fieldErrors[key]) : null);

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader title={title} description={[ownerName, config.company_name].filter(Boolean).join(" · ")} />

      {/* Thanh bước */}
      <ol className="flex flex-wrap gap-2">
        {STEPS.map((s, i) => (
          <li key={s}>
            <button
              type="button"
              onClick={() => (i <= idx || validateStep(step)) && go(s)}
              className={`flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm ${
                s === step ? "border-navy-700 bg-navy-800 text-white" : i < idx ? "border-emerald-300 bg-emerald-50 text-emerald-700" : "border-slate-200 bg-white text-slate-600"
              }`}
            >
              <span className="flex size-5 items-center justify-center rounded-full bg-white/20 text-xs font-semibold">
                {i < idx ? <Check className="size-3.5" /> : i + 1}
              </span>
              {t(`step.${s}`)}
            </button>
          </li>
        ))}
      </ol>

      {restored && (
        <Alert tone="info">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{t("draftRestored")}</span>
            <Button size="sm" variant="secondary" onClick={discardDraft}>
              {t("discardDraft")}
            </Button>
          </div>
        </Alert>
      )}
      {conflict && (
        <Alert tone="warning">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{t("conflict")}</span>
            <Button size="sm" variant="secondary" onClick={() => window.location.reload()}>
              {t("reloadLatest")}
            </Button>
          </div>
        </Alert>
      )}
      {error && <Alert>{error}</Alert>}

      <Card>
        {STEP_GROUP[step] && (
          <div className="space-y-4">
            {groupFields(STEP_GROUP[step]!).length === 0 && <p className="text-sm text-slate-500">{t("noFields")}</p>}
            {groupFields(STEP_GROUP[step]!).map((f) => {
              const g = STEP_GROUP[step]!;
              const locked = !canEditField(f);
              return (
                <Field key={f.field_key} label={label(f)} required={f.is_required} hint={locked ? t("lockedField") : undefined} error={fieldErrorText(f.field_key)}>
                  {(id) => <FieldInput id={id} field={f} value={form[g][f.field_key] ?? null} disabled={locked} onChange={(v) => setValue(g, f.field_key, v)} />}
                </Field>
              );
            })}
          </div>
        )}

        {step === "company" && (
          <div className="space-y-4">
            <Alert tone="info">
              <span className="flex items-start gap-2">
                <Info className="mt-0.5 size-4 shrink-0" />
                {t("businessReadOnly")}
              </span>
            </Alert>
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              {fields
                .filter((f) => f.group_code === "BUSINESS" && f.field_key !== "brand_name")
                .map((f) => (
                  <div key={f.field_key}>
                    <dt className="text-slate-500">{label(f)}</dt>
                    <dd className="font-medium text-slate-900">
                      {f.field_key === "company_name" ? config.company_name : <FieldValueView field={f} value={business[f.field_key]} />}
                    </dd>
                  </div>
                ))}
            </dl>
            {mode === "create" && <p className="text-xs text-slate-500">{t("businessAfterCreate")}</p>}
            {config.brands.length > 0 && (
              <Field label={t("brand")}>
                {(id) => (
                  <Select id={id} value={form.brand_id} onChange={(e) => setForm((s) => ({ ...s, brand_id: e.target.value }))}>
                    <option value="">{t("noBrand")}</option>
                    {config.brands.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            )}
          </div>
        )}

        {step === "review" && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">{t("visibilityHelp")}</p>
            <div className="-mx-5 overflow-x-auto">
              <table className="min-w-full divide-y divide-slate-100 text-sm">
                <thead>
                  <tr className="text-left text-xs font-semibold uppercase tracking-wide text-slate-500">
                    <th className="px-5 py-2">{t("field")}</th>
                    <th className="px-5 py-2">{t("value")}</th>
                    <th className="px-3 py-2 text-center">{t("onCard")}</th>
                    <th className="px-3 py-2 text-center">{t("onPublic")}</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {fields.map((f) => {
                    const g = GROUP_KEY[f.group_code];
                    const value = g === "business" ? (f.field_key === "company_name" ? config.company_name : business[f.field_key]) : form[g as InputGroup][f.field_key];
                    const vis = form.visibility[f.field_key] ?? { card: true, public: true };
                    const toggle = (side: "card" | "public", allowed: boolean) => (
                      <input
                        type="checkbox"
                        className="size-4 accent-navy-700"
                        aria-label={`${label(f)} – ${side === "card" ? t("onCard") : t("onPublic")}`}
                        disabled={!allowed}
                        checked={allowed && vis[side]}
                        onChange={(e) => setForm((s) => ({ ...s, visibility: { ...s.visibility, [f.field_key]: { ...vis, [side]: e.target.checked } } }))}
                      />
                    );
                    return (
                      <tr key={f.field_key}>
                        <td className="px-5 py-2 text-slate-600">{label(f)}</td>
                        <td className="max-w-xs px-5 py-2">
                          <FieldValueView field={f} value={value} />
                        </td>
                        <td className="px-3 py-2 text-center">{toggle("card", f.visible_on_card)}</td>
                        <td className="px-3 py-2 text-center">{toggle("public", f.visible_on_public_page)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {step === "template" && (
          <div className="space-y-5">
            <TemplatePicker
              source={{
                company_id: companyId ?? profile!.company_id,
                user_id: mode === "create" ? userId : undefined,
                profile_id: profile?.id,
                brand_id: form.brand_id || null,
                data: buildPayload(form, config.fields, true),
              }}
              value={form.template_version_id}
              currentVersionId={profile?.template?.version_id}
              currentLabel={profile?.template ? `${profile.template.template_name} v${profile.template.version_number}` : null}
              canChoose={canChooseTemplate}
              onChange={(v) => setForm((s) => ({ ...s, template_version_id: v }))}
            />
            <Field label={t("changeNote")} hint={t("changeNoteHint")}>
              {(id) => <Input id={id} maxLength={500} value={form.change_note} onChange={(e) => setForm((s) => ({ ...s, change_note: e.target.value }))} />}
            </Field>
            <Alert tone="info">{mode === "create" ? t("publishNoticeCreate") : t("publishNoticeEdit")}</Alert>
          </div>
        )}
      </Card>

      <div className="flex items-center justify-between">
        <Button variant="secondary" disabled={idx === 0} onClick={() => go(STEPS[idx - 1])}>
          <ChevronLeft className="size-4" /> {t("back")}
        </Button>
        {step === "template" ? (
          <Button loading={saving} onClick={submit}>
            <Check className="size-4" /> {mode === "create" ? t("finishCreate") : tc("save")}
          </Button>
        ) : (
          <Button onClick={() => validateStep(step) && go(STEPS[idx + 1])}>
            {t("next")} <ChevronRight className="size-4" />
          </Button>
        )}
      </div>
      <p className="text-center text-xs text-slate-400">{t("draftNote")}</p>
    </div>
  );
}
