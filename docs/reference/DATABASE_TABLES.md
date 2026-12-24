# Database tables

Made by `scripts/reference.py`. 202 tables in the private schema `app`. Row-level security is on for every one.

## access_areas

`code` text required, `name` text required, `why` text required, `law` text, `url` text, `sort` integer required

Rules: r (select). Indexes: access_areas_pkey.

## admin_cases

`id` uuid required, `kind` text required, `user_id` uuid → users, `organisation_id` uuid → organisations, `parent_id` uuid → admin_cases, `reason_code` text, `details` text, `status` text required, `opened_by` uuid → users, `decided_by` uuid → users, `second_approver` uuid → users, `decision_note` text, `evidence` text, `created_at` timestamp with time zone required, `decided_at` timestamp with time zone

Rules: cases_staff (select). Indexes: admin_cases_organisation_id, admin_cases_pkey, admin_cases_user_id.

## api_keys

`id` uuid required, `organisation_id` uuid required → organisations, `name` text required, `prefix` text required, `key_hash` text required, `scopes` text[] required, `created_by` uuid required → users, `last_used_at` timestamp with time zone, `expires_at` timestamp with time zone required, `revoked_at` timestamp with time zone, `created_at` timestamp with time zone required

Rules: keys_read (select). Indexes: api_keys_key_hash_key, api_keys_organisation_id, api_keys_pkey.

## applications

`id` uuid required, `opportunity_id` uuid required → opportunities, `user_id` uuid required → users, `message` text required, `share_skills_profile` boolean required, `status` text required, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: apply_host (select), apply_host_edit (update), apply_own (all). Indexes: applications_opportunity_id_user_id_key, applications_pkey, applications_user_id.

## article_sources

`id` uuid required, `article_id` uuid required → articles, `title` text required, `publisher` text, `url` text required, `accessed_on` date, `sort` integer required

Rules: as_edit (all), as_read (select). Indexes: article_sources_article_id, article_sources_pkey.

## articles

`id` uuid required, `kind` text required, `slug` text required, `title` text required, `summary` text required, `body` text required, `country_code` character(2) → country_config, `sector_id` uuid → sectors, `topic` text, `audience` text, `access` text required, `status` text required, `version` text required, `needs_legal_review` boolean required, `authority` text, `data_period` text, `methodology` text, `assumptions` text, `limitations` text, `confidence` text, `minutes` integer, `sort` integer required, `author_id` uuid → users, `reviewer_id` uuid → users, `effective_on` date, `published_at` timestamp with time zone, `last_reviewed_on` date, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required, `search` tsvector, `publish_at` timestamp with time zone, `change_summary` text, `material_change` boolean required, `seo_title` text, `seo_description` text

Rules: art_edit (all), art_read (select). Indexes: articles_kind_slug_version_key, articles_pkey, articles_search, one_published_article.

## assistant_queries

`id` uuid required, `user_id` uuid → users, `question` text required, `answer` text, `outcome` text required, `retrieved` jsonb required, `model` text, `prompt_version` text, `input_tokens` integer, `output_tokens` integer, `feedback` text, `feedback_note` text, `created_at` timestamp with time zone required

Rules: assistant_staff (select), own (all). Indexes: assistant_queries_pkey, assistant_user_day.

## audit_logs

`id` bigint required, `created_at` timestamp with time zone required, `actor_id` uuid, `actor_kind` text required, `organisation_id` uuid, `action` text required, `target_type` text, `target_id` text, `changes` jsonb, `reason` text, `result` text required, `request_id` text

Rules: audit_read (select), audit_write (insert). Indexes: audit_actor, audit_logs_pkey, audit_org, audit_refused, audit_target.

## awards

`id` uuid required, `opportunity_id` uuid required → opportunities, `winner_name` text required, `amount` numeric(18,2), `currency` character(3), `awarded_on` date required, `notice_url` text, `created_by` uuid → users, `created_at` timestamp with time zone required

Rules: r (select). Indexes: awards_opp, awards_pkey.

## bid_tasks

`id` uuid required, `bid_id` uuid required → bids, `title` text required, `assigned_to` uuid → users, `due_on` date, `done_at` timestamp with time zone, `done_by` uuid → users, `compliance_item_id` uuid → compliance_items, `mandatory` boolean required, `sort` integer required, `created_at` timestamp with time zone required

Rules: bid_tasks_rw (all). Indexes: bid_tasks_bid_id, bid_tasks_pkey.

## bids

`id` uuid required, `organisation_id` uuid required → organisations, `opportunity_id` uuid required → opportunities, `lead_user` uuid → users, `stage` text required, `decision` text, `decision_answers` jsonb required, `decision_note` text, `outcome_note` text, `submitted_at` timestamp with time zone, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: bids_rw (all). Indexes: bids_organisation_id_opportunity_id_key, bids_pkey.

## billing_details

`id` boolean required, `legal_name` text, `registration_number` text, `address` text, `email` text, `phone` text, `vat_number` text, `vat_rate` numeric(5,2) required, `bank_name` text, `bank_account_name` text, `bank_account_number` text, `bank_branch_code` text, `bank_swift` text, `payment_days` integer required, `note` text, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: billing_details_pkey.

## billing_profiles

`id` uuid required, `user_id` uuid → users, `organisation_id` uuid → organisations, `name` text required, `address` text required, `vat_number` text, `email` text, `reference` text, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: billing_profiles_organisation_id_key, billing_profiles_pkey, billing_profiles_user_id_key.

## blocks

`user_id` uuid required → users, `blocked_user` uuid required → users, `created_at` timestamp with time zone required

Rules: own (all). Indexes: blocks_blocked_user, blocks_pkey.

## business_ideas

`id` uuid required, `user_id` uuid required → users, `name` text required, `problem` text, `customer` text, `solution` text, `evidence` text, `revenue` text, `costs` text, `next_test` text, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: own (all). Indexes: business_ideas_pkey, business_ideas_user_id.

## calendar_feeds

`user_id` uuid required → users, `token_hash` text required, `created_at` timestamp with time zone required

Rules: cal_own (select). Indexes: calendar_feeds_pkey, calendar_feeds_token_hash_key.

## campaign_parts

`id` uuid required, `campaign_id` uuid required → campaigns, `kind` text required, `title` text required, `body` text required, `url` text, `starts_at` timestamp with time zone, `minutes` integer, `sort` integer required

Rules: r (select). Indexes: campaign_parts_pkey, parts_of.

## campaign_people

`campaign_id` uuid required → campaigns, `user_id` uuid required → users, `parts_done` uuid[] required, `joined_at` timestamp with time zone required, `completed_at` timestamp with time zone, `shared_contact_at` timestamp with time zone

Rules: r (select). Indexes: campaign_people_pkey, campaign_people_user_id.

## campaigns

`id` uuid required, `organisation_id` uuid required → organisations, `slug` text required, `title` text required, `summary` text required, `audience` text, `topic` text required, `country_code` character(2) required → country_config, `starts_on` date required, `ends_on` date required, `status` text required, `offer_text` text, `offer_url` text, `licence_details` text, `review_note` text, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: campaigns_live, campaigns_organisation_id, campaigns_pkey, campaigns_slug_key.

## clarifications

`id` uuid required, `rfq_id` uuid required → rfqs, `organisation_id` uuid required → organisations, `question` text required, `asked_by` uuid required → users, `answer` text, `answered_by` uuid → users, `answered_at` timestamp with time zone, `shared` boolean required, `created_at` timestamp with time zone required

Rules: cl_answer (update), cl_ask (insert), cl_read (select). Indexes: clarifications_organisation_id, clarifications_pkey, clarifications_rfq_id.

## cohort_members

`id` uuid required, `cohort_id` uuid required → cohorts, `user_id` uuid required → users, `status` text required, `consented_at` timestamp with time zone, `milestones_done` integer[] required, `created_at` timestamp with time zone required

Rules: cm_edit (update), cm_read (select). Indexes: cohort_members_cohort_id_user_id_key, cohort_members_pkey, cohort_members_user_id.

## cohorts

`id` uuid required, `programme_id` uuid required → programmes, `name` text required, `starts_on` date, `ends_on` date, `milestones` text[] required, `created_at` timestamp with time zone required

Rules: coh_edit (all), coh_read (select). Indexes: cohorts_pkey, cohorts_programme_id.

## company_certifications

`id` uuid required, `organisation_id` uuid required → organisations, `name` text required, `issuer` text, `number` text, `valid_until` date, `is_public` boolean required, `checked_on` date, `file_id` uuid → files, `created_at` timestamp with time zone required

Rules: member_read (select), member_write (all). Indexes: company_certifications_organisation_id, company_certifications_pkey.

## company_offerings

`id` uuid required, `organisation_id` uuid required → organisations, `kind` text required, `name` text required, `category` text, `description` text, `is_public` boolean required, `created_at` timestamp with time zone required, `sector_id` uuid → sectors, `condition` text, `made_in` character(2), `price_from` numeric(16,2), `currency` character(3), `price_unit` text, `minimum_order` text, `lead_time_days` integer, `delivers_to` text[] required, `delivery_terms` text, `hs_code` text, `warranty` text, `after_sales` text, `lawful` boolean required, `review_status` text required, `review_note` text, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `updated_at` timestamp with time zone required, `search` tsvector, `origin_proof` text[] required

Rules: member_read (select), member_write (all). Indexes: company_offerings_pkey, offerings_org, offerings_search, offerings_sector, offerings_waiting.

## company_profiles

