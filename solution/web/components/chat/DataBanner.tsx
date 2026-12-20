import { InfoIcon } from "@/app/Icons";
import { t } from "@/lib/i18n";

export function DataBanner() {
  return (
    <p className="flex items-center justify-center gap-1.5 border-b border-line bg-surface px-4 py-1.5 text-label text-muted">
      <InfoIcon size={14} /><span><strong className="font-semibold text-ink">{t.banner.title}</strong>{" · "}{t.banner.text}</span>
    </p>
  );
}
