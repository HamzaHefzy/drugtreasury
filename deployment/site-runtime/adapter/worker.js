import nitro from './nitro/index.mjs';
import { publicPaths } from './public-paths.js';
const publicFiles = new Set(publicPaths);
const appRoute = (path) => path === '/app' || path.startsWith('/app/') || path === '/login' || path === '/reset-password';
export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (['/signin-with-chatgpt','/signout-with-chatgpt','/callback'].includes(url.pathname)) return new Response('Sites dispatch handles this route', {status:404});
    if (url.pathname === '/signup') return new Response('Signup route is not implemented in the retained application', {status:404});
    if (appRoute(url.pathname)) {
      const response = await nitro.fetch(request, env, ctx);
      const headers = new Headers(response.headers); headers.set('cache-control','private, no-store');
      return new Response(response.body, {status:response.status,statusText:response.statusText,headers});
    }
    const assetPath = url.pathname === '/' ? '/index.html' : publicFiles.has(url.pathname) ? url.pathname : publicFiles.has(url.pathname+'.html') ? url.pathname+'.html' : url.pathname;
    if (publicFiles.has(assetPath)) {
      if (!env.ASSETS || typeof env.ASSETS.fetch !== 'function') return new Response('Required ASSETS binding unavailable', {status:503});
      url.pathname = assetPath; return env.ASSETS.fetch(new Request(url, request));
    }
    return new Response('Not found', {status:404});
  }
};