`organisation_id` uuid required → organisations, `slug` text required, `published` boolean required, `tagline` text, `description` text, `company_types` text[] required, `website` text, `public_email` text, `public_phone` text, `address` text, `city` text, `region_id` uuid → country_regions, `size_range` text, `founded_year` integer, `capacity` text, `minimum_order` text, `export_experience` text, `languages` text[] required, `operating_countries` text[] required, `export_markets` text[] required, `ownership_labels` text[] required, `visibility` jsonb required, `logo_file_id` uuid → files, `updated_at` timestamp with time zone required, `sector_details` jsonb required, `search` tsvector

Rules: member_read (select), member_write (all). Indexes: company_details, company_profiles_pkey, company_profiles_slug_key, company_search.

## company_references

`id` uuid required, `organisation_id` uuid required → organisations, `project` text required, `client_name` text, `year` integer, `description` text, `client_permission` boolean required, `is_public` boolean required, `created_at` timestamp with time zone required

Rules: member_read (select), member_write (all). Indexes: company_references_organisation_id, company_references_pkey.

## company_sectors

`organisation_id` uuid required → organisations, `sector_id` uuid required → sectors

Rules: feed_worker_reads (select), member_read (select), member_write (all). Indexes: company_by_sector, company_sectors_pkey.

## compliance_items

`id` uuid required, `organisation_id` uuid required → organisations, `kind` text required, `name` text required, `reference` text, `issued_on` date, `valid_until` date, `file_id` uuid → files, `reminded_for` date, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: comp_edit (all), comp_read (select). Indexes: compliance_items_pkey, compliance_org.

## compliance_register

`id` uuid required, `code` text required, `area` text required, `title` text required, `detail` text required, `authority` text required, `url` text required, `country_code` character(2) → country_config, `article_slug` text → legal_documents, `before_launch` boolean required, `status` text required, `owner_user` uuid → users, `due_on` date, `done_on` date, `renews_on` date, `evidence` text, `lawyer_confirmed` boolean required, `sort` integer required, `updated_at` timestamp with time zone required

Rules: rw (all). Indexes: compliance_register_code_key, compliance_register_pkey.

## connections

`id` uuid required, `from_org` uuid required → organisations, `to_org` uuid required → organisations, `kind` text required, `purpose` text required, `opportunity_id` uuid → opportunities, `status` text required, `outcome` text, `outcome_note` text, `requested_by` uuid required → users, `decided_by` uuid → users, `created_at` timestamp with time zone required, `decided_at` timestamp with time zone

Rules: conn_ask (insert), conn_read (select). Indexes: connections_from_org, connections_pkey, connections_to_org, one_live_connection.

## contact_messages

`id` uuid required, `ref` text required, `topic` text required, `name` text required, `email` text required, `message` text required, `user_id` uuid → users, `status` text required, `assigned_to` uuid → users, `due_on` date, `notes` text, `created_at` timestamp with time zone required, `closed_at` timestamp with time zone

Rules: inbox (select), inbox_edit (update). Indexes: contact_messages_pkey, contact_messages_ref_key, contact_messages_user_id, contact_open.

## conversation_parties

`id` uuid required, `conversation_id` uuid required → conversations, `user_id` uuid → users, `organisation_id` uuid → organisations

Rules: party_read (select). Indexes: conversation_parties_conversation_id_user_id_organisation_i_key, conversation_parties_pkey, parties_org, parties_user.

## conversation_reads

`conversation_id` uuid required → conversations, `user_id` uuid required → users, `read_at` timestamp with time zone required

Rules: own (all). Indexes: conversation_reads_pkey, conversation_reads_user_id.

## conversations

`id` uuid required, `subject` text, `last_message_at` timestamp with time zone required, `created_at` timestamp with time zone required

Rules: conv_read (select). Indexes: conversations_pkey.

## country_config

`code` character(2) required, `name` text required, `currency` character(3) required, `timezone` text required, `languages` text[] required, `authorities` jsonb required, `privacy_notes` text, `opportunity_categories` text[] required, `status` text required, `coverage_note` text, `updated_at` timestamp with time zone required, `continent` text required, `may_sell` boolean required

Rules: read_all (select), staff_country (update). Indexes: country_config_pkey.

## country_indicators

`country_code` character(2) required → country_config, `code` text required, `name` text required, `unit` text required, `year` integer required, `value` numeric required, `source` text required, `url` text required, `retrieved_at` timestamp with time zone required

Rules: r (select). Indexes: country_indicators_pkey.

## country_regions

`id` uuid required, `country_code` character(2) required → country_config, `code` text required, `name` text required

Rules: feed_worker_reads (select), read_all (select). Indexes: country_regions_country_code_code_key, country_regions_pkey.

## credit_entries

`id` bigint required, `report_id` uuid required → credit_reports, `step` integer required, `kind` text required, `body` text required, `by_staff` boolean required, `author_id` uuid → users, `made_at` timestamp with time zone required, `record` text required, `digest` text required

Rules: r (select). Indexes: credit_entries_digest, credit_entries_pkey, credit_entries_report_id_step_key.

## credit_honours

`id` uuid required, `report_id` uuid required → credit_reports, `slug` text required, `name` text required, `title` text required, `story` text required, `country_code` character(2) required, `kind` text required, `adult` boolean required, `understands` boolean required, `status` text required, `checked` text, `note` text, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `shown_at` timestamp with time zone, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: credit_honours_pkey, credit_honours_report_id_key, credit_honours_shown, credit_honours_slug_key.

## credit_pictures

`id` uuid required, `report_id` uuid required → credit_reports, `about` text required, `path` text required, `sha256` text required, `size_bytes` integer required, `entry_step` integer, `created_at` timestamp with time zone required

Rules: r (select). Indexes: credit_pictures_pkey, credit_pictures_report.

## credit_reports

`id` uuid required, `user_id` uuid required → users, `ref` text required, `kind` text required, `title` text required, `story` text required, `country_code` character(2) required, `mineral` text → minerals, `happened_on` date, `others` text, `place` text, `share_place` boolean required, `protection` text, `told_officials` boolean required, `status` text required, `sent_at` timestamp with time zone, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: credit_reports_owner, credit_reports_pkey, credit_reports_queue, credit_reports_ref_key.

## data_requests

`id` uuid required, `user_id` uuid required → users, `organisation_id` uuid → organisations, `kind` text required, `status` text required, `due_at` timestamp with time zone required, `completed_at` timestamp with time zone, `note` text, `created_at` timestamp with time zone required

Rules: own (all). Indexes: data_requests_organisation_id, data_requests_pkey, data_requests_user_id.

## data_sources

`id` uuid required, `code` text required, `name` text required, `authority_type` text required, `country_code` character(2) → country_config, `url` text required, `data_categories` text[] required, `access_method` text required, `licence` text, `licence_url` text, `attribution` text, `permission_status` text required, `rate_limit_note` text, `reliability` text, `importer` text, `import_enabled` boolean required, `import_as` text required, `known_gaps` text, `notes` text, `data_owner` text, `last_success_at` timestamp with time zone, `last_failure_at` timestamp with time zone, `last_reviewed_on` date, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: src_edit (all), src_read (select). Indexes: data_sources_code_key, data_sources_pkey.

## diligence_cases

`id` uuid required, `subject` text required, `investor_id` uuid → investor_profiles, `case_id` uuid → investment_cases, `reason` text required, `status` text required, `facts` jsonb required, `lead_user` uuid → users, `second_user` uuid → users, `message` text, `outcome_note` text, `created_at` timestamp with time zone required, `decided_at` timestamp with time zone, `expires_on` date

Rules: r (select). Indexes: diligence_cases_case_id, diligence_cases_investor_id, diligence_cases_pkey, one_open_diligence.

## diligence_items

`id` uuid required, `diligence_id` uuid required → diligence_cases, `title` text required, `guidance` text required, `required` boolean required, `owner_answer` text, `result` text, `source_checked` text, `note` text, `checked_by` uuid → users, `checked_at` timestamp with time zone, `sort` integer required

Rules: r (select). Indexes: diligence_items_diligence_id, diligence_items_pkey.

## diligence_templates

`id` uuid required, `subject` text required, `title` text required, `guidance` text required, `required` boolean required, `active` boolean required, `sort` integer required

Rules: r (select), w (all). Indexes: diligence_templates_pkey.

## email_outbox

`id` uuid required, `user_id` uuid → users, `to_email` text required, `category` text required, `subject` text required, `body_text` text required, `link` text, `status` text required, `attempts` integer required, `next_attempt_at` timestamp with time zone required, `provider_id` text, `last_error` text, `created_at` timestamp with time zone required, `sent_at` timestamp with time zone, `template` text, `button` text, `stream` text required, `events` jsonb required, `invoice_id` uuid → invoices, `sales_invoice_id` uuid → sales_invoices, `from_name` text, `reply_to` text

Rules: none, so only the system can reach it. Indexes: email_outbox_invoice_id, email_outbox_pkey, email_outbox_sales_invoice_id, email_outbox_user_id, outbox_due, outbox_recent.

## email_suppressions

`email` text required, `reason` text required, `created_at` timestamp with time zone required

Rules: none, so only the system can reach it. Indexes: email_suppressions_pkey.

## email_templates

`key` text required, `name` text required, `sent_when` text required, `subject` text required, `body` text required, `button` text, `words` text[] required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: r (select), w (update). Indexes: email_templates_pkey.

## event_registrations

`event_id` uuid required → events, `user_id` uuid required → users, `status` text required, `created_at` timestamp with time zone required

Rules: er_host (update), er_read (select). Indexes: event_registrations_pkey, event_registrations_user_id.

## events

`id` uuid required, `organisation_id` uuid → organisations, `title` text required, `kind` text required, `description` text required, `starts_at` timestamp with time zone required, `ends_at` timestamp with time zone required, `timezone` text required, `country_code` character(2) → country_config, `location` text, `join_url` text, `capacity` integer, `sponsor_name` text, `status` text required, `created_by` uuid required → users, `follow_up` text, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: ev_edit (all), ev_read (select). Indexes: events_by_merchant, events_pkey.

