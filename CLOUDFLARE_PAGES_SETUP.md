# Cloudflare setup for docs.matteoserafino.com/plothero

The GitHub Actions workflow (`.github/workflows/docs.yml`) builds the MkDocs
site and deploys it via `wrangler` to a Cloudflare Worker with static assets
(`wrangler.toml`, project name `plothero-docs`) on every push to `main`.

Note: this is **not** classic Cloudflare Pages. The dashboard's "Upload
assets" flow now creates a Workers-with-static-assets deployable instead —
that's why an earlier version of this doc (and the `cloudflare/pages-action`
step it described) didn't work: the Pages API can't see Workers projects.
A few one-time steps still need to happen outside of this repo.

## 1. Get an API token and Account ID

- **Account ID**: click into the `plothero-docs` project in the dashboard
  and copy it from the URL (`dash.cloudflare.com/<ACCOUNT_ID>/...`) — don't
  use the ID shown on a generic overview page, it can differ if your login
  has more than one Cloudflare account.
- **API token**: My Profile → API Tokens → Create Token → Custom Token →
  permission `Account > Workers Scripts > Edit`, scoped to that account.

## 2. Add them as GitHub repo secrets

Run these yourself (they'll prompt for the value, so the token never gets
pasted into chat):

```
gh secret set CLOUDFLARE_API_TOKEN --repo matteo-serafino/plothero
gh secret set CLOUDFLARE_ACCOUNT_ID --repo matteo-serafino/plothero
```

## 3. Add the custom domain

In the `plothero-docs` project → Settings → Domains & Routes (or Triggers) →
Custom Domains → add `docs.matteoserafino.com`. Since the
`matteoserafino.com` zone is already on Cloudflare, the DNS record gets
created automatically.

The build now deploys plothero's docs under a `plothero/` subpath (see the
`--site-dir site/plothero` build step and `wrangler.toml`'s
`[assets] directory = "./site"`), so this same domain and Worker can later
host other projects side by side — build each into its own `site/<project>/`
folder and they'll be served at `docs.matteoserafino.com/<project>/`. There's
currently nothing served at the domain root (`/`); add a landing page or
redirect there once a second project exists.

## 4. Trigger the deploy

Once the secrets are set, either push to `main` again or run:

```
gh workflow run docs.yml --repo matteo-serafino/plothero
```
