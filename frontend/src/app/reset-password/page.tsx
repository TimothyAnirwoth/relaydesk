"use client";

import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";

export default function ResetPasswordPage() {
  const [token, setToken] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    setToken(new URLSearchParams(window.location.search).get("token") ?? "");
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    const password = new FormData(event.currentTarget).get("password");
    try {
      const response = await fetch("/api/backend/auth/reset-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, new_password: password }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail ?? "Unable to reset password.");
      setMessage(data.message);
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Unable to reset password.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="account-page">
      <section className="account-card">
        <small>RELAYDESK ACCOUNT</small>
        <h1>Choose a new password</h1>
        <p>Reset links expire after one hour and can only be used once.</p>
        <form onSubmit={submit}>
          <label>New password<input name="password" type="password" required minLength={8} maxLength={128} autoComplete="new-password" /></label>
          <button disabled={busy || !token}>{busy ? "Updating…" : "Update password"}</button>
        </form>
        {message && <p className="account-message">{message}</p>}
        <Link href="/">Back to sign in</Link>
      </section>
    </main>
  );
}