## extractives_adverts

`id` uuid required, `organisation_id` uuid required → organisations, `activity` text required, `field` text required, `title` text required, `description` text required, `offers` text[] required, `place` text required, `region_id` uuid → country_regions, `grade` text, `tested_by` text, `monthly_volume` numeric(16,2), `volume_unit` text, `minimum_order` text, `delivery` text, `price_from` numeric(16,2), `currency` character(3), `price_unit` text, `is_public` boolean required, `promised_at` timestamp with time zone, `promised_by` uuid → users, `review_status` text required, `review_note` text, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `created_by` uuid → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required, `search` tsvector

Rules: r (select), w (all). Indexes: extractives_adverts_org, extractives_adverts_pkey, extractives_adverts_queue, extractives_adverts_search.

## extractives_papers

`id` uuid required, `organisation_id` uuid required → organisations, `requirement_code` text required → extractives_requirements, `applies` boolean required, `details` text required, `number` text, `valid_until` date, `file_id` uuid → files, `status` text required, `source` text, `note` text, `confirmed_until` date, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `created_by` uuid required → users, `created_at` timestamp with time zone required

Rules: r (select). Indexes: extractives_paper_confirmed, extractives_paper_waiting, extractives_papers_organisation_id, extractives_papers_pkey, extractives_papers_queue.

## extractives_requirements

`code` text required, `country_code` character(2) required → country_config, `rule_code` text required → trade_rules, `activities` text[] required, `title` text required, `ask` text required, `how_to_check` text required, `may_not_apply` boolean required, `sort` integer required, `active` boolean required

Rules: r (select). Indexes: extractives_requirements_pkey.

## farm_papers

`id` uuid required, `organisation_id` uuid required → organisations, `requirement_code` text required → farm_requirements, `applies` boolean required, `details` text required, `number` text, `valid_until` date, `file_id` uuid → files, `status` text required, `source` text, `note` text, `confirmed_until` date, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `created_by` uuid required → users, `created_at` timestamp with time zone required

Rules: r (select). Indexes: farm_paper_confirmed, farm_paper_waiting, farm_papers_organisation_id, farm_papers_pkey, farm_papers_queue.

## farm_produce

`id` uuid required, `organisation_id` uuid required → organisations, `kind` text required, `name` text required, `description` text, `quality` text, `quantity` numeric(14,2) required, `unit` text required, `pack` text, `how_often` text required, `available_from` date required, `available_until` date required, `town` text required, `region_id` uuid → country_regions, `country_code` character(2) required → country_config, `handover` text required, `cold_store` boolean required, `several_farms` boolean required, `exports_to` text[] required, `claim_proof` text, `price_from` numeric(16,2), `currency` character(3), `price_unit` text, `is_public` boolean required, `sold_out` boolean required, `promised_at` timestamp with time zone, `promised_by` uuid → users, `healthy_at` timestamp with time zone, `created_by` uuid → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required, `search` tsvector

Rules: r (select), w (all). Indexes: farm_produce_open, farm_produce_org, farm_produce_pkey, farm_produce_search.

## farm_requirements

`code` text required, `country_code` character(2) required → country_config, `rule_code` text required → trade_rules, `produce` text[] required, `title` text required, `ask` text required, `how_to_check` text required, `may_not_apply` boolean required, `sort` integer required, `active` boolean required

Rules: r (select). Indexes: farm_requirements_pkey.

## feature_flags

`key` text required, `enabled` boolean required, `description` text required, `updated_by` uuid → users, `updated_at` timestamp with time zone required, `area` text required, `staff_preview` boolean required, `before_on` text

Rules: feed_worker_reads (select), read_all (select), staff_flags (update). Indexes: feature_flags_pkey.

## feed_crowds

`kind` text required, `item_id` uuid required, `crowd` text required, `people` integer required

Rules: feed_worker_works (all). Indexes: feed_crowds_crowd, feed_crowds_pkey.

## feed_index

`kind` text required, `item_id` uuid required, `grp` text required, `organisation_id` uuid → organisations, `country_code` character(2), `region_id` uuid → country_regions, `reaches` text[] required, `at` timestamp with time zone required, `until` timestamp with time zone, `tags` text[] required, `sensitive` boolean required, `changed_at` timestamp with time zone required, `read_at` timestamp with time zone required

Rules: feed_worker_works (all). Indexes: feed_index_closing, feed_index_near, feed_index_newest, feed_index_org, feed_index_pkey, feed_index_region.

## feed_marks

`user_id` uuid required → users, `kind` text required, `item_id` uuid required, `mark` text required, `created_at` timestamp with time zone required

Rules: feed_worker_reads (select), own (all). Indexes: feed_marks_pkey.

## feed_notices

`user_id` uuid required → users, `day` date required, `posts` integer required, `kind` text required, `item_id` uuid required, `told_at` timestamp with time zone

Rules: feed_worker_works (all). Indexes: feed_notices_pkey, feed_notices_waiting.

## feed_offers

`kind` text required, `item_id` uuid required, `organisation_id` uuid → organisations, `shown_at` timestamp with time zone required

Rules: none, so only the system can reach it. Indexes: feed_offers_newest, feed_offers_org, feed_offers_pkey.

## feed_queue

`user_id` uuid required → users, `asked_at` timestamp with time zone required

Rules: feed_worker_works (all). Indexes: feed_queue_first, feed_queue_pkey.

## feed_ready

`user_id` uuid required → users, `made_at` timestamp with time zone required, `stale` boolean required, `picks` jsonb required

Rules: feed_worker_works (all). Indexes: feed_ready_pkey.

## feed_removed

`kind` text required, `item_id` uuid required, `title` text required, `reason` text required, `removed_by` uuid required → users, `removed_at` timestamp with time zone required

Rules: feed_worker_reads (select). Indexes: feed_removed_pkey.

## feed_rules

`id` uuid required, `country_code` character(2) → country_config, `region_id` uuid → country_regions, `weights` jsonb required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: feed_worker_reads (select). Indexes: feed_rules_pkey, feed_rules_place, feed_rules_region.

## feed_shown

`user_id` uuid required → users, `kind` text required, `item_id` uuid required, `times` smallint required, `did` text[] required, `last_at` timestamp with time zone required

Rules: feed_worker_works (all). Indexes: feed_shown_did, feed_shown_last, feed_shown_pkey.

## feed_signals

`id` bigint required, `user_id` uuid required → users, `kind` text required, `item_id` uuid required, `what` text required, `at` timestamp with time zone required

Rules: feed_worker_works (all). Indexes: feed_signals_pkey, feed_signals_user.

## feed_tastes

`user_id` uuid required → users, `tag` text required, `score` real required, `at` timestamp with time zone required

Rules: feed_worker_works (all). Indexes: feed_tastes_pkey.

## feed_topics

`code` text required, `name` text required, `area` text required, `hint` text required, `kinds` text[] required, `words` text[] required, `active` boolean required, `sort` integer required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: feed_worker_reads (select), read_all (select). Indexes: feed_topics_pkey.

## feed_tries

`id` uuid required, `person` jsonb required, `weights` jsonb, `result` jsonb, `asked_by` uuid required → users, `asked_at` timestamp with time zone required

Rules: feed_worker_works (all). Indexes: feed_tries_asked_by, feed_tries_pkey, feed_tries_waiting.

## feed_words

`word` text required, `posts` integer required

Rules: feed_worker_works (all). Indexes: feed_words_pkey.

## files

`id` uuid required, `organisation_id` uuid → organisations, `user_id` uuid → users, `uploaded_by` uuid required → users, `purpose` text required, `path` text required, `filename` text required, `mime` text required, `size_bytes` integer required, `sha256` text required, `scanned_at` timestamp with time zone required, `is_public` boolean required, `created_at` timestamp with time zone required

Rules: files_extractives (select), files_farming (select), files_read (select), files_transport (select). Indexes: files_organisation_id, files_path_key, files_pkey, files_user_id.

## follows

`user_id` uuid required → users, `organisation_id` uuid required → organisations, `created_at` timestamp with time zone required

Rules: feed_worker_reads (select), own (all). Indexes: follows_organisation_id, follows_pkey.

## gap_facts

`id` uuid required, `gap_id` uuid required → gaps, `kind` text required, `side` text, `label` text required, `amount` numeric, `unit` text, `year` integer, `estimate` boolean required, `detail` text, `source_name` text required, `source_url` text required, `checked_on` date required, `check_again_on` date required, `sort` integer required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: everyone_reads (select). Indexes: gap_facts_gap, gap_facts_pkey.

## gaps

`id` uuid required, `slug` text required, `sector_id` uuid required → sectors, `country_code` character(2) → country_config, `kind` text required, `title` text required, `summary` text required, `make` text[] required, `jobs` text[] required, `steps` text[] required, `watch_out` text required, `status` text required, `sort` integer required, `updated_by` uuid → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: everyone_reads (select). Indexes: gaps_pkey, gaps_sector, gaps_slug_key.

## group_members

`group_id` uuid required → groups, `user_id` uuid required → users, `created_at` timestamp with time zone required

Rules: gm_own (all). Indexes: group_members_pkey, group_members_user_id.

## group_posts

`id` uuid required, `group_id` uuid required → groups, `user_id` uuid required → users, `parent_id` uuid → group_posts, `body` text required, `removed_at` timestamp with time zone, `created_at` timestamp with time zone required

Rules: gp_read (select), gp_write (insert). Indexes: group_posts_parent_id, group_posts_pkey, group_posts_user_id, posts_group.

## groups

