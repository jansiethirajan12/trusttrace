import { NextResponse, type NextRequest } from "next/server";
import { SESSION_COOKIE } from "@/lib/server-api";

/** Sends visitors without a session to the login page. This is only for comfort: the API checks every request itself. */
export function proxy(request: NextRequest) {
  if (request.cookies.has(SESSION_COOKIE)) return NextResponse.next();
  const login = new URL("/login", request.url);
  login.searchParams.set("next", request.nextUrl.pathname + request.nextUrl.search);
  return NextResponse.redirect(login);
}

export const config = { matcher: ["/((?!login|session|api|_next|favicon.ico|icon).*)"] };
