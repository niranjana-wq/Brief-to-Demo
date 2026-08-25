import { NextResponse } from "next/server";
import { validateCredentials, encodeSession, SESSION_COOKIE } from "@/lib/auth";

export async function POST(request) {
  let body;
  try {
    body = await request.json();
  } catch (e) {
    return NextResponse.json({ ok: false, error: "Invalid request." }, { status: 400 });
  }

  const user = validateCredentials(body?.email, body?.password);
  if (!user) {
    return NextResponse.json({ ok: false, error: "Invalid email or password." }, { status: 401 });
  }

  const res = NextResponse.json({ ok: true, email: user.email, role: user.role });
  res.cookies.set(SESSION_COOKIE, encodeSession(user), {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 60 * 60 * 8, // 8 hours
  });
  return res;
}
