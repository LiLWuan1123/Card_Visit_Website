import {
  Ban,
  Briefcase,
  Building2,
  Clock,
  Contact,
  ExternalLink,
  Globe,
  Lock,
  Mail,
  MapPin,
  MessageCircle,
  Navigation,
  Phone,
  QrCode,
  SearchX,
  UserMinus,
  Users,
  type LucideIcon,
} from "lucide-react";
import { getTranslations } from "next-intl/server";
import { LocaleSwitcher } from "@/components/layout/locale-switcher";
import type { LinkItem, PublicCardResponse, PublicField, PublicState } from "@/lib/types";
import { directionsHref, prettyUrl, telHref, whatsappHref, zaloHref } from "./links";

type Card = NonNullable<PublicCardResponse["card"]>;

function Shell({ children }: { children: React.ReactNode }) {
  return (
    <main className="min-h-screen bg-gradient-to-b from-navy-900 via-navy-800 to-slate-100 px-4 py-6 sm:py-10">
      <div className="mx-auto w-full max-w-md">{children}</div>
    </main>
  );
}

async function Footer() {
  const t = await getTranslations("PublicCard");
  return (
    <footer className="mt-6 flex items-center justify-between gap-3 px-1 text-xs text-slate-500">
      <span className="inline-flex items-center gap-1">
        <QrCode className="size-3.5" aria-hidden /> {t("digitalCard")}
      </span>
      <LocaleSwitcher className="text-xs" />
    </footer>
  );
}

function Logo({ url, name, className = "" }: { url: string | null; name: string; className?: string }) {
  if (url) {
    // eslint-disable-next-line @next/next/no-img-element
    return <img src={url} alt={name} className={`object-contain ${className}`} />;
  }
  return (
    <span className={`flex items-center justify-center rounded-lg bg-white/10 text-gold-300 ${className}`}>
      <Building2 className="size-5" aria-hidden />
    </span>
  );
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/);
  const last = parts[parts.length - 1] ?? "";
  const first = parts.length > 1 ? parts[0] : "";
  return `${first.charAt(0)}${last.charAt(0)}`.toUpperCase() || "?";
}

function ActionButton({ href, icon: Icon, label, download, primary }: {
  href: string;
  icon: LucideIcon;
  label: string;
  download?: boolean;
  primary?: boolean;
}) {
  const external = href.startsWith("http");
  return (
    <a
      href={href}
      download={download || undefined}
      target={external ? "_blank" : undefined}
      rel={external ? "noopener noreferrer" : undefined}
      className={`flex flex-col items-center gap-1.5 rounded-xl px-2 py-3 text-xs font-medium transition-colors ${
        primary ? "bg-gold-500 text-navy-900 hover:bg-gold-400" : "bg-navy-50 text-navy-800 hover:bg-navy-100"
      }`}
    >
      <Icon className="size-5" aria-hidden />
      {label}
    </a>
  );
}

const CONTACT_ICONS: Record<string, LucideIcon> = {
  phone: Phone,
  work_email: Mail,
  website: Globe,
  zalo: MessageCircle,
  whatsapp: MessageCircle,
  linkedin: Briefcase,
  facebook: Users,
  google_maps: MapPin,
  office_address: MapPin,
};

function fieldHref(f: PublicField): string | null {
  const v = f.value;
  if (typeof v !== "string") return null;
  if (f.key === "zalo") return zaloHref(v);
  if (f.key === "whatsapp") return whatsappHref(v);
  if (f.key === "office_address") return directionsHref(undefined, v);
  if (f.type === "PHONE") return telHref(v);
  if (f.type === "EMAIL") return `mailto:${v}`;
  if (f.type === "URL") return v;
  return null;
}

function fieldText(f: PublicField): string {
  const v = f.value;
  if (typeof v !== "string") return "";
  return f.type === "URL" ? prettyUrl(v) : v;
}

function label(f: PublicField, locale: string): string {
  return (locale === "en" ? f.label.en : f.label.vi) || f.label.vi || f.label.en || f.key;
}

function ContactRow({ field, locale }: { field: PublicField; locale: string }) {
  const Icon = CONTACT_ICONS[field.key] ?? (field.type === "URL" ? ExternalLink : Contact);
  const href = fieldHref(field);
  const external = !!href && href.startsWith("http");
  const body = (
    <>
      <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-navy-50 text-navy-700">
        <Icon className="size-4" aria-hidden />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-xs text-slate-500">{label(field, locale)}</span>
        <span className="block break-words text-sm font-medium text-slate-900">{fieldText(field)}</span>
      </span>
    </>
  );
  return (
    <li>
      {href ? (
        <a
          href={href}
          target={external ? "_blank" : undefined}
          rel={external ? "noopener noreferrer" : undefined}
          className="-mx-2 flex items-center gap-3 rounded-lg px-2 py-2 hover:bg-slate-50"
        >
          {body}
        </a>
      ) : (
        <div className="flex items-center gap-3 py-2">{body}</div>
      )}
    </li>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-slate-100 px-6 py-4">
      <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-gold-600">{title}</h2>
      {children}
    </section>
  );
}

