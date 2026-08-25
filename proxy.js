import { NextResponse } from "next/server";
import { SESSION_COOKIE, decodeSession } from "@/lib/auth";

export function proxy(request) {
  const raw = request.cookies.get(SESSION_COOKIE)?.value;
  const session = decodeSession(raw);

  if (!session || session.role !== "admin") {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("redirect", request.nextUrl.pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/admin", "/admin/:path*"],
};
