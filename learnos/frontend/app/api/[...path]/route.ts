import { NextRequest, NextResponse } from "next/server";

const getBackendUrl = () => process.env.BACKEND_INTERNAL_URL || "http://localhost:8000";

async function proxyRequest(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  const targetPath = path.join("/");
  const search = req.nextUrl.search || "";
  const targetUrl = `${getBackendUrl()}/api/${targetPath}${search}`;

  const headers = new Headers();
  const contentType = req.headers.get("content-type");
  if (contentType) headers.set("content-type", contentType);
  const cookie = req.headers.get("cookie");
  if (cookie) headers.set("cookie", cookie);
  const auth = req.headers.get("authorization");
  if (auth) headers.set("authorization", auth);

  const hasBody = req.method !== "GET" && req.method !== "HEAD";
  const body = hasBody ? await req.arrayBuffer() : undefined;

  try {
    const backendRes = await fetch(targetUrl, {
      method: req.method,
      headers,
      body,
      redirect: "manual",
    });

    const resHeaders = new Headers();
    const resContentType = backendRes.headers.get("content-type");
    if (resContentType) resHeaders.set("content-type", resContentType);

    const setCookies =
      typeof backendRes.headers.getSetCookie === "function"
        ? backendRes.headers.getSetCookie()
        : [];
    for (const c of setCookies) {
      resHeaders.append("set-cookie", c);
    }
    if (setCookies.length === 0) {
      const singleSetCookie = backendRes.headers.get("set-cookie");
      if (singleSetCookie) resHeaders.append("set-cookie", singleSetCookie);
    }

    if (backendRes.status === 204) {
      return new NextResponse(null, { status: 204, headers: resHeaders });
    }

    const resBody = await backendRes.arrayBuffer();
    return new NextResponse(resBody, {
      status: backendRes.status,
      headers: resHeaders,
    });
  } catch (err) {
    return NextResponse.json(
      { detail: `Backend unreachable at ${getBackendUrl()}: ${String(err)}` },
      { status: 502 }
    );
  }
}

export const GET = proxyRequest;
export const POST = proxyRequest;
export const PUT = proxyRequest;
export const PATCH = proxyRequest;
export const DELETE = proxyRequest;

