// Cloudflare Workers front for ws-relay.
// Receives the client's WS upgrade and re-originates it to the Cloud Run
// relay, so the carrier sees TLS to workers.dev (or a zero-rated custom
// domain attached to the worker) while the relay stays unchanged.
//
// Deploy: paste into a worker, or `wrangler deploy`. Route a zero-rated
// domain to the worker, then point the client "server"/SNI at that domain
// and keep the WS Host header on the worker hostname.

const RELAY = 'https://ws-relay-ejcq2wwy3a-uc.a.run.app';

export default {
  async fetch(request) {
    const url = new URL(request.url);
    if (request.headers.get('Upgrade') !== 'websocket') {
      return new Response('media relay\n', { status: 200 });
    }
    const upstream = await fetch(RELAY + url.pathname + url.search, {
      headers: { Upgrade: 'websocket' },
    });
    return new Response(null, {
      status: upstream.status,
      webSocket: upstream.webSocket,
    });
  },
};
