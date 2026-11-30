/**
 * Minimal class-name joiner. Kept dependency-free on purpose — the project
 * does not need clsx or tailwind-merge for this component surface.
 */
export function cn(...parts: Array<string | false | null | undefined>): string {
  return parts.filter(Boolean).join(' ');
}
