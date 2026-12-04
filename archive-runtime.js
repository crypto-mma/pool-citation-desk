/* Only the GitHub Pages build loads this file. The WSGI app keeps its native API. */
(() => {
  "use strict";
  const root = new URL("./", document.currentScript.src);
  const nativeFetch = window.fetch.bind(window);
  const response = (status, kind, en, ko) => new Response(
    JSON.stringify({kind, message: en, messages: {en, ko}, sources: []}),
    {status, headers: {"Content-Type": "application/json; charset=utf-8"}}
  );
  window.poolDeskHosting = Object.freeze({mode: "archive", live: false});
  window.poolDeskFetch = (input, init = {}) => {
    const url = new URL(input instanceof Request ? input.url : input, document.baseURI);
    if (url.origin !== root.origin || !url.pathname.startsWith(root.pathname)) return nativeFetch(input, init);
    const path = url.pathname.slice(root.pathname.length);
    if (path === "api/cases") return nativeFetch(new URL("data/cases.json", root), init);
    if (path !== "api/check") return nativeFetch(input, init);
    const mode = url.searchParams.get("mode");
    if (mode === "live") return Promise.resolve(response(503, "archive_only",
      "This deployment serves recorded observations. No live request was made.", "이 데모는 저장된 풀 관측을 보여줍니다."));
    const address = (url.searchParams.get("address") || "").trim();
    if (mode !== "saved" || !/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(address)) {
      return Promise.resolve(response(400, "invalid", "Choose a recorded Solana pool address.", "기록된 Solana 풀 주소를 선택해 주세요."));
    }
    return nativeFetch(new URL("data/check/" + address + ".json", root), init).then(result =>
      result.status === 404
        ? response(404, "unlisted", "This address has no recorded observation in this archive.", "이 주소의 저장된 관측이 없습니다.")
        : result
    );
  };
})();