`id` uuid required, `slug` text required, `name` text required, `description` text required, `country_code` character(2) → country_config, `sector_id` uuid → sectors, `status` text required, `created_at` timestamp with time zone required

Rules: read_all (select), staff_groups (all). Indexes: groups_pkey, groups_slug_key.

## headlines

`id` uuid required, `title` text required, `source_name` text required, `url` text required, `why` text required, `country_code` character(2) → country_config, `sector_id` uuid → sectors, `happened_on` date required, `status` text required, `created_by` uuid required → users, `published_by` uuid → users, `published_at` timestamp with time zone, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: headlines_live, headlines_pkey, one_live_headline.

## idempotency_keys

`user_id` uuid required → users, `key` text required, `route` text required, `body_hash` text required, `response` jsonb, `created_at` timestamp with time zone required

Rules: own (all). Indexes: idempotency_keys_pkey.

## incidents

`id` uuid required, `title` text required, `kind` text required, `severity` text required, `details` text required, `status` text required, `discovered_at` timestamp with time zone required, `people_affected` integer, `regulator_told_at` timestamp with time zone, `people_told_at` timestamp with time zone, `lessons` text, `lead_user` uuid → users, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: rw (all). Indexes: incidents_pkey.

## investment_cases

`id` uuid required, `organisation_id` uuid required → organisations, `title` text required, `summary` text required, `use_of_funds` text required, `progress` text, `team` text, `risks` text required, `instruments` text[] required, `stage` text required, `amount_min` numeric(18,2) required, `amount_max` numeric(18,2), `currency` character(3) required, `figures_private` boolean required, `published` boolean required, `facts` jsonb required, `new_facts` jsonb, `checked_on` date, `check_expires_on` date, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: investment_cases_organisation_id_key, investment_cases_pkey.

## investment_interests

`id` uuid required, `case_id` uuid required → investment_cases, `investor_id` uuid required → investor_profiles, `started_by` text required, `message` text required, `status` text required, `conversation_id` uuid → conversations, `outcome` text, `created_by` uuid required → users, `created_at` timestamp with time zone required, `decided_at` timestamp with time zone

Rules: r (select). Indexes: investment_interests_case_id_investor_id_key, investment_interests_investor_id, investment_interests_pkey.

## investor_profiles

`id` uuid required, `user_id` uuid → users, `organisation_id` uuid → organisations, `slug` text required, `name` text required, `kind` text required, `about` text required, `offers` text, `how_to_apply` text, `apply_url` text, `next_intake` date, `instruments` text[] required, `stages` text[] required, `country_codes` text[] required, `sector_ids` uuid[] required, `amount_min` numeric(18,2), `amount_max` numeric(18,2), `currency` character(3) required, `open_to_coinvest` boolean required, `audience` text required, `published` boolean required, `facts` jsonb required, `new_facts` jsonb, `checked_on` date, `check_expires_on` date, `understood_risks_at` timestamp with time zone required, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: investor_profiles_organisation_id_key, investor_profiles_pkey, investor_profiles_slug_key, investor_profiles_user_id_key.

## invitations

`id` uuid required, `organisation_id` uuid required → organisations, `email` text required, `role_codes` text[] required, `token_hash` text required, `status` text required, `invited_by` uuid required → users, `expires_at` timestamp with time zone required, `created_at` timestamp with time zone required

Rules: inv_read (select). Indexes: invitations_organisation_id, invitations_pkey, invitations_token_hash_key, one_open_invitation.

## invoice_counters

`kind` text required, `year` integer required, `last` integer required

Rules: none, so only the system can reach it. Indexes: invoice_counters_pkey.

## invoices

`id` uuid required, `kind` text required, `number` text, `status` text required, `user_id` uuid → users, `organisation_id` uuid → organisations, `subscription_id` uuid → subscriptions, `credits` uuid → invoices, `reason` text, `source` text required, `hold` text, `issued_on` date, `due_on` date, `period_start` date, `period_end` date, `currency` character(3) required, `lines` jsonb required, `vat_mode` text required, `vat_reason` text, `vat_rule` text, `vat_rate` numeric(5,2), `net_minor` bigint required, `vat_minor` bigint required, `total_minor` bigint required, `credited_minor` bigint required, `seller` jsonb, `buyer` jsonb, `paid_on` date, `paid_how` text, `paid_reference` text, `paid_by` uuid → users, `sent_at` timestamp with time zone, `sent_count` integer required, `created_by` uuid → users, `issued_by` uuid → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: invoices_credits, invoices_number_key, invoices_org, invoices_pkey, invoices_state, invoices_user, one_automatic_invoice.

## job_runs

`name` text required, `last_run_at` timestamp with time zone required, `last_ok` boolean required, `last_error` text, `last_count` integer required

Rules: feed_worker_reports (all). Indexes: job_runs_pkey.

## join_requests

`id` uuid required, `organisation_id` uuid required → organisations, `user_id` uuid required → users, `message` text, `status` text required, `decided_by` uuid → users, `created_at` timestamp with time zone required, `decided_at` timestamp with time zone

Rules: join_ask (insert), join_own (select). Indexes: join_requests_organisation_id, join_requests_pkey, join_requests_user_id, one_open_join_request.

## journey_progress

`user_id` uuid required → users, `step_id` uuid required → journey_steps, `tasks_done` integer[] required, `notes` text, `completed_at` timestamp with time zone, `updated_at` timestamp with time zone required

Rules: own (all). Indexes: journey_progress_pkey, journey_progress_step_id.

## journey_steps

`id` uuid required, `position` integer required, `title` text required, `purpose` text required, `tasks` text[] required, `lesson_slug` text, `link` text

Rules: read_all (select). Indexes: journey_steps_pkey, journey_steps_position_key.

## learning_progress

`user_id` uuid required → users, `article_id` uuid required → articles, `completed_at` timestamp with time zone required

Rules: feed_worker_reads (select), own (all). Indexes: learning_progress_article_id, learning_progress_pkey.

## legal_documents

`slug` text required, `title` text required, `purpose` text required, `must_accept` boolean required, `required_before_launch` boolean required, `sort` integer required

Rules: r (select). Indexes: legal_documents_pkey.

## media

`id` uuid required, `organisation_id` uuid required → organisations, `story_id` uuid → stories, `opportunity_id` uuid → opportunities, `offering_id` uuid → company_offerings, `kind` text required, `about` text required, `path` text, `width` integer, `height` integer, `size_bytes` integer, `small_bytes` integer, `provider` text, `video_id` text, `upload_id` text, `asset_id` text, `seconds` integer, `status` text required, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `plays` integer required, `enquiries` integer required, `sort` integer required, `created_by` uuid required → users, `created_at` timestamp with time zone required, `check_status` text required, `warnings` text[] required, `checked_at` timestamp with time zone, `check_tries` integer required, `check_next` timestamp with time zone required, `look` bit(64), `project_id` uuid → projects, `showcase_id` uuid → showcases, `stage` text, `produce_id` uuid → farm_produce

Rules: r (select). Indexes: media_checks_due, media_offering, media_opportunity, media_org, media_pkey, media_produce, media_project, media_same_video, media_showcase, media_story, media_upload_id_key, media_waiting.

## member_roles

`membership_id` uuid required → organisation_members, `role_code` text required → roles

Rules: member_roles_read (select). Indexes: member_roles_pkey.

## mentor_profiles

`user_id` uuid required → users, `headline` text required, `about` text required, `topics` text[] required, `country_code` character(2) → country_config, `availability` text, `status` text required, `reviewed_by` uuid → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: mentor_edit (update), mentor_own (insert), mentor_read (select). Indexes: mentor_profiles_pkey.

## mentor_requests

`id` uuid required, `mentor_id` uuid required → mentor_profiles, `user_id` uuid required → users, `message` text required, `status` text required, `created_at` timestamp with time zone required

Rules: mreq (select), mreq_ask (insert), mreq_decide (update). Indexes: mentor_requests_mentor_id, mentor_requests_pkey, mentor_requests_user_id, one_open_mentor_request.

## messages

`id` uuid required, `conversation_id` uuid required → conversations, `sender_id` uuid required → users, `sender_org` uuid → organisations, `body` text required, `removed_at` timestamp with time zone, `created_at` timestamp with time zone required

Rules: msg_read (select), msg_send (insert). Indexes: messages_conv, messages_pkey, messages_sender.

## metric_definitions

`code` text required, `name` text required, `definition` text required, `data_source` text required, `basis` text required, `deduplication` text required, `evidence_required` text required, `limitations` text required, `automatic` boolean required, `sort` integer required

Rules: read_all (select). Indexes: metric_definitions_pkey.

## metric_observations

`id` uuid required, `metric_code` text required → metric_definitions, `period_start` date required, `period_end` date required, `value` numeric required, `basis` text required, `evidence` text required, `organisation_id` uuid → organisations, `recorded_by` uuid required → users, `verified_by` uuid → users, `verified_at` timestamp with time zone, `created_at` timestamp with time zone required

Rules: mo_read (select), mo_verify (update), mo_write (insert). Indexes: metric_observations_organisation_id, metric_observations_pkey.

## mineral_places

`id` uuid required, `mineral` text required → minerals, `country_code` character(2) required, `place` text required, `note` text required, `source_url` text required, `sort` integer required

Rules: r (select). Indexes: mineral_places_country, mineral_places_mineral_country_code_key, mineral_places_pkey.

## minerals

`slug` text required, `name` text required, `also` text required, `kind` text required, `find` text required, `looks` text required, `tell` text required, `uses` text[] required, `mined` text required, `careful` text required, `pictures` jsonb required, `sources` jsonb required, `checked_on` date required, `sort` integer required, `active` boolean required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: minerals_pkey.

## notification_preferences

`user_id` uuid required → users, `category` text required, `in_app` boolean required, `email` boolean required, `whatsapp` boolean required, `push` boolean required

