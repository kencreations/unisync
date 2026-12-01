# Milestones and Android roadmap

1. Foundation: Flask factory, four cohesive Blueprints, configuration, reusable Jinja/static assets, Firebase adapter.
2. Landing: complete product story, representative labeled preview, responsive sections, FAQ, and CTA.
3. Authentication: SDK flows and server cookie exchange implemented; live project verification remains an operator step.
4. Onboarding: six persisted steps with optional inputs; first subject/class deterministic writes.
5. Dashboard: real Firestore data and empty states; basic create/list/delete module workflows; analytics foundation.
6. Python algorithms: weighted grades and projections, allowance, spending guidance, urgency/priority, conflicts, allocation, and integrated plans.
7. Offline preparation: manifest, safe worker, trusted-device persistence, generic offline shell. Offline editing and cold-start private data are not implemented.

Next web increments: record editing workflows, per-subject grade groups, dated allowance cycles, pagination, transactional calendar conflict checks, versioned recommendations, full browser integration tests, account export/deletion, notification delivery, CSP/rate limiting at deployment, and accessibility audit.

Android remains future work under `mobile/`. Evaluate Capacitor with a reusable static/mobile web UI and Firebase SDK, or native Android. Jinja templates depend on Flask and cannot be bundled as a fully offline app. Share Firebase identities, documented records, and API conventions. Implement and cross-test local algorithms/storage explicitly; do not assume Flask runs on Android.

Future AI interface: retrieve authorized context → run Python engine → structured facts → optional model explanation → proposed actions → student approval. Web V1 has no model connection. Evaluate a hosted local model for server deployments and native on-device inference for Android; Ollama/Flask are not assumed to run inside a normal phone wrapper. Keep model output outside the authorization and calculation boundary.
