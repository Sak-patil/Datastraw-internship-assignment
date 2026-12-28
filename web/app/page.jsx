import CallPanel from "@/components/CallPanel";

export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 px-4 py-8 sm:px-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-rose-700">
            Aura Skincare
          </p>
          <h1 className="text-2xl font-bold tracking-tight text-stone-900">
            Aria Voice Support Agent
          </h1>
        </div>
        <span className="rounded-full border border-stone-200 bg-white px-3 py-1 text-xs font-medium text-stone-600">
          Stage 1 · Live Voice Call
        </span>
      </header>

      <CallPanel />
    </main>
  );
}
