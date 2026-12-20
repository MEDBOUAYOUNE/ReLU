import { InfoIcon } from "@/app/Icons";
import { t } from "@/lib/i18n";
import { HR_EMAIL } from "@/lib/roles";

/** A calm refusal: what cannot be shared, why, and a way forward. Never red: a refusal is not an error. */
export function RefusalCard({ reason, title = t.refusal.title }: { reason: string; title?: string }) {
  return (
    <div role="status" className="w-fit max-w-[85%] rounded-[14px_14px_14px_4px] border border-refusal-line bg-refusal-soft px-4 py-3">
      <p className="mb-1 flex items-center gap-2 font-semibold text-refusal"><InfoIcon />{title}</p>
      <p className="wrap-anywhere whitespace-pre-wrap">{reason}</p>
      <a className="mt-1.5 inline-block font-medium text-refusal hover:text-ink" href={`mailto:${HR_EMAIL}`}>{t.refusal.contact}</a>
    </div>
  );
}