function ExtraField({ field, locale }: { field: PublicField; locale: string }) {
  const v = field.value;
  if (field.type === "MULTI_TEXT" && Array.isArray(v)) {
    return (
      <Section title={label(field, locale)}>
        <ul className="flex flex-wrap gap-1.5">
          {(v as string[]).map((item) => (
            <li key={item} className="rounded-full bg-navy-50 px-2.5 py-1 text-xs text-navy-800">
              {item}
            </li>
          ))}
        </ul>
      </Section>
    );
  }
  if (field.type === "LINKS" && Array.isArray(v)) {
    return (
      <Section title={label(field, locale)}>
        <ul className="space-y-1">
          {(v as LinkItem[]).map((link) => (
            <li key={link.url}>
              <a href={link.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 text-sm text-navy-700 hover:underline">
                <ExternalLink className="size-3.5" aria-hidden /> {link.label}
              </a>
            </li>
          ))}
        </ul>
      </Section>
    );
  }
  if (typeof v !== "string") return null;
  const href = fieldHref(field);
  return (
    <Section title={label(field, locale)}>
      {href ? (
        <a href={href} target="_blank" rel="noopener noreferrer" className="break-words text-sm text-navy-700 hover:underline">
          {fieldText(field)}
        </a>
      ) : (
        <p className="whitespace-pre-line text-sm leading-relaxed text-slate-700">{v}</p>
      )}
    </Section>
  );
}

export async function PublicCardView({ card, token, locale }: { card: Card; token: string; locale: string }) {
  const t = await getTranslations("PublicCard");
  const values = Object.fromEntries(card.fields.map((f) => [f.key, f.value])) as Record<string, unknown>;
  const str = (key: string) => (typeof values[key] === "string" ? (values[key] as string) : undefined);
  const phone = str("phone");
  const email = str("work_email");
  const zalo = str("zalo");
  const website = str("website");
  const directions = directionsHref(str("google_maps"), str("office_address"));

  const actions: { href: string; icon: LucideIcon; label: string }[] = [];
  if (phone) actions.push({ href: telHref(phone), icon: Phone, label: t("call") });
  if (email) actions.push({ href: `mailto:${email}`, icon: Mail, label: t("email") });
  if (zalo) actions.push({ href: zaloHref(zalo), icon: MessageCircle, label: t("zalo") });
  if (website) actions.push({ href: website, icon: Globe, label: t("website") });
  if (directions) actions.push({ href: directions, icon: Navigation, label: t("directions") });

  // Địa chỉ văn phòng (nhóm business) hiện cuối mục Liên hệ.
  const contact = [
    ...card.fields.filter((f) => f.group === "contact"),
    ...card.fields.filter((f) => f.key === "office_address"),
  ];
  const extra = card.fields.filter((f) => f.group === "extra" || f.group === "personal");
  const business = card.fields.filter(
    (f) => f.group === "business" && !["company_name", "office_address"].includes(f.key),
  );
  const subtitle = [card.position_name, card.department_name].filter(Boolean).join(" · ");

  return (
    <Shell>
      <article className="overflow-hidden rounded-3xl bg-white shadow-2xl">
        <header className="relative bg-navy-800 px-6 pb-16 pt-5 text-white">
          <div className="flex items-center gap-3">
            <Logo url={card.company.logo_url} name={card.company.name} className="size-10 rounded-lg bg-white p-1" />
            <span className="min-w-0 truncate text-sm font-semibold">{card.company.name}</span>
          </div>
          <div className="absolute inset-x-0 bottom-0 h-1 bg-gradient-to-r from-gold-600 via-gold-300 to-gold-600" />
        </header>
        <div className="relative -mt-12 px-6 text-center">
          {card.avatar_url ? (
            // eslint-disable-next-line @next/next/no-img-element
            <img
              src={card.avatar_url}
              alt={card.full_name}
              className="mx-auto size-24 rounded-full border-4 border-white object-cover shadow-md"
            />
          ) : (
            <span className="mx-auto flex size-24 items-center justify-center rounded-full border-4 border-white bg-navy-700 text-2xl font-semibold text-gold-300 shadow-md">
              {initials(card.full_name)}
            </span>
          )}
          <h1 className="mt-3 text-2xl font-bold text-navy-900">{card.full_name}</h1>
          {card.display_name && card.display_name !== card.full_name && (
            <p className="text-sm text-slate-500">{card.display_name}</p>
          )}
          {subtitle && <p className="mt-1 text-sm font-medium text-gold-600">{subtitle}</p>}
        </div>

        {actions.length > 0 && (
          <nav className="grid grid-cols-3 gap-2 px-6 pt-5 sm:grid-cols-5" aria-label={t("contact")}>
            {actions.map((a) => (
              <ActionButton key={a.label} {...a} />
            ))}
          </nav>
        )}
        <div className="px-6 pb-5 pt-3">
          <a
            href={`/api/v1/public/cards/${encodeURIComponent(token)}/vcard`}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-gold-500 px-4 py-3 text-sm font-semibold text-navy-900 shadow-sm transition-colors hover:bg-gold-400"
          >
            <Contact className="size-5" aria-hidden /> {t("saveContact")}
          </a>
        </div>

        {contact.length > 0 && (
          <Section title={t("contact")}>
            <ul>
              {contact.map((f) => (
                <ContactRow key={f.key} field={f} locale={locale} />
              ))}
            </ul>
          </Section>
        )}
        {business.length > 0 && (
          <Section title={t("work")}>
            <dl className="space-y-1 text-sm">
              {business.map((f) => (
                <div key={f.key} className="flex justify-between gap-3">
                  <dt className="text-slate-500">{label(f, locale)}</dt>
                  <dd className="text-right font-medium text-slate-900">{String(f.value)}</dd>
                </div>
              ))}
            </dl>
          </Section>
        )}
        {extra.map((f) => (
          <ExtraField key={f.key} field={f} locale={locale} />
        ))}
      </article>
      <Footer />
    </Shell>
  );
}

const STATE_ICONS: Record<Exclude<PublicState, "ACTIVE">, LucideIcon> = {
  NOT_FOUND: SearchX,
  INACTIVE: Clock,
  SUSPENDED: Lock,
  REVOKED: Ban,
  EXPIRED: Clock,
  UNAVAILABLE: Lock,
  LEFT_COMPANY: UserMinus,
};

export async function PublicStateView({ data }: { data: PublicCardResponse | null }) {
  const t = await getTranslations("PublicCard");
  if (!data) {
    return (
      <Shell>
        <StateBox icon={Ban} title={t("title")} text={t("error")} />
        <Footer />
      </Shell>
    );
  }
  const state = data.state as Exclude<PublicState, "ACTIVE">;
  const Icon = STATE_ICONS[state] ?? Ban;
  const notice = data.notice;
  let text = t(`states.${state}.text`, { name: "", company: "" });
  if (state === "LEFT_COMPANY") {
    text =
      notice?.message ??
      (notice?.full_name && notice.company_name
        ? t("states.LEFT_COMPANY.text", { name: notice.full_name, company: notice.company_name })
        : t("states.LEFT_COMPANY.textNoName"));
  }
  return (
    <Shell>
      <StateBox
        icon={Icon}
        title={t(`states.${state}.title`)}
        text={text}
        tone={state === "LEFT_COMPANY" ? "info" : "warn"}
      >
        {state === "LEFT_COMPANY" && notice && (
          <div className="mt-5 flex flex-col items-center gap-2 border-t border-slate-100 pt-5">
            {notice.company_name && (
              <p className="inline-flex items-center gap-2 text-sm text-slate-600">
                {notice.company_logo_url && (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img src={notice.company_logo_url} alt="" className="size-6 rounded object-contain" />
                )}
                {notice.company_name}
              </p>
            )}
            {notice.company_website && (
              <a
                href={notice.company_website}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-sm font-medium text-gold-600 hover:underline"
              >
                <Globe className="size-4" aria-hidden /> {t("visitCompany")}
              </a>
            )}
          </div>
        )}
        {data.support_contact && (
          <p className="mt-4 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-600">
            {t("supportContact", { contact: data.support_contact })}
          </p>
        )}
      </StateBox>
      <Footer />
    </Shell>
  );
}

function StateBox({ icon: Icon, title, text, tone = "warn", children }: {
  icon: LucideIcon;
  title: string;
  text: string;
  tone?: "warn" | "info";
  children?: React.ReactNode;
}) {
  return (
    <div className="mt-[10vh] rounded-3xl bg-white p-8 text-center shadow-2xl">
      <span
        className={`mx-auto flex size-16 items-center justify-center rounded-full ${
          tone === "info" ? "bg-navy-50 text-navy-700" : "bg-amber-50 text-amber-600"
        }`}
      >
        <Icon className="size-8" aria-hidden />
      </span>
      <h1 className="mt-4 text-xl font-semibold text-navy-900">{title}</h1>
      <p className="mt-2 text-sm leading-relaxed text-slate-600">{text}</p>
      {children}
    </div>
  );
}
