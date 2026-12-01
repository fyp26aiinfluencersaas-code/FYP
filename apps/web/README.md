# apps/web

Next.js frontend. Right now it is the clickable prototype from `docs/frontend.md`: 8 screens on mock data, glassmorphism UI.

## Run

```
cd apps/web
pnpm install
pnpm dev            # http://localhost:3000
pnpm lint && pnpm typecheck && pnpm build
```

Mocks are on unless `NEXT_PUBLIC_USE_MOCKS=false`. See `.env.example`.

## Supabase sign-in and onboarding

The live app uses Supabase email/password or Google sign-in with PKCE. The API
verifies each access token; it owns profile storage. New users are routed to
onboarding until their profile is saved. Returning users go to the dashboard.
Missing Supabase configuration blocks login rather than entering the prototype.

1. Create a Supabase project and enable email/password under Authentication.
2. Set the auth Site URL to `http://localhost:3000` and add
   `http://localhost:3000/auth/callback` and
   `http://localhost:3000/auth/callback?next=**` to allowed Redirect URLs. Use exact
   production URLs when deploying. This app forwards a local `next` path during
   OAuth and rejects external destinations.
3. Use asymmetric JWT signing keys (ES256 or RS256). The backend intentionally
   rejects legacy HS256 and anonymous-user tokens.
4. Configure `apps/web/.env.local` (the existing variable also accepts a public
   publishable key):

   ```dotenv
   NEXT_PUBLIC_USE_MOCKS=false
   NEXT_PUBLIC_API_BASE_URL=
   NEXT_PUBLIC_SUPABASE_URL=https://YOUR_PROJECT.supabase.co
   NEXT_PUBLIC_SUPABASE_ANON_KEY=YOUR_PUBLIC_PUBLISHABLE_OR_ANON_KEY
   ```

5. Add `SUPABASE_URL=https://YOUR_PROJECT.supabase.co` to the root `.env`, preserving
   the existing `DATABASE_URL` and `REDIS_URL`. Supabase Auth can be used with the
   existing local PostgreSQL database; moving profile storage to hosted Supabase
   is a separate configuration step. Never use a service-role/secret key in the
   browser.
6. For Google sign-in, create a Google OAuth web client, register the Supabase
   callback shown by its Google provider settings in Google Cloud, and enter the
   Google client ID and secret in Supabase. The Google secret stays in Supabase.
7. Restart with `make dev` from the repository root. Open `/login`, enter an email
   and password and click **Create account with this email**. With email confirmation
   enabled, open the confirmation in the same browser that started signup (PKCE).
8. Complete onboarding, save, and confirm the dashboard loads. Reload and sign
   out/in: the saved profile should remain. In Supabase Authentication > Users,
   confirm the account exists. Repeat with Google after its provider is configured.

Email delivery and provider credentials are dashboard prerequisites, not mocked by
the live app. Instagram connection uses a separate Meta Unified Login approval after Supabase
sign-in. See `apps/api/README.md` for Meta settings, HTTPS testing, and account
selection. Leaving the browser API URL empty uses the Next same-origin API proxy.

## Sign-in

With mocks on, every sign-in button goes straight in. With `NEXT_PUBLIC_USE_MOCKS=false`, set `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` and `NEXT_PUBLIC_API_BASE_URL` (for example `http://localhost:8000`).

- Google and email sign-in use Supabase Auth with the PKCE flow. Supabase sends the browser back to `/auth/callback`, which swaps the code for a session.
- In Supabase, add `http://localhost:3000/auth/callback` and your deployed `/auth/callback` to Authentication > URL Configuration > Redirect URLs, and turn on the Google provider.
- Every API call sends `Authorization: Bearer <access token>`. The API checks it. The guard on app pages only sends signed-out visitors to `/login`.

## API types

Types come from the API (rules.md 4.5). After changing a Pydantic schema, from the repo root:

```
PYTHONPATH=apps/api:. uv run python apps/api/scripts/export_openapi.py apps/web/openapi.json
pnpm --filter @fyp/web gen:api
```

CI fails if either file is out of date.

## How it is put together

| Path | What |
|---|---|
| `src/app/(auth)/login`, `src/app/(app)/*` | Routes. Pages are thin Server Components |
| `src/components/<feature>/` | Feature components (dashboard, dna, studio, editor, variants, comments, reports) |
| `src/components/ui/` | Shared primitives: glass card, button, badge, form fields, loading/empty/error states, job progress |
| `src/lib/api/` | `schema.d.ts` (generated from `openapi.json`, never edit), `types.ts` (aliases of it), `planned-types.ts` (screens with no endpoint yet), `client.ts` (one fetch client, adds the sign-in token), `hooks.ts` (one TanStack Query hook per resource) |
| `src/lib/auth/` | Supabase Auth in the browser |
| `src/lib/mocks/` | MSW handlers and realistic fixtures (Roman Urdu comments, mixed captions) |
| `src/app/globals.css` | Design tokens (`@theme`) and the `glass` / `glass-inset` utilities |

## Reviewing states

The sidebar has a **Mock data** switch: Normal, Slow, Empty, Error. Use it to check that every screen has loading, empty and error states.

In mock mode a page can reload itself once soon after a first visit or a hard refresh. MSW does this on purpose until its worker controls the page, and it goes away with `NEXT_PUBLIC_USE_MOCKS=false`.

## When the backend arrives

1. Replace `src/lib/api/types.ts` with types generated by `openapi-typescript` from the FastAPI schema.
2. Delete the MSW handler for each endpoint as it ships.
3. Swap the mocked login, Instagram connect and upload for Supabase Auth, the OAuth redirect and a presigned R2 upload.

## Tests

```
pnpm test        # Vitest and Testing Library, next to the code as *.test.tsx
pnpm test:e2e    # Playwright flows in tests/, against the MSW mocks
```

First run of Playwright needs `pnpm --filter @fyp/web exec playwright install chromium`. To use an installed Chrome instead, set `PLAYWRIGHT_CHANNEL=chrome`.
