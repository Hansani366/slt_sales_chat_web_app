import Logo from "./Logo";

// The frame of the login and password pages.
export default function AuthCard({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh items-center justify-center bg-page px-4 py-10">
      <div className="w-full max-w-sm">
        <div className="mb-6 flex justify-center">
          <Logo />
        </div>
        <div className="rounded-2xl border border-line bg-white p-6 shadow-sm">
          <h1 className="mb-4 text-lg font-bold">{title}</h1>
          {children}
        </div>
        <p className="mt-4 text-center text-xs text-muted">For SLT business sales staff only.</p>
      </div>
    </div>
  );
}
