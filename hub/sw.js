/* 허브 PWA 서비스워커
 * 전략: network-first (온라인에서는 항상 최신 오디오·news.json·index.html을 받고,
 *       그 응답을 캐시에 덮어씀) → 네트워크 실패 시에만 캐시 폴백.
 * 범위: ./ (/us-top15-perps/hub/) — 같은 origin이면서 scope 안의 GET 요청만 처리.
 * 비-GET 요청과 cross-origin 요청(외부 날씨·환율 API, 폰트 등)은 건드리지 않는다.
 */
const CACHE = "hub-pwa-v1";
const PRECACHE = [
  "./",
  "./manifest.webmanifest",
  "./icons/icon-192.png",
  "./icons/icon-512.png"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll(PRECACHE))
      .catch(() => {})
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(
        keys.filter((key) => key.startsWith("hub-pwa-") && key !== CACHE)
            .map((key) => caches.delete(key))
      ))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;

  let url;
  try { url = new URL(req.url); } catch (e) { return; }
  if (url.origin !== self.location.origin) return;

  const scopePath = new URL(self.registration.scope).pathname;
  if (url.pathname.indexOf(scopePath) !== 0) return;

  // Range 요청(오디오 부분 재생)은 브라우저 기본 처리에 맡긴다.
  if (req.headers.has("range")) return;

  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() =>
          caches.match(req, { ignoreSearch: true })
            .then((hit) => hit || caches.match("./"))
            .then((hit) => hit || new Response(
              "<!doctype html><meta charset=\"utf-8\"><title>허브</title><p style=\"font-family:sans-serif;padding:24px\">오프라인 상태입니다. 연결이 돌아오면 다시 열어 주세요.</p>",
              { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } }
            ))
        )
    );
    return;
  }

  event.respondWith(
    fetch(req)
      .then((res) => {
        // 정상 200 응답만 캐시(206 Partial, opaque 등 제외)
        if (res && res.status === 200 && res.type === "basic") {
          const copy = res.clone();
          caches.open(CACHE).then((cache) => cache.put(req, copy)).catch(() => {});
        }
        return res;
      })
      .catch(() =>
        caches.match(req, { ignoreSearch: true })
          .then((hit) => hit || Promise.reject(new Error("offline")))
      )
  );
});
