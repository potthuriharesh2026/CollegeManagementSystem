import Link from "next/link";

export default function NotFound() {
  return (
    <main className="main" style={{ margin: "60px auto", maxWidth: 480 }}>
      <div className="card" style={{ textAlign: "center" }}>
        <h1 className="page-title" style={{ marginBottom: 8 }}>Page not found</h1>
        <p className="text-muted" style={{ marginBottom: 16 }}>
          This address does not match a dashboard or module.
        </p>
        <Link href="/dashboards" className="btn btn-primary">Go to my dashboard</Link>
      </div>
    </main>
  );
}
