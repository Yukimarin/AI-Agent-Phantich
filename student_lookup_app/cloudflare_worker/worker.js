/**
 * Cloudflare Worker Proxy siêu nhẹ cho Cổng Tra cứu Học tập Sinh viên (Rikkei x PTIT).
 * Mục đích: giữ bí mật LMS_TOKEN ở biến môi trường Cloudflare, xử lý CORS và cache 5 phút
 * để web static (Cloudflare Pages / Vercel / GitHub nội bộ) gọi realtime LMS AI không cần backend nặng.
 *
 * Endpoints:
 *   GET /api/live/course-class?id=<courseClassId>
 *   GET /api/live/class?classId=<classId>
 */

const LMS_API_URL = "https://lmsapi.rikkeiedu.com/v1/mcp/analytics";
const CACHE_TTL_SECONDS = 300; // 5 phút tránh lỗi rate limit 429

function corsHeaders(request, env) {
  const origin = request.headers.get("Origin") || "*";
  const allowed = (env.ALLOWED_ORIGIN || "*").trim();
  const allowOrigin = allowed === "*" ? "*" : (origin === allowed ? origin : allowed);
  return {
    "Access-Control-Allow-Origin": allowOrigin,
    "Access-Control-Allow-Methods": "GET, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Vary": "Origin",
  };
}

async function callLmsTool(toolName, args, token) {
  const res = await fetch(LMS_API_URL, {
    method: "POST",
    headers: {
      "Authorization": `Bearer ${token}`,
      "Content-Type": "application/json",
      "Accept": "application/json, text/event-stream",
    },
    body: JSON.stringify({
      jsonrpc: "2.0",
      id: Date.now(),
      method: "tools/call",
      params: { name: toolName, arguments: args },
    }),
  });

  if (!res.ok) {
    throw new Error(`LMS HTTP ${res.status}`);
  }
  const rpc = await res.json();
  if (rpc.error) {
    throw new Error(JSON.stringify(rpc.error));
  }
  const text = rpc?.result?.content?.[0]?.text || "";
  if (!text) {
    throw new Error("LMS trả về phản hồi rỗng");
  }
  return JSON.parse(text);
}

export default {
  async fetch(request, env, ctx) {
    const headers = corsHeaders(request, env);
    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers });
    }
    if (request.method !== "GET") {
      return new Response(JSON.stringify({ error: "Method Not Allowed" }), {
        status: 405,
        headers: { ...headers, "Content-Type": "application/json; charset=utf-8" },
      });
    }

    if (!env.LMS_TOKEN) {
      return new Response(JSON.stringify({ error: "Thiếu biến mật LMS_TOKEN trên Cloudflare Worker" }), {
        status: 500,
        headers: { ...headers, "Content-Type": "application/json; charset=utf-8" },
      });
    }

    const url = new URL(request.url);
    let toolName = "";
    let args = {};
    if (url.pathname === "/api/live/course-class") {
      const id = (url.searchParams.get("id") || "").trim();
      if (!id) {
        return new Response(JSON.stringify({ error: "Thiếu tham số id (courseClassId)" }), {
          status: 400,
          headers: { ...headers, "Content-Type": "application/json; charset=utf-8" },
        });
      }
      toolName = "lms_course_class_statistics";
      args = { courseClassId: id };
    } else if (url.pathname === "/api/live/class") {
      const classId = (url.searchParams.get("classId") || "").trim();
      if (!classId) {
        return new Response(JSON.stringify({ error: "Thiếu tham số classId" }), {
          status: 400,
          headers: { ...headers, "Content-Type": "application/json; charset=utf-8" },
        });
      }
      toolName = "lms_list_course_classes";
      args = { classId };
    } else {
      return new Response(JSON.stringify({ ok: true, service: "rikkei-lms-proxy" }), {
        status: 200,
        headers: { ...headers, "Content-Type": "application/json; charset=utf-8" },
      });
    }

    const cache = caches.default;
    const cacheKey = new Request(url.toString(), { method: "GET" });
    const cached = await cache.match(cacheKey);
    if (cached) {
      const out = new Response(cached.body, cached);
      Object.entries(headers).forEach(([k, v]) => out.headers.set(k, v));
      out.headers.set("X-Proxy-Cache", "HIT");
      return out;
    }

    try {
      const data = await callLmsTool(toolName, args, env.LMS_TOKEN);
      const response = new Response(JSON.stringify(data), {
        status: 200,
        headers: {
          ...headers,
          "Content-Type": "application/json; charset=utf-8",
          "Cache-Control": `public, max-age=${CACHE_TTL_SECONDS}`,
          "X-Proxy-Cache": "MISS",
        },
      });
      ctx.waitUntil(cache.put(cacheKey, response.clone()));
      return response;
    } catch (err) {
      return new Response(JSON.stringify({ error: err.message || String(err) }), {
        status: 502,
        headers: { ...headers, "Content-Type": "application/json; charset=utf-8" },
      });
    }
  },
};
