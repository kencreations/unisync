# V2 audit and migration plan

The existing project uses Flask/Jinja, four Blueprints, Firebase session cookies, owner-only read rules, server-only writes, and a static service worker. Baseline: 53 passing tests. No Git repository is present. Existing Firebase web configuration was modified since V1; preserve it. No live database inspection or mutation is performed without configured Admin access.

Observed schema: root user profile; subjects(title), schedules(title/day/start/end/subject), tasks(due/hours/cost/subject/completed), transactions(amount/date/title), grades(score/weight), studySessions. Legacy names are not reliable relationships. Existing transactions have no account identity; migration must label them unreconciled rather than invent opening funds.

Implementation order: modal/navigation refactor; normalized academic subjects/sessions; reviewed local extraction; task workspace; integer-centavo ledger; receipt review/private storage; commute; integrated recommendations and constrained offline edits. Keep landing, authentication, CSS identity, and onboarding. Retain legacy records and expose export before migration. Migrate under a per-user transaction revision lock; reject oversized atomic migrations rather than partially applying them.
