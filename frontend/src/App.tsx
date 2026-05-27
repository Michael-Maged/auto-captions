import { useEffect, useState } from "react";

type Health = { ok: boolean; detail: string };

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);

  useEffect(() => {
    fetch("/healthz")
      .then(async (r) => setHealth({ ok: r.ok, detail: await r.text() }))
      .catch((e) => setHealth({ ok: false, detail: String(e) }));
  }, []);

  return (
    <main>
      <h1>Auto Captions</h1>
      <p>Frontend scaffold is up.</p>
      <p>
        Backend:{" "}
        {health === null ? (
          <span>checking…</span>
        ) : health.ok ? (
          <span className="status-ok">OK — {health.detail}</span>
        ) : (
          <span className="status-bad">DOWN — {health.detail}</span>
        )}
      </p>
    </main>
  );
}