Rules: own (all). Indexes: notification_preferences_pkey.

## notifications

`id` uuid required, `user_id` uuid required → users, `category` text required, `title` text required, `body` text, `link` text, `dedupe_key` text, `read_at` timestamp with time zone, `created_at` timestamp with time zone required

Rules: notif_mark (update), notif_read (select). Indexes: notifications_pkey, notifications_unread, notifications_user, notifications_user_id_dedupe_key_key.

## offices

`id` uuid required, `name` text required, `slug` text required, `region` text required, `country_code` character(2) → country_config, `city` text, `address` text, `email` text, `phone` text, `hours` text, `timezone` text required, `covers` text[] required, `lead_user` uuid → users, `status` text required, `is_public` boolean required, `opened_on` date, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required, `kind` text required, `parent_id` uuid → offices, `goals` text

Rules: office_edit (all), office_public (select). Indexes: offices_parent, offices_pkey, offices_slug_key.

## opportunities

`id` uuid required, `ref` text required, `category` text required, `type` text required, `title` text required, `description` text required, `buyer_name` text required, `country_code` character(2) required → country_config, `region_id` uuid → country_regions, `location` text, `procurement_class` text, `published_on` date, `closes_at` timestamp with time zone, `timezone` text required, `status` text required, `value_min` numeric(18,2), `value_max` numeric(18,2), `currency` character(3), `eligibility` text, `submission_method` text, `submission_instructions` text, `contact_details` text, `details` jsonb required, `source_id` uuid required → data_sources, `source_url` text required, `source_reference` text, `source_published_at` timestamp with time zone, `captured_at` timestamp with time zone required, `last_checked_at` timestamp with time zone, `verified_at` timestamp with time zone, `verified_by` uuid → users, `confidence` text required, `submitted_by_org` uuid → organisations, `accepts_applications` boolean required, `first_published_at` timestamp with time zone, `created_by` uuid → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required, `search` tsvector, `for_groups` text[] required, `official` boolean required, `external_id` text, `own_offer` boolean required

Rules: opp_read (select), opp_staff (all), opp_submit (insert). Indexes: opp_by_merchant, opp_first_published, opp_groups, opp_newest, opp_newest_kind, opp_newest_org, opp_official_id, opp_open_category, opp_open_closing, opp_search, opp_sitemap, opp_title_trgm, opportunities_pkey, opportunities_ref_key, opportunities_source.

## opportunity_documents

`id` uuid required, `opportunity_id` uuid required → opportunities, `title` text required, `url` text required, `published_at` timestamp with time zone

Rules: opp_child_read (select), opp_child_submit (insert), opp_child_write (all). Indexes: opportunity_documents_opportunity_id_url_key, opportunity_documents_pkey.

## opportunity_history

`id` bigint required, `opportunity_id` uuid required → opportunities, `from_status` text, `to_status` text required, `note` text, `changes` jsonb, `actor_id` uuid → users, `created_at` timestamp with time zone required

Rules: history_note (insert), opp_child_read (select). Indexes: opp_history, opportunity_history_pkey.

## opportunity_requirements

`id` uuid required, `opportunity_id` uuid required → opportunities, `kind` text required, `description` text required, `mandatory` boolean required, `sort` integer required

Rules: opp_child_read (select), opp_child_submit (insert), opp_child_write (all). Indexes: opp_req, opportunity_requirements_pkey.

## opportunity_sectors

`opportunity_id` uuid required → opportunities, `sector_id` uuid required → sectors

Rules: opp_child_read (select), opp_child_submit (insert), opp_child_write (all). Indexes: opp_by_sector, opportunity_sectors_pkey.

## org_bans

`id` uuid required, `organisation_id` uuid required → organisations, `case_id` uuid → project_cases, `registration_number` text, `people` uuid[] required, `created_at` timestamp with time zone required, `lifted_at` timestamp with time zone

Rules: none, so only the system can reach it. Indexes: one_ban, org_bans_organisation_id, org_bans_pkey.

## organisation_members

`id` uuid required, `organisation_id` uuid required → organisations, `user_id` uuid required → users, `status` text required, `started_at` timestamp with time zone required, `ended_at` timestamp with time zone

Rules: feed_worker_reads (select), members_read (select). Indexes: members_by_user, one_active_membership, organisation_members_organisation_id, organisation_members_pkey, organisation_members_user_id.

## organisations

`id` uuid required, `name` text required, `kind` text required, `institution_type` text, `buys` boolean required, `supplies` boolean required, `country_code` character(2) required → country_config, `registration_number` text, `official_url` text, `institution_status` text required, `status` text required, `verification_level` integer required, `verified_on` date, `verification_expires_on` date, `close_after` timestamp with time zone, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required, `caution_note` text, `caution_at` timestamp with time zone, `caution_by` uuid → users, `publisher_domains` text[] required, `publisher_until` date, `publisher_set_by` uuid → users, `publisher_evidence` text, `international` boolean required, `work_hold_at` timestamp with time zone

Rules: org_edit (update), org_read (select). Indexes: company_order, organisations_name_trgm, organisations_pkey.

## partners

`id` uuid required, `name` text required, `kind` text required, `country_code` character(2) → country_config, `website` text, `summary` text, `contact_name` text, `contact_email` text, `office_id` uuid → offices, `owner_user` uuid → users, `stage` text required, `agreement_reference` text, `signed_on` date, `ends_on` date, `next_step` text, `next_step_on` date, `notes` text, `is_public` boolean required, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: partner_rw (all). Indexes: partners_pkey.

## payment_cards

`id` uuid required, `user_id` uuid → users, `organisation_id` uuid → organisations, `token` text required, `email` text required, `signature` text, `brand` text, `last4` text, `exp_month` integer, `exp_year` integer, `bank` text, `added_by` uuid → users, `created_at` timestamp with time zone required, `removed_at` timestamp with time zone

Rules: none, so only the system can reach it. Indexes: one_card_org, one_card_user, payment_cards_organisation_id, payment_cards_pkey, payment_cards_user_id.

## payments

`id` uuid required, `reference` text required, `test` boolean required, `purpose` text required, `origin` text required, `user_id` uuid → users, `organisation_id` uuid → organisations, `started_by` uuid → users, `invoice_id` uuid → invoices, `subscription_id` uuid → subscriptions, `plan_code` text → subscription_plans, `billing_interval` text, `price_minor` integer, `line` jsonb, `period_start` date, `period_end` date, `keep_card` boolean required, `amount_minor` bigint required, `currency` character(3) required, `checkout_url` text, `status` text required, `failure` text, `received_minor` bigint, `fee_minor` bigint, `channel` text, `provider_id` text, `paid_at` timestamp with time zone, `settled` boolean required, `problem` text, `dispute` text, `dispute_due` timestamp with time zone, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: payments_day, payments_invoice, payments_look, payments_open, payments_org, payments_pkey, payments_reference_key, payments_subscription, payments_user.

## permissions

`code` text required, `scope` text required, `description` text required, `read_only` boolean required, `international` boolean required, `area` text → access_areas, `regional` boolean required, `owner_only` boolean required

Rules: read_all (select). Indexes: permissions_pkey.

## person_connections

`id` uuid required, `from_user` uuid required → users, `to_user` uuid required → users, `message` text, `status` text required, `created_at` timestamp with time zone required, `decided_at` timestamp with time zone

Rules: pconn (select), pconn_ask (insert). Indexes: one_live_person_connection, person_connections_from_user, person_connections_pkey, person_connections_to_user.

## plan_entitlements

`plan_code` text required → subscription_plans, `key` text required, `value` integer required, `label` text required

Rules: read_all (select). Indexes: plan_entitlements_pkey.

## procurement_outcomes

`rfq_id` uuid required → rfqs, `outcome` text required, `quotation_id` uuid → quotations, `reason` text required, `recorded_by` uuid required → users, `created_at` timestamp with time zone required

Rules: out_read (select), out_write (insert). Indexes: procurement_outcomes_pkey.

## programmes

`id` uuid required, `organisation_id` uuid required → organisations, `name` text required, `description` text required, `sponsor_name` text, `is_public` boolean required, `status` text required, `starts_on` date, `ends_on` date, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: prog_edit (all), prog_read (select). Indexes: programmes_organisation_id, programmes_pkey.

## project_cases

`id` uuid required, `project_id` uuid → projects, `organisation_id` uuid → organisations, `reason` text required, `details` text required, `opened_side` text required, `opened_by` uuid → users, `answer` text, `answered_at` timestamp with time zone, `answer_due` timestamp with time zone required, `status` text required, `outcome` text, `measure` text, `measure_org` uuid → organisations, `held_at` timestamp with time zone, `held_org` uuid → organisations, `note` text, `decided_by` uuid → users, `decided_at` timestamp with time zone, `second_by` uuid → users, `second_note` text, `appeal` text, `appealed_at` timestamp with time zone, `appeal_by` uuid → users, `appeal_result` text, `appeal_note` text, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: one_open_case, project_cases_measure, project_cases_org, project_cases_pkey, project_cases_project_id, project_cases_waiting.

## project_events

`id` bigint required, `project_id` uuid required → projects, `kind` text required, `side` text required, `actor_id` uuid → users, `note` text, `data` jsonb, `created_at` timestamp with time zone required

Rules: r (select). Indexes: project_events_by, project_events_pkey.

## projects

