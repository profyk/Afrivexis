# Database

Postgres 17 on Supabase. All tables are in a private schema named `app`, which Supabase's public API can't see. The full list of tables, columns, rules and indexes is in [reference/DATABASE_TABLES.md](reference/DATABASE_TABLES.md).

## Groups of tables

| Group | Examples |
|---|---|
| People and organisations | `users`, `user_profiles`, `organisations`, `organisation_members`, `invitations` |
| Roles | `roles`, `permissions`, `role_permissions`, `staff_roles`, `offices` |
| Opportunities | `opportunities`, `opportunity_history`, `opportunity_sectors`, `data_sources`, `source_sites`, `source_checks`, `source_records`, and the view `cited_sources` |
| Companies | `company_profiles`, `company_offerings` (products and their review), `verification_cases`, `connections` |
| Industries | `sectors`, `sector_fields`, `sector_facts` (with source and check date), `sector_links` (which needs which), `sector_tools` (doors to other pages) |
| Transport | `transport_services`, `transport_papers`, `transport_requirements` (which paper goes with which work) |
| Farming | `farm_produce` (one harvest or group of animals), `farm_papers`, `farm_requirements` (which paper goes with which kind) |
| Mining, oil and gas | `extractives_adverts` (each one read by staff), `extractives_papers`, `extractives_requirements` (which paper goes with which work) |
| Minerals and credit | `minerals`, `mineral_places` (one row for each country, with its source), `credit_reports`, `credit_entries` (each dated step, never changed), `credit_pictures`, `credit_honours` (the public text) |
| Buying and selling | `trade_areas`, `trade_area_members`, `trade_rules`, `rfqs`, `quotations`, `procurement_outcomes`, `bids` |
| Jobs | `projects`, `project_events`, `project_cases`, `org_bans`, `showcases` |
| News feed | `headlines` (news from outside: headline, source, our own line and link), `feed_offers` (when an offer was first public), `feed_marks` (what a person saved or hid), `feed_removed` (what our team took out) |
| Personal feed | `feed_topics`, `user_topics` (what people chose), `feed_index` and `feed_words` (what each post is about), `feed_signals` (what someone did, until the worker has read it), `feed_tastes` (what was learned), `feed_crowds` (groups of five or more), `feed_queue`, `feed_ready` (the finished feeds), `feed_shown`, `feed_notices`, `feed_rules` (the points), `feed_tries` (try-outs by our team) |
| Learning and impact | `articles`, `journey_steps`, `journey_progress`, `results`, `metric_definitions` |
| Gaps to fill | `gaps`, `gap_facts` (each figure, rule or kind of help, with its source and check date) |
| Investment | `investor_profiles`, `investment_interests`, `diligence_cases` |
| Website | `site_fields`, `site_changes`, `legal_documents`, `ui_languages` |
| Control | `feature_flags`, `subscription_plans`, `audit_logs`, `compliance_register` |
| Help desk | `support_tickets`, `support_messages`, `support_replies` |
| Admin access | `access_areas`, `staff_invitations`, `recovery_codes`, `country_regions`, `email_templates` |
| Queues | `email_outbox`, `whatsapp_outbox`, `push_outbox`, `webhook_deliveries`, `job_runs` |

## Row-level security

The API signs in to the database, then switches to `app_user` for the rest of the request. That role can't sign in, can't skip the rules and can't edit the audit record.

| Function | Answers |
|---|---|
| `app.uid()` | Who is asking |
| `app.can(org, permission)` | Does this person hold the permission in that organisation |
| `app.staff_can(permission)` | Does this staff member hold it, in a session with two-step sign-in |
| `app.staff_in(permission, country)` | The same, for a country their office covers |

`tests/test_hardening.py` fails if a new table forgets row-level security, or a function with extra rights forgets to fix its search path.

## Changing the database

1. Add a new file in `supabase/migrations`. Never edit one that has run on a live system.
2. Only add: a new column or table first, the code that uses it next, and removal of the old one in a later release. The running version keeps working during a release.
3. On a large live table, create indexes with `concurrently`, in a file of their own.
4. Run `pnpm db:reset` and the tests.
5. Run `uv run python -m scripts.reference` in `services/api`.
6. For anything that removes data, take a backup, write the way back and ask a second person.

`20261222000014_content.sql` is made from `supabase/content` by `scripts/content_to_sql.py`. After the first launch, edit those texts in the admin panel.
