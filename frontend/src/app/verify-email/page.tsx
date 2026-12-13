"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

export default function VerifyEmailPage() {
  const [message, setMessage] = useState("Verifying your email address…");
  const [error, setError] = useState(false);

  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token");
    if (!token) {
      setMessage("This verification link is missing its token.");
      setError(true);
      return;
    }
    fetch("/api/backend/auth/verify-email", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
    })
      .then(async (response) => {
        const data = await response.json();
        if (!response.ok) throw new Error(data.detail ?? "Verification failed.");
        setMessage(data.message ?? "Your email address is verified.");
      })
      .catch((reason: unknown) => {
        setMessage(reason instanceof Error ? reason.message : "Verification failed.");
        setError(true);
      });
  }, []);

  return (
    <main className="account-page">
      <section className="account-card">
        <small>RELAYDESK ACCOUNT</small>
        <h1>Email verification</h1>
        <p className={error ? "account-error" : "account-message"}>{message}</p>
        <Link href="/">Return to sign in</Link>
      </section>
    </main>
  );
}
