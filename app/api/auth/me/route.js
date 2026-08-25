import { NextResponse } from "next/server";
import { SESSION_COOKIE, decodeSession } from "@/lib/auth";

export async function GET(request) {
  const raw = request.cookies.get(SESSION_COOKIE)?.value;
  const session = decodeSession(raw);
  if (!session) return NextResponse.json({ authenticated: false });
  return NextResponse.json({ authenticated: true, ...session });
}
