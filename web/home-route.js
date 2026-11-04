/* Preserve bookmarked example-workspace routes after introducing the homepage. */
(() => {
  const routes = new Set(['dashboard','overview','quotes','inventory','purchasing','payments','invoice','value','market','supplier','procedure','onboarding','intake','reconciliation','underpayments','rebates','treatments']);
  if (routes.has(location.hash.slice(1))) location.replace('/demo.html' + location.hash);
})();
