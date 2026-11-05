# DrugTreasury visual identity

The pilot uses one identity across the company homepage, access/entry guides, fictional demo and authenticated workspace: white surfaces, navy type, blue actions, Newsreader headings/wordmark and IBM Plex Sans controls/body text. Green, amber and red are reserved for meaningful financial or validation statuses, not separate brands.

`web/brand.css` is the canonical palette and shared local-font declarations. Public styles import `/brand.css`; `hosted/src/styles.css` imports the same source at build time and maps semantic Tailwind tokens onto it. Both static export and local clinic routes serve the stylesheet. The hosted build bundles the same local fonts, without Google Fonts requests. Keep component layout appropriate to its purpose; common branding does not require identical homepage and data-entry layouts.

Do not reintroduce the earlier ivory/forest-green hosted theme. Change shared identity values here once, then verify homepage, demo, login and a signed-in workspace at desktop and narrow widths. Financial status colors must remain distinct and labeled in text. This change does not alter calculations, permissions or account data.
