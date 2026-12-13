import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

export const ACCESS_COOKIE = "relaydesk_access_token";
const API = process.env.API_BASE_URL ?? "http://localhost:8000";

export async function proxyToApi(
  req: NextRequest,
  path: string,
  method: "GET" | "POST" | "PATCH" = "GET",
) {
  const isPublicPortal = path.startsWith("/public/");
  const isPublicAuth = [
    "/auth/verify-email",
    "/auth/resend-verification",
    "/auth/forgot-password",
    "/auth/reset-password",
  ].includes(path);
  const token = (await cookies()).get(ACCESS_COOKIE)?.value;
  if (!isPublicPortal && !isPublicAuth && !token) {
    return NextResponse.json({ detail: "Not authenticated" }, { status: 401 });
  }

  const url = new URL(path, API);
  url.search = req.nextUrl.search;
  const headers = new Headers();
  if (token && !isPublicPortal && !isPublicAuth) headers.set("Authorization", `Bearer ${token}`);
  const ticketAccessToken = req.headers.get("x-ticket-access-token");
  if (isPublicPortal && ticketAccessToken) {
    headers.set("X-Ticket-Access-Token", ticketAccessToken);
  }

  let body: string | undefined;
  if (method !== "GET") {
    headers.set("Content-Type", "application/json");
    body = await req.text();
  }

  try {
    const response = await fetch(url, { method, headers, body, cache: "no-store" });
    return new NextResponse(await response.text(), {
      status: response.status,
      headers: {
        "Content-Type": response.headers.get("content-type") ?? "application/json",
        "Cache-Control": "no-store",
      },
    });
  } catch {
    return NextResponse.json(
      { detail: "RelayDesk API unavailable. Check that the backend is running." },
      { status: 502 },
    );
  }
}
