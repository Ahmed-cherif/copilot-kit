# Front end design — one web client, three screens, no ceremony

Stack: **TypeScript, React 19 + Vite, TanStack Query, Zod** for runtime payload validation, plain CSS with
design tokens. No component framework: six components cover the product, and a weak model can hold six.

## 1. Screens and routes

| Route | Screen | Primary action | Empty state |
|---|---|---|---|
| `/` | **Intake** — one textarea, one button | submit free text | three example requests as chips |
| `/r/:id` | **Request** — status timeline, question card, dossier | answer / approve / reject | "waiting for validation" skeleton |
| `/approvals` | **My approvals** — queue with SLA age | open, approve, reject with reason | "nothing waiting for you" |
| `/admin` | **Control room** — KPIs, funnel, natural-language question box | ask a question, export | charts with a "no data yet" baseline |
| `/admin/policy` | **Policy explorer** — decision points, bundle revision | view diff between revisions | — |

Mobile is the default viewport: 360 px wide, 44 px targets, the question card above the fold.

## 2. Component tree (the whole thing)

```
<App>
 ├─ <AuthGate>                     OIDC PKCE; silent renew; role-based route guard
 ├─ <Layout>                       header (tenant, user, language), skip-link, main
 │   ├─ <IntakeBox>                textarea + examples + submit + error line
 │   ├─ <Timeline status=…>        received → validated → running → awaiting approval → done
 │   ├─ <QuestionCard>             the ONE grouped question (≤5 fields) + default disclosure
 │   ├─ <DossierTable>             sections; every number is a <Cite> with popover → branch evidence
 │   ├─ <ApprovalBar>              approve / reject + reason select + packet hash shown
 │   └─ <KpiPanel>                 metric cards + one chart + the text-to-SQL answer
 └─ <Toast>                        one message, one action, never a modal
```

## 3. State

| Kind | Tool | Rule |
|---|---|---|
| Server state | TanStack Query | `staleTime` 30 s; `refetchOnWindowFocus` only on `/r/:id` |
| Live execution | SSE (`EventSource`) | append to the timeline; fall back to 3 s polling on error |
| Form state | local `useState` | no global store for a textarea |
| Auth | in-memory token + refresh in httpOnly cookie | never `localStorage` for tokens |
| Language | URL prefix + `Intl` | `fr` default, `en`, `ar` (RTL) |

Optimistic updates only for approve/reject; everything else waits for the server, because a wrong
"approved" badge is a trust incident.

## 4. API client

```ts
const Envelope = z.object({ error: z.object({ code: z.string(), message: z.string() }) });
async function api<T>(path: string, init: RequestInit & {schema: z.ZodType<T>}): Promise<T> {
  const res = await fetch(`/api/v1${path}`, {
    ...init,
    headers: { "content-type": "application/json", "x-request-id": crypto.randomUUID(), ...init.headers },
  });
  const body = await res.json();
  if (!res.ok) throw new ApiError(Envelope.parse(body).error, res.status);
  return init.schema.parse(body);          // the contract is validated at the boundary
}
```

One client, one error type, one retry policy (GET only, twice, exponential).

## 5. Internationalisation and RTL

Strings in `locales/{fr,en,ar}.json`; no concatenation, no plurals-by-hand (`Intl.PluralRules`); dates
and numbers through `Intl.DateTimeFormat` / `NumberFormat`; CSS uses logical properties
(`margin-inline-start`, `padding-inline-end`) so Arabic mirrors without a second stylesheet; icons that
carry direction are flipped with `[dir="rtl"] .chevron { transform: scaleX(-1) }`.

## 6. Accessibility (WCAG 2.2 AA is the acceptance bar)

- 4.5:1 contrast for text, 3:1 for large text and focus rings; visible focus everywhere.
- Every input has a label; errors use `aria-describedby` and are announced.
- The SSE status line is `aria-live="polite"` — screen readers hear progress without interruption.
- Reason codes are text, never colour-only: `reject (policy: role_capability)`.
- Keyboard path: submit → question → approve, with no mouse; skip-link to main.
- Test: axe-core in CI, zero serious issues; one manual screen-reader pass per release.

## 7. Performance budgets

| Metric | Budget | Measured by |
|---|---|---|
| First contentful paint | ≤ 1.2 s on 4G | Lighthouse CI |
| JS shipped (gzip) | ≤ 120 KB | build report |
| Interaction to next paint | ≤ 200 ms | field data |
| Dossier render (200 rows) | ≤ 100 ms | React profiler |

No charting library heavier than 40 KB gzip; if it exceeds it, ship an SVG the server renders.

## 8. Error, empty and partial states (the states teams forget)

| State | UI |
|---|---|
| 401 | silent renew → if it fails, redirect to IdP with `return_to` |
| 403 `tenant_scope` | "This request belongs to another organisation" (no ids shown) |
| 422 `gate_rejected` | the reason code + what to change, in the user's language |
| 429 | "Too many requests — retrying in Ns", button disabled with countdown |
| 503 `engine_unavailable` | banner "decisions paused — nothing was executed", retry, status page link |
| partial dossier | degraded branch marked `unavailable`, the rest renders; export warns |
| empty approvals | illustration + "you're clear" (not a spinner) |

## 9. Build and delivery

`vite build` → static assets to the CDN; the API is same-origin behind one ingress (`/` static, `/api`
proxy) so there is no CORS surface in production. CSP `default-src 'none'; script-src 'self';
style-src 'self'; connect-src 'self'; img-src 'self' data:`; `frame-ancestors 'none'`. Source maps
uploaded to the error tracker, never served.

A working 300-line reference of the Intake + Request + Approvals screens ships as
`examples/web/index.html` — same JSON API, no build step, so the design can be demonstrated before the
React app exists.
