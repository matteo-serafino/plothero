// Entry point of the docs Worker. Static pages are served by the assets
// binding; only /api/* reaches this script (assets.run_worker_first).
import { cleanup, handlePost } from "./waitlist.mjs";

export default {
  async fetch(request, env) {
    const { pathname } = new URL(request.url);
    if (pathname === "/api/waitlist") return handlePost(request, env, new Date());
    return new Response("Not found", { status: 404 });
  },

  async scheduled(_controller, env) {
    await cleanup(env, new Date());
  },
};
