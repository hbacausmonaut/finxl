import changelog from "@/content/changelog.json"

/** Release notes, newest first. Each release adds one entry to content/changelog.json. */
export type Release = { version: string; date: string; lines: string[] }
export const RELEASES: Release[] = changelog

export const releaseTitle = (r: Release) => `Version ${r.version}: ${r.date}`

/** One release: its title and 2–3 lines. */
export function ReleaseNotes({ release, className }: { release: Release; className?: string }) {
  return (
    <div className={className}>
      <h3 className="font-sans text-[15px] font-semibold tracking-normal">{releaseTitle(release)}</h3>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-[14px] leading-relaxed text-ink-2">
        {release.lines.map((l) => (
          <li key={l}>{l}</li>
        ))}
      </ul>
    </div>
  )
}

/** Landing page: a small card with the latest release. */
export function WhatsNewCard() {
  const latest = RELEASES[0]
  if (!latest) return null
  return (
    <section aria-labelledby="whats-new-h" className="mx-auto max-w-6xl px-5 pb-4">
      <div className="max-w-2xl rounded-xl border bg-surface p-5 shadow-card">
        <h2 id="whats-new-h" className="text-[13px] font-medium tracking-wide text-ink-3 uppercase">
          What&rsquo;s new
        </h2>
        <ReleaseNotes release={latest} className="mt-2" />
      </div>
    </section>
  )
}