`id` uuid required, `ref` text required, `origin` text required, `rfq_id` uuid → rfqs, `bid_id` uuid → bids, `opportunity_id` uuid → opportunities, `contractor_org` uuid required → organisations, `client_org` uuid → organisations, `client_name` text required, `kind` text required, `title` text required, `description` text, `country_code` character(2) required → country_config, `place` text, `value` numeric(18,2), `currency` character(3), `status` text required, `starts_at` timestamp with time zone, `due_at` timestamp with time zone, `first_due_at` timestamp with time zone, `started_at` timestamp with time zone, `finished_at` timestamp with time zone, `finish_sent_at` timestamp with time zone, `completed_at` timestamp with time zone, `completed_by` text, `progress` integer required, `proof_note` text, `proof_reference` text, `sent_back` integer required, `was_late` boolean required, `ask` jsonb, `rules_accepted_at` timestamp with time zone, `rules_accepted_by` uuid → users, `rules_version` text, `related` boolean required, `client_may_be_named` boolean required, `paid` text, `ended_reason` text, `ended_by` text, `fault` text, `late_warned_at` timestamp with time zone, `last_update_at` timestamp with time zone, `created_by` uuid → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: projects_bid_id_key, projects_client, projects_contractor, projects_pkey, projects_ref_key, projects_rfq_id_key, projects_running.

## push_devices

`id` uuid required, `user_id` uuid required → users, `token` text required, `session_id` uuid required, `platform` text required, `name` text required, `time_zone` text required, `quiet` boolean required, `created_at` timestamp with time zone required, `last_seen_at` timestamp with time zone required

Rules: r (select). Indexes: push_devices_pkey, push_devices_token_key, push_devices_user.

## push_outbox

`id` uuid required, `device_id` uuid required → push_devices, `user_id` uuid required → users, `notification_id` uuid → notifications, `category` text required, `title` text required, `path` text required, `status` text required, `attempts` integer required, `next_attempt_at` timestamp with time zone required, `ticket_id` text, `last_error` text, `created_at` timestamp with time zone required, `sent_at` timestamp with time zone

Rules: r (select). Indexes: push_device, push_due, push_notice, push_outbox_pkey, push_person, push_receipts.

## quotation_files

`quotation_id` uuid required → quotations, `file_id` uuid required → files

Rules: qf_read (select), qf_write (all). Indexes: quotation_files_file_id, quotation_files_pkey.

## quotation_items

`id` uuid required, `quotation_id` uuid required → quotations, `rfq_item_id` uuid required → rfq_items, `unit_price` numeric(18,4) required, `note` text

Rules: qi_read (select), qi_write (all). Indexes: quotation_items_pkey, quotation_items_quotation_id_rfq_item_id_key, quotation_items_rfq_item_id.

## quotations

`id` uuid required, `rfq_id` uuid required → rfqs, `organisation_id` uuid required → organisations, `status` text required, `currency` character(3) required, `total` numeric(18,2) required, `lead_time_days` integer, `valid_until` date, `notes` text, `submitted_at` timestamp with time zone, `submitted_by` uuid → users, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: quote_edit (update), quote_make (insert), quote_read (select). Indexes: quotations_org, quotations_pkey, quotations_rfq_id_organisation_id_key.

## readiness_items

`id` uuid required, `country_code` character(2) required → country_config, `kind` text required, `title` text required, `guidance` text required, `official_url` text, `needed` text required, `sector_id` uuid → sectors, `per_bid` boolean required, `active` boolean required, `sort` integer required, `checked_by` uuid → users, `checked_on` date

Rules: r (select), w (all). Indexes: readiness_items_pkey.

## recovery_codes

`id` uuid required, `user_id` uuid required → users, `code_hash` text required, `created_at` timestamp with time zone required, `used_at` timestamp with time zone

Rules: none, so only the system can reach it. Indexes: recovery_codes_code_hash_key, recovery_codes_pkey, recovery_codes_user, recovery_codes_user_id.

## refunds

`id` uuid required, `payment_id` uuid required → payments, `credit_note_id` uuid → invoices, `reference` text required, `amount_minor` bigint required, `reason` text required, `kind` text required, `status` text required, `failure` text, `asked_by` uuid → users, `checked_at` timestamp with time zone, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: refunds_note, refunds_open, refunds_payment, refunds_pkey, refunds_reference_key.

## refused_media

`id` bigint required, `organisation_id` uuid → organisations, `look` bit(64), `provider` text, `video_id` text, `created_at` timestamp with time zone required

Rules: none, so only the system can reach it. Indexes: refused_media_org, refused_media_pkey.

## results

`id` uuid required, `organisation_id` uuid → organisations, `user_id` uuid → users, `kind` text required, `happened_on` date required, `amount` numeric(16,2), `currency` character(3), `people` integer, `jobs_kind` text, `title` text required, `note` text, `helped` text required, `opportunity_id` uuid → opportunities, `rfq_id` uuid → rfqs, `interest_id` uuid → investment_interests, `count_publicly` boolean required, `check_status` text required, `evidence` text, `checked_by` uuid → users, `checked_at` timestamp with time zone, `check_note` text, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select), w (all). Indexes: results_org, results_pkey, results_user.

## rfq_invitations

`id` uuid required, `rfq_id` uuid required → rfqs, `organisation_id` uuid required → organisations, `status` text required, `invited_by` uuid → users, `created_at` timestamp with time zone required

Rules: inv_buyer (all), inv_supplier (select), inv_supplier_reply (update). Indexes: rfq_invitations_organisation_id, rfq_invitations_pkey, rfq_invitations_rfq_id_organisation_id_key.

## rfq_items

`id` uuid required, `rfq_id` uuid required → rfqs, `description` text required, `quantity` numeric(14,3) required, `unit` text required, `sort` integer required

Rules: r (select), w (all). Indexes: rfq_items_pkey, rfq_items_rfq_id.

## rfq_sectors

`rfq_id` uuid required → rfqs, `sector_id` uuid required → sectors

Rules: r (select), w (all). Indexes: rfq_sectors_pkey.

## rfqs

`id` uuid required, `ref` text required, `organisation_id` uuid required → organisations, `title` text required, `description` text required, `visibility` text required, `status` text required, `country_code` character(2) required → country_config, `delivery_location` text, `delivery_terms` text, `quality_requirements` text, `currency` character(3) required, `closes_at` timestamp with time zone, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required, `delivery` text required, `collect_from` text, `goods_rfq_id` uuid → rfqs, `international` boolean required

Rules: rfq_read (select), rfq_write (all). Indexes: rfqs_org, rfqs_pkey, rfqs_public, rfqs_ref_key.

## role_permissions

`role_code` text required → roles, `permission_code` text required → permissions

Rules: read_all (select). Indexes: role_permissions_pkey.

## roles

`code` text required, `scope` text required, `name` text required, `description` text required, `sort` integer required, `built_in` boolean required, `needs_office` boolean required, `retired_at` timestamp with time zone

Rules: read_all (select). Indexes: roles_pkey.

## safety_signals

`id` bigint required, `organisation_id` uuid → organisations, `user_id` uuid → users, `target_type` text required, `target_id` uuid required, `code` text required, `created_at` timestamp with time zone required

Rules: r (select). Indexes: safety_signals_pkey, safety_signals_target_type_target_id_code_key, safety_signals_user_id, signals_org.

## sales_clients

`id` uuid required, `organisation_id` uuid required → organisations, `name` text required, `email` text, `address` text, `vat_number` text, `registration_number` text, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: sales_clients_org, sales_clients_pkey.

## sales_counters

`organisation_id` uuid required → organisations, `kind` text required, `last` integer required

Rules: none, so only the system can reach it. Indexes: sales_counters_pkey.

## sales_details

`organisation_id` uuid required → organisations, `legal_name` text required, `registration_number` text, `address` text required, `email` text, `phone` text, `vat_registered` boolean required, `vat_number` text, `vat_rate` numeric(5,2) required, `prices_include_vat` boolean required, `currency` character(3) required, `bank_name` text, `bank_account_name` text, `bank_account_number` text, `bank_branch_code` text, `bank_swift` text, `other_payment` text, `payment_days` integer required, `note` text, `prefix` text required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: sales_details_pkey.

## sales_invoices

`id` uuid required, `organisation_id` uuid required → organisations, `kind` text required, `number` text, `status` text required, `client_id` uuid → sales_clients, `project_id` uuid → projects, `client_org` uuid → organisations, `credits` uuid → sales_invoices, `reason` text, `issued_on` date, `due_on` date, `currency` character(3) required, `reference` text, `note` text, `lines` jsonb required, `vat_registered` boolean, `prices_include_vat` boolean, `vat_rate` numeric(5,2), `net_minor` bigint required, `vat_minor` bigint required, `total_minor` bigint required, `credited_minor` bigint required, `paid_minor` bigint required, `seller` jsonb, `buyer` jsonb, `sent_at` timestamp with time zone, `sent_count` integer required, `reminded_at` timestamp with time zone, `created_by` uuid → users, `issued_by` uuid → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: sales_invoices_client, sales_invoices_credits, sales_invoices_org, sales_invoices_organisation_id_number_key, sales_invoices_pkey, sales_invoices_project, sales_invoices_received.

## sales_payments

`id` uuid required, `invoice_id` uuid required → sales_invoices, `organisation_id` uuid required → organisations, `paid_on` date required, `amount_minor` bigint required, `how` text required, `reference` text, `created_by` uuid → users, `created_at` timestamp with time zone required

Rules: r (select). Indexes: sales_payments_invoice, sales_payments_organisation_id, sales_payments_pkey.

## saved_opportunities

`id` uuid required, `user_id` uuid required → users, `organisation_id` uuid → organisations, `opportunity_id` uuid required → opportunities, `stage` text required, `notes` text, `remind` boolean required, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: own_or_team (all). Indexes: saved_opportunities_opportunity_id, saved_opportunities_pkey, saved_opportunities_user_id, saved_personal, saved_team.

## saved_searches

