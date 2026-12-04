/* Only the GitHub Pages build loads this file. The WSGI app keeps its native API. */
(() => {
  "use strict";
  const root = new URL("./", document.currentScript.src);
  const nativeFetch = window.fetch.bind(window);
  const response = (status, kind, message) => new Response(
    JSON.stringify({kind, message, sources: []}),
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
      "This deployment serves recorded observations. No live request was made."));
    const address = (url.searchParams.get("address") || "").trim();
    if (mode !== "saved" || !/^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(address)) {
      return Promise.resolve(response(400, "invalid", "Choose a recorded Solana pool address."));
    }
    return nativeFetch(new URL("data/check/" + address + ".json", root), init).then(result =>
      result.status === 404
        ? response(404, "unlisted", "This address has no recorded observation in this archive.")
        : result
    );
  };
})();
