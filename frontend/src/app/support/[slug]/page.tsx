"use client";

import { FormEvent, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { LifeBuoy, Send, ArrowLeft, ShieldCheck } from "lucide-react";

type Ticket = { id: string; subject: string; description: string; status: string; created_at: string };
type Message = { id: string; body: string; author_name: string | null; visibility: string; created_at: string };

async function request<T>(path: string, token?: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { "X-Ticket-Access-Token": token } : {}),
      ...init?.headers,
    },
    cache: "no-store",
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail ?? "Something went wrong.");
  return data as T;
}

export default function CustomerSupportPage() {
  const params = useParams<{ slug: string }>();
  const slug = params.slug;
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [token, setToken] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [confirmation, setConfirmation] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const created = await request<Ticket & { access_token: string }>(
        `/api/backend/public/organizations/${slug}/tickets`,
        undefined,
        { method: "POST", body: JSON.stringify({ requester_name: name, requester_email: email, website: String(new FormData(event.currentTarget).get("website") ?? ""), subject, description }) },
      );
      setTicket(created);
      setToken(created.access_token);
      setConfirmation("Save this page's ticket access details. The private access token is only shown once.");
      setMessages([]);
    } catch (value) {
      setError(value instanceof Error ? value.message : "Could not submit your request.");
    } finally {
      setBusy(false);
    }
  }

  async function loadExisting(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const id = String(form.get("ticket_id") ?? "").trim();
    const access = String(form.get("access_token") ?? "").trim();
    setBusy(true);
    setError("");
    try {
      const existing = await request<Ticket>(`/api/backend/public/tickets/${id}`, access);
      const conversation = await request<Message[]>(`/api/backend/public/tickets/${id}/messages`, access);
      setTicket(existing);
      setToken(access);
      setMessages(conversation);
      setConfirmation("");
    } catch (value) {
      setError(value instanceof Error ? value.message : "Could not find that ticket.");
    } finally {
      setBusy(false);
    }
  }

  async function sendReply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!ticket || !reply.trim()) return;
    setBusy(true);
    setError("");
    try {
      await request(`/api/backend/public/tickets/${ticket.id}/messages`, token, {
        method: "POST",
        body: JSON.stringify({ body: reply }),
      });
      const conversation = await request<Message[]>(`/api/backend/public/tickets/${ticket.id}/messages`, token);
      setMessages(conversation);
      setReply("");
    } catch (value) {
      setError(value instanceof Error ? value.message : "Could not send your reply.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="customer-portal">
      <header className="customer-topbar"><Link href="/" className="customer-brand"><LifeBuoy/> relaydesk</Link><span><ShieldCheck size={15}/> Secure customer support</span></header>
      <section className="customer-panel">
        {!ticket ? <>
          <div className="customer-intro"><small>CUSTOMER SUPPORT</small><h1>How can we help?</h1><p>Send your request to the support team. You can return later to follow up using your private ticket access details.</p></div>
          <form className="customer-form" onSubmit={submit}><div className="honeypot" aria-hidden="true"><label>Leave this field empty<input name="website" tabIndex={-1} autoComplete="off"/></label></div>
            <label>Your name<input required minLength={2} maxLength={160} value={name} onChange={e=>setName(e.target.value)} placeholder="Your full name"/></label>
            <label>Email address<input required type="email" value={email} onChange={e=>setEmail(e.target.value)} placeholder="you@example.com"/></label>
            <label>Subject<input required minLength={1} maxLength={200} value={subject} onChange={e=>setSubject(e.target.value)} placeholder="What do you need help with?"/></label>
            <label>How can we help?<textarea required minLength={1} rows={5} value={description} onChange={e=>setDescription(e.target.value)} placeholder="Describe your request…"/></label>
            <button disabled={busy}>{busy?"Submitting…":"Submit request"} <Send size={16}/></button>
          </form>
          <div className="customer-return"><b>Already submitted a request?</b><form onSubmit={loadExisting}><label>Ticket ID<input name="ticket_id" required placeholder="Paste your ticket ID"/></label><label>Private access token<input name="access_token" required placeholder="Paste your private access token"/></label><button className="secondary" disabled={busy}>View my ticket <ArrowLeft size={15}/></button></form></div>
        </> : <>
          <button className="customer-back" onClick={()=>{setTicket(null);setToken("");setMessages([]);setConfirmation("");}}><ArrowLeft size={15}/> Back to support</button>
          <div className="customer-intro"><small>YOUR SUPPORT REQUEST</small><h1>{ticket.subject}</h1><p>Ticket ID: {ticket.id} · <span className={`status ${ticket.status}`}>{ticket.status.replaceAll("_"," ")}</span></p></div>
          {confirmation&&<div className="token-warning"><b>Keep your private access token</b><p>{confirmation}</p><code>{ticket.id}</code><button onClick={()=>navigator.clipboard?.writeText(ticket.id)}>Copy ticket ID</button><code>{token}</code><button onClick={()=>navigator.clipboard?.writeText(token)}>Copy access token</button><small>Anyone with this token can view and reply to this ticket. Keep it private.</small></div>}
          <div className="customer-conversation"><article><b>Your request</b><p>{ticket.description}</p></article>{messages.map(message=><article key={message.id}><b>{message.author_name??"Support team"}</b><p>{message.body}</p><small>{new Date(message.created_at).toLocaleString()}</small></article>)}</div>
          {![ "resolved", "closed" ].includes(ticket.status) ? <form className="customer-reply" onSubmit={sendReply}><label>Send a reply<textarea rows={3} required value={reply} onChange={e=>setReply(e.target.value)} placeholder="Write a message to the support team…"/></label><button disabled={busy||!reply.trim()}>Send reply <Send size={15}/></button></form> : <p className="customer-closed">This request is marked {ticket.status}. It is no longer accepting replies.</p>}
        </>}
        {error&&<p className="customer-error" role="alert">{error}</p>}
      </section>
      <footer className="customer-footer">Powered by RelayDesk</footer>
    </main>
  );
}