`id` uuid required, `user_id` uuid required → users, `organisation_id` uuid → organisations, `name` text required, `filters` jsonb required, `frequency` text required, `last_run_at` timestamp with time zone required, `created_at` timestamp with time zone required

Rules: own_or_team (all). Indexes: saved_searches_due, saved_searches_organisation_id, saved_searches_pkey, saved_searches_user_id.

## sector_facts

`id` uuid required, `sector_id` uuid required → sectors, `code` text required, `kind` text required, `country_code` character(2), `title` text required, `body` text required, `source_name` text required, `source_url` text required, `checked_on` date required, `check_again_on` date required, `sort` integer required, `active` boolean required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: everyone_reads (select). Indexes: sector_facts_code_key, sector_facts_of, sector_facts_pkey, sector_facts_sector_id.

## sector_fields

`id` uuid required, `sector_id` uuid required → sectors, `key` text required, `label` text required, `help` text, `kind` text required, `unit` text, `options` text[] required, `filterable` boolean required, `active` boolean required, `sort` integer required, `register_name` text, `register_url` text

Rules: r (select), w (all). Indexes: sector_fields_key_key, sector_fields_pkey.

## sector_links

`sector_id` uuid required → sectors, `needs_id` uuid required → sectors, `why` text required, `sort` integer required

Rules: everyone_reads (select). Indexes: sector_links_back, sector_links_pkey.

## sector_tools

`id` uuid required, `sector_id` uuid required → sectors, `label` text required, `text` text required, `path` text required, `feature` text → feature_flags, `sort` integer required

Rules: everyone_reads (select). Indexes: sector_tools_pkey, sector_tools_sector_id_path_key.

## sectors

`id` uuid required, `code` text required, `name` text required, `parent_id` uuid → sectors, `isic` text, `keywords` text[] required, `status` text required, `sort` integer required, `intro` text, `featured` boolean required, `area` text required, `caution` text, `check_first` boolean required, `check_guide` text

Rules: feed_worker_reads (select), read_all (select), staff_sectors (all). Indexes: sectors_code_key, sectors_pkey.

## service_fees

`code` text required, `name` text required, `description` text required, `price_minor` integer, `currency` character(3) required, `is_public` boolean required, `updated_at` timestamp with time zone required

Rules: read_fees (select), staff_fees (all). Indexes: service_fees_pkey.

## showcases

`id` uuid required, `organisation_id` uuid required → organisations, `project_id` uuid → projects, `slug` text required, `title` text required, `summary` text required, `kind` text required, `stage` text required, `country_code` character(2) required → country_config, `place` text, `started_on` date, `finished_on` date, `client_name` text, `client_agreed` boolean required, `status` text required, `review_note` text, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `published_at` timestamp with time zone, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: showcases_live, showcases_org, showcases_pkey, showcases_project_id_key, showcases_slug_key, showcases_waiting.

## site_changes

`id` uuid required, `key` text required → site_fields, `value` jsonb required, `note` text, `status` text required, `author_id` uuid → users, `reviewer_id` uuid → users, `publish_at` timestamp with time zone, `published_at` timestamp with time zone, `created_at` timestamp with time zone required

Rules: r (select), w (insert). Indexes: one_live_site_value, site_changes_key, site_changes_pkey.

## site_fields

`key` text required, `section` text required, `label` text required, `help` text, `kind` text required, `max_length` integer required, `required` boolean required, `second_person` boolean required, `value` jsonb required, `sort` integer required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: site_fields_pkey.

## site_notices

`id` uuid required, `title` text required, `body` text required, `link` text, `level` text required, `surface` text required, `signed_in_only` boolean required, `status` text required, `starts_at` timestamp with time zone required, `ends_at` timestamp with time zone required, `created_by` uuid required → users, `created_at` timestamp with time zone required

Rules: r (select), w (all). Indexes: site_notices_pkey.

## site_redirects

`from_path` text required, `to_path` text required, `created_by` uuid → users, `created_at` timestamp with time zone required

Rules: r (select), w (all). Indexes: site_redirects_pkey.

## skills_entries

`id` uuid required, `user_id` uuid required → users, `kind` text required, `title` text required, `organisation` text, `started_on` date, `ended_on` date, `description` text, `url` text, `verification_status` text required, `created_at` timestamp with time zone required

Rules: own (all), skills_entries_shared (select). Indexes: skills_entries_pkey, skills_entries_user_id.

## skills_profiles

`user_id` uuid required → users, `headline` text required, `summary` text, `skills` text[] required, `work_types` text[] required, `visibility` text required, `updated_at` timestamp with time zone required

Rules: own (all), skills_shared (select). Indexes: skills_profiles_pkey.

## source_import_runs

`id` uuid required, `source_id` uuid required → data_sources, `started_at` timestamp with time zone required, `finished_at` timestamp with time zone, `status` text required, `fetched` integer required, `created` integer required, `updated` integer required, `unchanged` integer required, `duplicates` integer required, `failed` integer required, `error` text

Rules: runs_read (select). Indexes: import_runs_latest, source_import_runs_pkey.

## source_records

`id` uuid required, `source_id` uuid required → data_sources, `run_id` uuid → source_import_runs, `external_id` text required, `url` text, `published_at` timestamp with time zone, `retrieved_at` timestamp with time zone required, `content_hash` text required, `raw` jsonb, `opportunity_id` uuid → opportunities, `duplicate_of` uuid → opportunities, `status` text required, `error` text

Rules: records_read (select). Indexes: source_records_pkey, source_records_source_id_external_id_key.

## sponsored_placements

`id` uuid required, `organisation_id` uuid required → organisations, `placement` text required, `title` text required, `body` text required, `url` text required, `starts_on` date required, `ends_on` date required, `status` text required, `approved_by` uuid → users, `created_at` timestamp with time zone required

Rules: sp_edit (all), sp_read (select). Indexes: sponsored_placements_organisation_id, sponsored_placements_pkey.

## staff_announcements

`id` uuid required, `office_id` uuid → offices, `title` text required, `body` text required, `created_by` uuid required → users, `expires_on` date, `created_at` timestamp with time zone required

Rules: sa_add (insert), sa_read (select). Indexes: staff_announcements_pkey.

## staff_invitations

`id` uuid required, `email` text required, `display_name` text required, `job_title` text required, `role_codes` text[] required, `office_id` uuid → offices, `manager_id` uuid → users, `message` text, `token_hash` text required, `status` text required, `invited_by` uuid required → users, `accepted_by` uuid → users, `expires_at` timestamp with time zone required, `sent_at` timestamp with time zone required, `sent_count` integer required, `created_at` timestamp with time zone required, `answered_at` timestamp with time zone

Rules: r (select). Indexes: one_open_staff_invitation, staff_invitations_pkey, staff_invitations_token_hash_key.

## staff_profiles

`user_id` uuid required → users, `job_title` text required, `office_id` uuid → offices, `manager_id` uuid → users, `employment` text required, `status` text required, `work_languages` text[] required, `started_on` date, `away_until` date, `updated_at` timestamp with time zone required, `locked_at` timestamp with time zone, `locked_by` uuid → users, `lock_reason` text

Rules: sp_dir (select), sp_manage (all). Indexes: staff_profiles_pkey.

## staff_roles

`id` uuid required, `user_id` uuid required → users, `role_code` text required → roles, `granted_by` uuid → users, `created_at` timestamp with time zone required, `ended_at` timestamp with time zone, `office_id` uuid → offices, `reviewed_at` timestamp with time zone, `reviewed_by` uuid → users

Rules: staff_roles_read (select). Indexes: one_active_staff_role, one_owner, staff_roles_pkey, staff_roles_user_id.

## staff_tasks

`id` uuid required, `title` text required, `details` text, `office_id` uuid → offices, `assigned_to` uuid → users, `created_by` uuid required → users, `priority` text required, `due_on` date, `link` text, `status` text required, `done_at` timestamp with time zone, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: st_add (insert), st_edit (update), st_read (select). Indexes: staff_tasks_open, staff_tasks_pkey.

## storage_trash

`path` text required, `place` text required, `added_at` timestamp with time zone required

Rules: none, so only the system can reach it. Indexes: storage_trash_pkey.

## stories

`id` uuid required, `organisation_id` uuid required → organisations, `slug` text required, `kind` text required, `title` text required, `summary` text required, `body` text required, `topic` text required, `minutes` integer, `promotes` boolean required, `source_url` text, `status` text required, `review_note` text, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `published_at` timestamp with time zone, `created_by` uuid required → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select). Indexes: stories_by_merchant, stories_live, stories_pkey, stories_slug_key, stories_waiting.

## subscription_plans

`code` text required, `name` text required, `description` text required, `audience` text required, `price_minor` integer, `currency` character(3) required, `billing_interval` text required, `indicative` boolean required, `on_sale` boolean required, `sort` integer required, `updated_at` timestamp with time zone required, `price_from` boolean required

Rules: read_all (select), staff_plans (update). Indexes: subscription_plans_pkey.

## subscriptions

`id` uuid required, `user_id` uuid → users, `organisation_id` uuid → organisations, `plan_code` text required → subscription_plans, `status` text required, `origin` text required, `note` text, `starts_at` timestamp with time zone required, `ends_at` timestamp with time zone, `granted_by` uuid → users, `billing_interval` text required, `founding_number` integer, `locked_price_minor` integer, `locked_currency` character(3), `auto_renew` boolean required, `card_id` uuid → payment_cards, `cancelled_at` timestamp with time zone, `renewal_notice_for` date

Rules: sub_read (select). Indexes: one_sub_org, one_sub_user, subscriptions_founding_number_key, subscriptions_organisation_id, subscriptions_pkey, subscriptions_user_id.

## support_access

