/* StackFee — privacy-friendly, cookie-free page views and affiliate-link click events.
 *
 * 1) Vercel Web Analytics (first-party script served by our host at /_vercel/insights/script.js):
 *    no cookies, no localStorage, no fingerprinting, no cookie banner.
 * 2) Affiliate clicks: any <a data-affiliate="..." data-source="..."> click pushes an
 *    'affiliate_click' event to window.dataLayer (GTM-style) and queues the same event for
 *    Vercel Web Analytics (window.va('event', { name, data })).
 * Nothing here changes, blocks or rewrites an affiliate URL or its parameters. */
(function () {
  'use strict';
  if (typeof window === 'undefined' || typeof document === 'undefined') return;

  window.va = window.va || function () { (window.vaq = window.vaq || []).push(arguments); };
  window.dataLayer = window.dataLayer || [];

  try {
    var already = (typeof document.querySelector === 'function')
      ? document.querySelector('script[src="/_vercel/insights/script.js"]')
      : null;
    if (!already && document.head && typeof document.createElement === 'function' && typeof document.head.appendChild === 'function') {
      var s = document.createElement('script');
      s.src = '/_vercel/insights/script.js';
      s.defer = true;
      document.head.appendChild(s);
    }
  } catch (e) { /* never break the page */ }

  if (typeof document.addEventListener !== 'function') return;
  document.addEventListener('click', function (ev) {
    var a = ev && ev.target && ev.target.closest ? ev.target.closest('a[data-affiliate]') : null;
    if (!a) return;
    var affiliate = a.getAttribute('data-affiliate') || '';
    var source = a.getAttribute('data-source') || '';
    if (!affiliate) return;
    var payload = { affiliate: affiliate, source: source };
    try { window.dataLayer.push({ event: 'affiliate_click', affiliate: affiliate, source: source }); } catch (e) { /* ignore */ }
    try { window.va('event', { name: 'affiliate_click', data: payload }); } catch (e) { /* ignore */ }
  }, true);
})();
