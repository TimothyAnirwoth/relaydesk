"use client";

import { FormEvent, useState } from "react";
import Link from "next/link";

export default function ResendVerificationPage() {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    const email = new FormData(event.currentTarget).get("email");
    try {
      const response = await fetch("/api/backend/auth/resend-verification", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Unable to request verification.");
      setMessage(data.message);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Unable to request verification.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="account-page">
      <section className="account-card">
        <small>RELAYDESK ACCOUNT</small>
        <h1>Resend verification email</h1>
        <p>Enter your account email. If it still needs verification, we’ll send another link.</p>
        <form onSubmit={submit}>
          <label>Email address<input name="email" type="email" required autoComplete="email" /></label>
          <button disabled={busy}>{busy ? "Sending…" : "Send verification link"}</button>
        </form>
        {message && <p className="account-message">{message}</p>}
        <Link href="/">Back to sign in</Link>
      </section>
    </main>
  );
}
