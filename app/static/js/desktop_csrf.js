/* Add session CSRF tokens only to same-origin unsafe requests. */
(() => {
  const token = document.querySelector('meta[name="ippliap-csrf"]')?.content;
  if (!token) return;
  const original = window.fetch.bind(window);
  window.fetch = (input, init) => {
    const req = new Request(input, init);
    if (new URL(req.url).origin === location.origin && !['GET','HEAD','OPTIONS'].includes(req.method.toUpperCase())) {
      const headers = new Headers(req.headers);
      headers.set('X-CSRF-Token', token);
      return original(new Request(req, {headers}));
    }
    return original(req);
  };
})();