`id` uuid required, `organisation_id` uuid required → organisations, `staff_id` uuid required → users, `reason` text required, `status` text required, `approved_by` uuid → users, `starts_at` timestamp with time zone, `ends_at` timestamp with time zone, `created_at` timestamp with time zone required

Rules: support_ask (insert), support_decide (update), support_read (select). Indexes: support_access_organisation_id, support_access_pkey.

## support_messages

`id` bigint required, `ticket_id` uuid required → support_tickets, `side` text required, `author_id` uuid → users, `internal` boolean required, `body` text required, `created_at` timestamp with time zone required

Rules: r (select). Indexes: support_messages_pkey, support_messages_ticket.

## support_replies

`id` uuid required, `title` text required, `body` text required, `category` text, `created_by` uuid → users, `updated_at` timestamp with time zone required

Rules: r (select), w (all). Indexes: support_replies_pkey.

## support_tickets

`id` uuid required, `ref` text required, `user_id` uuid → users, `name` text required, `email` text required, `organisation_id` uuid → organisations, `guest_keys` text[] required, `channel` text required, `place` text required, `category` text required, `subject` text required, `status` text required, `priority` text required, `country_code` character(2) → country_config, `office_id` uuid → offices, `assigned_to` uuid → users, `first_reply_due` timestamp with time zone, `first_replied_at` timestamp with time zone, `solved_at` timestamp with time zone, `rating` integer, `rating_note` text, `customer_read_at` timestamp with time zone required, `last_customer_at` timestamp with time zone required, `last_staff_at` timestamp with time zone, `customer_told_at` timestamp with time zone, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: r (select), u (update). Indexes: support_tickets_organisation_id, support_tickets_pkey, support_tickets_ref_key, tickets_member, tickets_mine, tickets_open, tickets_recent.

## system_settings

`key` text required, `value` jsonb required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: staff_settings (all). Indexes: system_settings_pkey.

## trade_area_members

`area_code` text required → trade_areas, `country_code` character(2) required, `status` text required, `note` text, `source_url` text required, `checked_on` date required, `check_again_on` date required

Rules: everyone_reads (select). Indexes: trade_area_members_pkey.

## trade_areas

`code` text required, `name` text required, `kind` text required, `lowers` text required, `needs` text required, `proof` text, `rank` integer required, `source_url` text required, `checked_on` date required, `check_again_on` date required, `active` boolean required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: everyone_reads (select). Indexes: trade_areas_pkey.

## trade_rules

`id` uuid required, `code` text required, `topic` text required, `area_code` text → trade_areas, `country_code` character(2), `audience` text required, `title` text required, `body` text required, `source_url` text required, `checked_on` date required, `check_again_on` date required, `sort` integer required, `active` boolean required, `updated_by` uuid → users, `updated_at` timestamp with time zone required, `produce` text[] required

Rules: everyone_reads (select). Indexes: trade_rules_area_code, trade_rules_code_key, trade_rules_pkey.

## transport_papers

`id` uuid required, `organisation_id` uuid required → organisations, `requirement_code` text required → transport_requirements, `applies` boolean required, `details` text required, `number` text, `valid_until` date, `file_id` uuid → files, `status` text required, `source` text, `note` text, `confirmed_until` date, `reviewed_by` uuid → users, `reviewed_at` timestamp with time zone, `created_by` uuid required → users, `created_at` timestamp with time zone required

Rules: r (select). Indexes: transport_paper_confirmed, transport_paper_waiting, transport_papers_organisation_id, transport_papers_pkey, transport_papers_queue.

## transport_requirements

`code` text required, `country_code` character(2) required → country_config, `rule_code` text required → trade_rules, `mode` text required, `applies` text required, `title` text required, `ask` text required, `how_to_check` text required, `may_not_apply` boolean required, `sort` integer required, `active` boolean required

Rules: r (select). Indexes: transport_requirements_pkey.

## transport_services

`id` uuid required, `organisation_id` uuid required → organisations, `mode` text required, `title` text required, `description` text required, `from_place` text required, `from_country` character(2) required, `to_place` text required, `to_country` character(2) required, `through` text[] required, `cross_border` boolean required, `frequency` text required, `both_ways` boolean required, `goods` text[] required, `dangerous_goods` boolean required, `vehicles` text, `max_load_tonnes` numeric(10,2), `carried_by` text required, `tracking` boolean required, `insured` boolean required, `price_from` numeric(16,2), `currency` character(3), `price_unit` text, `is_public` boolean required, `promised_at` timestamp with time zone, `promised_by` uuid → users, `created_by` uuid → users, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required, `search` tsvector

Rules: r (select), w (all). Indexes: transport_services_org, transport_services_pkey, transport_services_search.

## ui_languages

`code` text required, `name` text required, `english_name` text required, `status` text required, `checked_by` uuid → users, `checked_on` date, `check_note` text, `sort` integer required

Rules: r (select), w (all). Indexes: ui_languages_pkey.

## ui_strings

`language` text required → ui_languages, `key` text required, `value` text required, `updated_by` uuid → users, `updated_at` timestamp with time zone required

Rules: r (select), w (all). Indexes: ui_strings_pkey.

## user_consents

`id` bigint required, `user_id` uuid required → users, `document` text required, `version` text required, `granted` boolean required, `created_at` timestamp with time zone required

Rules: own (all). Indexes: user_consents_pkey, user_consents_user_id.

## user_profiles

`user_id` uuid required → users, `headline` text, `bio` text, `country_code` character(2) → country_config, `region_id` uuid → country_regions, `phone` text, `languages` text[] required, `labels` text[] required, `interests` text[] required, `is_public` boolean required, `updated_at` timestamp with time zone required, `ui_language` text required, `low_data` boolean required, `personalise` boolean required

Rules: feed_worker_reads (select), own (all). Indexes: user_profiles_pkey.

## user_reports

`id` uuid required, `reporter_id` uuid → users, `target_type` text required, `target_id` uuid required, `reason` text required, `details` text, `status` text required, `handled_by` uuid → users, `resolution` text, `created_at` timestamp with time zone required, `resolved_at` timestamp with time zone, `organisation_id` uuid → organisations, `priority` text required

Rules: reports_handle (update), reports_make (insert), reports_read (select). Indexes: reports_open, reports_org, user_reports_pkey.

## user_sectors

`user_id` uuid required → users, `sector_id` uuid required → sectors

Rules: feed_worker_reads (select), own (all). Indexes: user_sectors_pkey.

## user_topics

`user_id` uuid required → users, `code` text required → feed_topics, `created_at` timestamp with time zone required

Rules: feed_worker_reads (select), own (all). Indexes: user_topics_code, user_topics_pkey.

## users

`id` uuid required, `email` text, `display_name` text required, `account_kind` text required, `status` text required, `adult_confirmed_at` timestamp with time zone, `onboarded_at` timestamp with time zone, `last_seen_at` timestamp with time zone, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: feed_worker_reads (select), self (select), self_edit (update). Indexes: users_email_key, users_pkey.

## verification_cases

`id` uuid required, `organisation_id` uuid required → organisations, `level` integer required, `status` text required, `statement` text, `response` text, `requested_by` uuid → users, `assigned_to` uuid → users, `reason_code` text, `decision_note` text, `decided_by` uuid → users, `decided_at` timestamp with time zone, `expires_on` date, `appeal_of` uuid → verification_cases, `created_at` timestamp with time zone required, `updated_at` timestamp with time zone required

Rules: ver_read (select). Indexes: one_open_verification, verification_cases_organisation_id, verification_cases_pkey.

## verification_checks

`id` uuid required, `case_id` uuid required → verification_cases, `check_type` text required, `what_was_checked` text required, `method` text required, `result` text required, `evidence_note` text, `checked_by` uuid → users, `checked_at` timestamp with time zone required

Rules: checks_read (select). Indexes: verification_checks_case_id, verification_checks_pkey.

## verification_files

`case_id` uuid required → verification_cases, `file_id` uuid required → files

Rules: verfiles_read (select). Indexes: verification_files_file_id, verification_files_pkey.

## webhook_deliveries

`id` uuid required, `endpoint_id` uuid required → webhook_endpoints, `event` text required, `payload` jsonb required, `status` text required, `attempts` integer required, `next_attempt_at` timestamp with time zone required, `last_error` text, `response_code` integer, `created_at` timestamp with time zone required

Rules: deliveries_read (select). Indexes: deliveries_due, webhook_deliveries_endpoint_id, webhook_deliveries_pkey.

## webhook_endpoints

`id` uuid required, `organisation_id` uuid required → organisations, `url` text required, `secret` text required, `events` text[] required, `active` boolean required, `failures` integer required, `created_by` uuid required → users, `created_at` timestamp with time zone required

Rules: hooks_read (select). Indexes: webhook_endpoints_organisation_id, webhook_endpoints_pkey.

## webhook_events

`provider` text required, `event_id` text required, `kind` text, `received_at` timestamp with time zone required

Rules: none, so only the system can reach it. Indexes: webhook_events_pkey.

## whatsapp_links

`user_id` uuid required → users, `code_hash` text, `code_expires_at` timestamp with time zone, `phone` text, `linked_at` timestamp with time zone, `paused_at` timestamp with time zone, `created_at` timestamp with time zone required

Rules: r (select). Indexes: whatsapp_links_phone_key, whatsapp_links_pkey.

## whatsapp_outbox

`id` uuid required, `user_id` uuid required → users, `category` text required, `title` text required, `path` text required, `status` text required, `attempts` integer required, `next_attempt_at` timestamp with time zone required, `provider_id` text, `last_error` text, `created_at` timestamp with time zone required, `sent_at` timestamp with time zone

Rules: r (select). Indexes: whatsapp_due, whatsapp_outbox_pkey, whatsapp_outbox_provider_id_key, whatsapp_person.
