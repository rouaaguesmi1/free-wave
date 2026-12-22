import Link from "next/link";

export const metadata = { title: "Not found" };

export default function NotFound() {
  return (
    <div className="max-w-[46ch] pt-8">
      <h1 className="display text-6xl">Silence here.</h1>
      <p className="mt-4 text-[21px] leading-snug text-muted">
        There is no page at this address. Every lab is listed in the rack, or start again from the dashboard.
      </p>
      <Link href="/" className="mt-8 inline-block rounded-[var(--radius-control)] border border-grid px-4 py-2.5 text-sm font-semibold text-porcelain hover:border-grid-strong hover:bg-panel">
        Go to the dashboard
      </Link>
    </div>
  );
}
