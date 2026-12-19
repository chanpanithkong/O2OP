import { NextRequest, NextResponse } from "next/server";

const LOCALES = new Set(["en", "km", "zh"]);

export function middleware(req: NextRequest) {
  const { pathname } = req.nextUrl;
  const seg = pathname.split("/")[1];
  if (LOCALES.has(seg)) {
    const rest = pathname.slice(seg.length + 1) || "/";
    const url = req.nextUrl.clone();
    url.pathname = rest;
    const res = NextResponse.rewrite(url);
    res.cookies.set("kso_locale", seg, { path: "/", maxAge: 60 * 60 * 24 * 365 });
    return res;
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!api|_next/static|_next/image|favicon.ico).*)"],
};
