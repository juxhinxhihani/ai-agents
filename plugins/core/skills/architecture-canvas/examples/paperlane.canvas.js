// Worked example for the architecture-canvas skill. "Paperlane" is a FICTIONAL app: copy the shape,
// not the facts. The ask it answers: "What happens when a user signs up, pays, or gets a guest pass,
// and then uploads a file? I think chats are independent now, I don't know what projects do, and I
// believe we have one worker with several apps."
const CANVAS = {
  title: 'Paperlane · how it works today',
  eyebrow: 'EXAMPLE · fictional app · read at commit 4c1e9aa · 2026-10-01',
  heading: 'Paperlane: what happens when someone signs up, pays and uploads',
  lede: 'Drawn from the code, not from the docs. Five scenarios, five questions answered.',

  // Top-level grid: person | browser | other companies over backend | database
  //                                  | file storage                 | workers
  // so that every frequent hop is between neighbours.
  zones: [
    { id: 'web', label: 'Browser', sub: 'Next.js app, deployed on Vercel', col: 1, row: 0 },
    { id: 'mid', bare: true, col: 2, row: 0 },                       // a bare zone only stacks other zones
    { id: 'ext', in: 'mid', label: 'Other companies', sub: 'We call them, they call us back', external: true, col: 0, row: 0 },
    { id: 'api', in: 'mid', label: 'Backend functions', sub: 'Convex: queries, mutations, actions, http routes', col: 0, row: 1 },
    { id: 'db', label: 'Database', sub: 'Convex tables (convex/schema.ts)', col: 3, row: 0 },
    { id: 'r2', label: 'File storage', sub: 'Cloudflare R2, bucket paperlane-prod', external: true, col: 2, row: 1 },
    { id: 'modal', label: 'Workers', sub: 'Modal, workspace paperlane', external: true, col: 3, row: 1 },
    { id: 'ingest', in: 'modal', label: 'App: ingest', sub: 'modal deploy workers/ingest.py', col: 0, row: 0 },
    { id: 'render', in: 'modal', label: 'App: render', sub: 'modal deploy workers/render.py', col: 1, row: 0 },
  ],

  nodes: [
    { id: 'user', type: 'actor', label: 'A person', sub: 'Visitor, guest or customer', col: 0, row: 0 },

    { id: 'p_signup', in: 'web', col: 0, row: 0, type: 'actor', label: 'Sign-up page', sub: 'app/(auth)/sign-up/page.tsx', mono: true, code: 'app/(auth)/sign-up/page.tsx', desc: 'The hosted sign-up form of the auth provider, embedded.' },
    { id: 'p_pricing', in: 'web', col: 0, row: 1, type: 'actor', label: 'Pricing page', sub: 'Upgrade button', code: 'app/pricing/page.tsx:38', desc: 'Calls billing.checkout and redirects to the returned Stripe URL.' },
    { id: 'p_pass', in: 'web', col: 0, row: 2, type: 'actor', label: 'Guest pass link', sub: '/pass/[code]', mono: true, code: 'app/pass/[code]/page.tsx', desc: 'Redeems the code on load, then sends the guest to the upload screen.' },
    { id: 'p_upload', in: 'web', col: 0, row: 3, type: 'actor', label: 'Upload dropzone', sub: 'components/Dropzone.tsx', mono: true, code: 'components/Dropzone.tsx:52', desc: 'Asks for an upload URL, PUTs the bytes straight to storage, then calls finalize.' },
    { id: 'p_chat', in: 'web', col: 0, row: 4, type: 'actor', label: 'Chat screen', sub: 'Live query on chats and files', code: 'app/chat/[id]/page.tsx', desc: 'Subscribed to the file row: it re-renders by itself when the status changes.' },

    { id: 'f_ensure', in: 'api', col: 0, row: 0, type: 'harness', label: 'users.ensure', sub: 'mutation, first call after login', code: 'convex/users.ts:12', desc: 'Creates the user row and an empty entitlement the first time a session shows up.' },
    { id: 'f_checkout', in: 'api', col: 0, row: 1, type: 'harness', label: 'billing.checkout', sub: 'action', code: 'convex/billing.ts:20', desc: 'Creates a Stripe Checkout session with the user id in metadata.' },
    { id: 'f_redeem', in: 'api', col: 0, row: 2, type: 'harness', label: 'passes.redeem', sub: 'mutation', code: 'convex/passes.ts:9', desc: 'Marks the pass used and grants a guest entitlement with an expiry date.' },
    { id: 'f_webhook', in: 'api', col: 1, row: 1, type: 'harness', label: 'POST /stripe/webhook', sub: 'http route', code: 'convex/http.ts:31', desc: 'Verifies the signature, handles checkout.session.completed only.' },
    { id: 'g_access', in: 'api', col: 1, row: 3, type: 'guard', label: 'access.require', sub: 'helper every write goes through', code: 'convex/access.ts:5', desc: 'Throws unless the caller has plan pro or guest.' },
    { id: 'f_create', in: 'api', col: 0, row: 3, type: 'harness', label: 'files.createUpload', sub: 'mutation', code: 'convex/files.ts:18', lines: ['inserts: projects, chats, files', 'returns: presigned PUT url'], desc: 'Creates the rows for a new upload and signs a URL the browser can PUT to.' },
    { id: 'f_finalize', in: 'api', col: 0, row: 4, type: 'harness', label: 'files.finalize', sub: 'mutation', code: 'convex/files.ts:64', desc: 'Records the job and schedules the dispatch. Returns at once: the user is not kept waiting.' },
    { id: 'f_dispatch', in: 'api', col: 0, row: 5, type: 'bg', label: 'jobs.dispatch', sub: 'scheduled action, runs after 0 ms', code: 'convex/jobs.ts:14', desc: 'Calls the ingest endpoint with the file key and a callback token.' },
    { id: 'f_callback', in: 'api', col: 1, row: 5, type: 'harness', label: 'POST /jobs/callback', sub: 'http route, bearer token', code: 'convex/http.ts:58', desc: 'The only way workers write back. Patches the file and the job.' },

    { id: 't_users', in: 'db', col: 1, row: 0, type: 'store', label: 'users', sub: 'by authId', code: 'convex/schema.ts:8' },
    { id: 't_ent', in: 'db', col: 0, row: 0, type: 'store', label: 'entitlements', sub: 'one per user', code: 'convex/schema.ts:16', lines: ['plan: none | guest | pro', 'expiresAt?: number'] },
    { id: 't_pass', in: 'db', col: 0, row: 1, type: 'store', label: 'guestPasses', sub: 'by code', code: 'convex/schema.ts:25' },
    { id: 't_files', in: 'db', col: 0, row: 2, type: 'store', label: 'files', sub: 'by chatId', code: 'convex/schema.ts:48', lines: ['status: uploading | queued', '        | ready | failed', 'r2Key, previewKey?'] },
    { id: 't_chats', in: 'db', col: 1, row: 1, type: 'store', label: 'chats', sub: 'by userId', code: 'convex/schema.ts:38', lines: ['userId, title', 'no projectId'] },
    { id: 't_jobs', in: 'db', col: 1, row: 2, type: 'store', label: 'jobs', sub: 'by fileId', code: 'convex/schema.ts:60' },
    { id: 't_projects', in: 'db', col: 1, row: 3, type: 'store', label: 'projects', sub: 'written, never read', legacy: true, code: 'convex/schema.ts:31' },

    { id: 'x_auth', in: 'ext', col: 0, row: 0, type: 'svc', label: 'Auth provider', sub: 'Hosted sign-up, issues the session' },
    { id: 'x_stripe', in: 'ext', col: 1, row: 0, type: 'svc', label: 'Stripe', sub: 'Checkout and webhooks' },

    { id: 'b_uploads', in: 'r2', col: 0, row: 0, type: 'store', label: 'uploads/', sub: 'uploads/{userId}/{fileId}', mono: true, code: 'convex/r2.ts:7' },
    { id: 'b_derived', in: 'r2', col: 1, row: 0, type: 'store', label: 'derived/', sub: 'derived/{fileId}/preview.png', mono: true, code: 'workers/render.py:22' },

    { id: 'w_ingest', in: 'ingest', col: 0, row: 0, type: 'bg', label: 'ingest_file', sub: 'web endpoint, CPU', code: 'workers/ingest.py:40', desc: 'The one entry point. Fans out to the other functions and returns 202.' },
    { id: 'w_extract', in: 'ingest', col: 0, row: 1, type: 'bg', label: 'extract_text', sub: 'function, CPU, 10 min timeout', code: 'workers/ingest.py:71' },
    { id: 'w_embed', in: 'ingest', col: 0, row: 2, type: 'llm', label: 'embed_chunks', sub: 'function, GPU T4', code: 'workers/ingest.py:103' },
    { id: 'w_preview', in: 'render', col: 0, row: 0, type: 'bg', label: 'make_preview', sub: 'function, CPU', code: 'workers/render.py:14' },
  ],

  // standing relationships that no scenario walks through
  links: [
    { a: 't_files', b: 't_chats', label: 'chatId' },
  ],

  flows: [
    { id: 'signup', label: 'Sign up', trigger: 'Someone creates an account.', outcome: 'A user row and an entitlement with plan none.', steps: [
      { a: 'user', b: 'p_signup', label: 'fills the form', text: 'The person opens the sign-up page and submits email and password.', code: 'app/(auth)/sign-up/page.tsx' },
      { a: 'p_signup', b: 'x_auth', label: 'create account', text: 'The form belongs to the auth provider: credentials never touch our backend.', code: 'app/(auth)/sign-up/page.tsx:14' },
      { a: 'x_auth', b: 'p_signup', label: 'session', text: 'The provider sets a session and redirects back.', code: 'middleware.ts:9' },
      { a: 'p_signup', b: 'f_ensure', label: 'first call', text: 'The first authenticated render calls users.ensure.', code: 'components/EnsureUser.tsx:11' },
      { a: 'f_ensure', b: 't_users', label: 'insert', text: 'If no row has this authId, one is inserted.', code: 'convex/users.ts:19' },
      { a: 'f_ensure', b: 't_ent', label: 'insert plan none', text: 'An entitlement row is created alongside, with plan none.', code: 'convex/users.ts:24' },
    ] },
    { id: 'pay', label: 'Pay', trigger: 'A signed-in user clicks Upgrade.', outcome: 'entitlements.plan is pro.', steps: [
      { a: 'user', b: 'p_pricing', label: 'Upgrade', text: 'The person clicks Upgrade on the pricing page.', code: 'app/pricing/page.tsx:38' },
      { a: 'p_pricing', b: 'f_checkout', label: 'start', text: 'The page asks the backend for a checkout session.', code: 'app/pricing/page.tsx:41' },
      { a: 'f_checkout', b: 'x_stripe', label: 'create session', text: 'The action creates a Stripe Checkout session with userId in the metadata; the browser is redirected there.', code: 'convex/billing.ts:27' },
      { a: 'x_stripe', b: 'f_webhook', kind: 'async', label: 'webhook', text: 'After payment Stripe calls our webhook with checkout.session.completed.', code: 'convex/http.ts:31' },
      { a: 'f_webhook', b: 't_ent', label: 'plan = pro', text: 'The route verifies the signature and patches the entitlement to pro.', code: 'convex/billing.ts:58' },
      { at: 'p_pricing', text: 'The pricing page is subscribed to the entitlement, so it flips to "You are on Pro" without a reload.', code: 'app/pricing/page.tsx:22' },
    ] },
    { id: 'pass', label: 'Guest pass', trigger: 'Someone opens a /pass/CODE link.', outcome: 'entitlements.plan is guest, with an expiry.', steps: [
      { a: 'user', b: 'p_pass', label: 'opens link', text: 'The person opens the link they were sent.', code: 'app/pass/[code]/page.tsx' },
      { a: 'p_pass', b: 'f_redeem', label: 'redeem', text: 'The page redeems the code on load.', code: 'app/pass/[code]/page.tsx:17' },
      { a: 'f_redeem', b: 't_pass', label: 'mark used', text: 'The pass is looked up by code; if unused, it is marked used.', code: 'convex/passes.ts:15' },
      { a: 'f_redeem', b: 't_ent', label: 'plan = guest', text: 'The entitlement becomes guest with expiresAt seven days out.', code: 'convex/passes.ts:23' },
    ] },
    { id: 'upload', label: 'Upload a file', trigger: 'A guest or customer drops a file.', outcome: 'Bytes in storage, a file row queued, a job scheduled.', steps: [
      { a: 'user', b: 'p_upload', label: 'drops a file', text: 'The person drops a file on the dropzone.', code: 'components/Dropzone.tsx:52' },
      { a: 'p_upload', b: 'f_create', label: 'ask for a URL', text: 'The dropzone asks the backend where to put the bytes.', code: 'components/Dropzone.tsx:60' },
      { a: 'f_create', b: 'g_access', label: 'may they?', text: 'Every write first goes through access.require.', code: 'convex/files.ts:20' },
      { a: 'g_access', b: 't_ent', label: 'read plan', text: 'It reads the entitlement and throws unless the plan is pro or guest.', code: 'convex/access.ts:9' },
      { a: 'f_create', b: 't_projects', label: 'insert', text: 'A project row is inserted, as it always was.', note: 'Nothing reads it any more: see the finding on projects.', code: 'convex/files.ts:26' },
      { a: 'f_create', b: 't_chats', label: 'insert', text: 'A chat is created for this upload, owned by the user.', code: 'convex/files.ts:30' },
      { a: 'f_create', b: 't_files', label: 'insert uploading', text: 'A file row is created with status uploading and the storage key it will get.', code: 'convex/files.ts:35' },
      { a: 'f_create', b: 'b_uploads', label: 'presign PUT', text: 'A presigned PUT URL for that key is signed and returned.', code: 'convex/r2.ts:12' },
      { a: 'p_upload', b: 'b_uploads', label: 'PUT bytes', text: 'The browser uploads straight to storage: the bytes never pass through the backend.', code: 'components/Dropzone.tsx:71' },
      { a: 'p_upload', b: 'f_finalize', label: 'done', text: 'When the PUT succeeds, the dropzone calls finalize.', code: 'components/Dropzone.tsx:80' },
      { a: 'f_finalize', b: 't_jobs', label: 'insert', text: 'A job row is inserted and the file moves to queued.', code: 'convex/files.ts:70' },
      { a: 'f_finalize', b: 'f_dispatch', kind: 'async', label: 'schedule', text: 'The dispatch is scheduled to run right after the mutation commits.', code: 'convex/files.ts:76' },
    ] },
    { id: 'process', label: 'Processing', trigger: 'The scheduled dispatch fires, a moment after the upload.', outcome: 'files.status is ready and the chat screen shows it.', steps: [
      { a: 'f_dispatch', b: 'w_ingest', label: 'POST /ingest', text: 'The action POSTs the file key and a callback token to the ingest endpoint.', code: 'convex/jobs.ts:22' },
      { a: 'w_ingest', b: 'w_extract', label: 'spawn', text: 'ingest_file spawns extract_text and returns 202.', code: 'workers/ingest.py:52' },
      { a: 'w_extract', b: 'b_uploads', label: 'GET bytes', text: 'The worker downloads the file from storage.', code: 'workers/ingest.py:78' },
      { a: 'w_extract', b: 'w_embed', label: 'chunks', text: 'Extracted text is chunked and handed to the GPU function.', code: 'workers/ingest.py:94' },
      { a: 'w_ingest', b: 'w_preview', kind: 'async', label: 'spawn by name', text: 'In parallel, ingest_file looks up make_preview in the other app by name and spawns it.', code: 'workers/ingest.py:57' },
      { a: 'w_preview', b: 'b_derived', label: 'PUT preview', text: 'The first page is rendered and stored.', code: 'workers/render.py:30' },
      { a: 'w_embed', b: 'f_callback', kind: 'async', label: 'callback', text: 'When embedding ends, the worker calls back with the token it was given.', code: 'workers/ingest.py:121' },
      { a: 'f_callback', b: 't_files', label: 'status = ready', text: 'The route patches the file to ready.', code: 'convex/http.ts:66' },
      { a: 'f_callback', b: 't_jobs', label: 'done', text: 'And closes the job.', code: 'convex/http.ts:70' },
      { at: 'p_chat', text: 'The chat screen is subscribed to the file row: it shows the file as ready without polling.', code: 'app/chat/[id]/page.tsx:29' },
    ] },
  ],

  findings: [
    { id: 'chats-independent', at: 't_chats', verdict: 'right', q: 'Chats are independent of projects.', a: 'chats has no projectId and no query joins the two. A chat belongs to a user, a file belongs to a chat.', code: 'convex/schema.ts:38' },
    { id: 'projects-dead', at: 't_projects', verdict: 'legacy', q: 'What do projects do now?', a: 'Nothing. files.createUpload still inserts one per upload, but the last reader (the sidebar) moved to chats in March. Safe to stop writing.', code: ['convex/files.ts:26', 'git log -S"projects" -- app/'] },
    { id: 'two-apps', at: 'modal', verdict: 'wrong', q: 'We have one worker with several apps.', a: 'Two Modal apps, deployed separately. They share one image (workers/common.py). ingest calls render by name, so deploying only one of them can break the other.', code: ['workers/ingest.py:8', 'workers/render.py:6', 'workers/ingest.py:57'] },
    { id: 'guest-expiry', at: 'g_access', verdict: 'surprise', q: 'Guest passes never expire in practice.', a: 'passes.redeem writes expiresAt, but access.require only looks at plan. An expired guest can keep uploading.', code: 'convex/access.ts:9' },
    { id: 'failed-payment', at: 'f_webhook', verdict: 'unknown', q: 'Does a failed renewal downgrade the plan?', a: 'The route handles checkout.session.completed only. Whether Stripe is set to send other events is in the Stripe dashboard, not in the repo.' },
  ],
};
