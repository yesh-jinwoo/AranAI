import { PROVENANCE_META } from '@/lib/constants';
import { formatDateTime } from '@/lib/format';
import { cn } from '@/lib/cn';
import type { Provenance } from '@/types/incident';
import type { IncidentReport } from '@/types/report';

const PROVENANCE_TONE: Record<Provenance, string> = {
  user: 'border-[#d1d5db] bg-[#f3f4f6] text-[#4b5563]',
  ai_suggested: 'border-[#fcd34d] bg-[#fef3c7] text-[#92400e]',
  ai_confirmed: 'border-[#93c5fd] bg-[#dbeafe] text-[#1e40af]',
  system: 'border-[#e5e7eb] bg-[#f9fafb] text-[#6b7280]',
};

function PaperProvenance({ provenance }: { provenance: Provenance }) {
  return (
    <span
      className={cn(
        'inline-flex rounded border px-1.5 py-0.5 text-[8.5px] font-medium tracking-wide uppercase',
        PROVENANCE_TONE[provenance],
      )}
    >
      {PROVENANCE_META[provenance].label}
    </span>
  );
}

export function ReportDocument({
  report,
  className,
}: {
  report: IncidentReport;
  className?: string;
}) {
  return (
    <article
      className={cn(
        'paper print-page mx-auto w-full max-w-[820px] rounded-card border border-line px-6 py-7 shadow-[0_12px_44px_-26px_rgba(0,0,0,0.35)] sm:px-10 sm:py-9',
        className,
      )}
    >
      <header className="border-b-2 border-[#111827] pb-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-[9px] font-semibold tracking-[0.2em] text-[#6b7280] uppercase">
              Cyber crime incident report
            </p>
            <h1 className="mt-1.5 text-[22px] leading-tight font-semibold tracking-tight text-[#111827]">
              {report.categoryLabel}
            </h1>
          </div>
          <div className="text-right">
            <p className="font-mono text-[11px] font-medium text-[#111827]">{report.reference}</p>
            <p className="mt-0.5 text-[10px] text-[#6b7280]">
              Generated {formatDateTime(report.generatedAt)}
            </p>
            <p className="mt-0.5 text-[10px] text-[#6b7280]">Status: {report.statusLabel}</p>
          </div>
        </div>
      </header>

      <div className="mt-5 space-y-5">
        {report.sections.map((section) => (
          <section key={section.id} className="print-break-avoid">
            <h2 className="text-[11px] font-semibold tracking-[0.14em] text-[#374151] uppercase">
              {section.title}
            </h2>
            <dl className="mt-2 divide-y divide-[#e5e7eb] border-y border-[#e5e7eb]">
              {section.rows.map((row, index) => (
                <div
                  key={`${section.id}-${row.label}-${index}`}
                  className="grid gap-1 py-2 sm:grid-cols-[190px_1fr] sm:gap-4"
                >
                  <dt className="text-[11px] leading-relaxed text-[#6b7280]">{row.label}</dt>
                  <dd className="min-w-0">
                    <p className="text-[11.5px] leading-relaxed whitespace-pre-line text-[#111827]">
                      {row.value}
                    </p>
                    <div className="mt-1">
                      <PaperProvenance provenance={row.provenance} />
                    </div>
                  </dd>
                </div>
              ))}
            </dl>
          </section>
        ))}

        {report.recommendations.length > 0 ? (
          <section className="print-break-avoid">
            <h2 className="text-[11px] font-semibold tracking-[0.14em] text-[#374151] uppercase">
              Recommended next steps
            </h2>
            <p className="mt-1 text-[9.5px] text-[#6b7280]">
              General safety guidance for this category. It is not legal advice.
            </p>
            <ol className="mt-2 space-y-1.5">
              {report.recommendations.map((item, index) => (
                <li key={item} className="flex gap-2 text-[11.5px] leading-relaxed text-[#111827]">
                  <span className="w-3.5 shrink-0 text-[#6b7280]">{index + 1}.</span>
                  {item}
                </li>
              ))}
            </ol>
          </section>
        ) : null}

        <section className="rounded border border-[#d1d5db] bg-[#f9fafb] p-3">
          <h2 className="text-[9px] font-semibold tracking-[0.14em] text-[#6b7280] uppercase">
            Important notice
          </h2>
          <p className="mt-1 text-[10px] leading-relaxed text-[#4b5563]">{report.disclaimer}</p>
        </section>

        <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-[#e5e7eb] pt-3 text-[9px] text-[#6b7280]">
          <p>Prepared with the ARAN AI reporting assistant · CT-AICS-05</p>
          <p>Official reporting: cybercrime.gov.in · Helpline 1930</p>
        </footer>
      </div>
    </article>
  );
}
