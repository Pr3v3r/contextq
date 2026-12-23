import { auth } from "@/auth";
import { NextRequest } from "next/server";

export function sameSite(req: NextRequest) {
  const origin = req.headers.get("origin");
  return !origin || origin === new URL(process.env.AUTH_URL || req.url).origin;
}

export async function forward(req: NextRequest, path: string, limit = 0) {
  const user = (await auth())?.user?.id;
  if (!user) return Response.json({ error: "Sign in again" }, { status: 401 });
  if (!sameSite(req)) return new Response(null, { status: 403 });
  const token = process.env.SERVICE_TOKEN;
  const base = process.env.FASTAPI_URL;
  if (!base || !token)
    return Response.json({ error: "Backend unavailable" }, { status: 503 });
  const headers = new Headers({
    Authorization: "Bearer " + token,
    "X-Owner": user,
  });
  let body: ArrayBuffer | undefined;
  if (limit) {
    const size = Number(req.headers.get("content-length"));
    if (!size || size > limit)
      return Response.json(
        { error: "Check the file or question size." },
        { status: 413 },
      );
    body = await req.arrayBuffer();
    if (body.byteLength > limit) return new Response(null, { status: 413 });
    headers.set("content-type", req.headers.get("content-type") || "");
  }
  try {
    const result = await fetch(base + path, {
      method: req.method,
      headers,
      body,
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(90000),
    });
    return new Response(result.body, {
      status: result.status,
      headers: {
        "Content-Type":
          result.headers.get("content-type") || "application/json",
        "Cache-Control": "private, no-store",
        "X-Accel-Buffering": "no",
      },
    });
  } catch {
    return Response.json(
      { error: "Backend unavailable. Try again shortly." },
      { status: 503 },
    );
  }
}
