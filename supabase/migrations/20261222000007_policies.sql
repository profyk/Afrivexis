-- Row-level security. Every table is locked first, then opened by an explicit policy.
do $$ declare t record; n text; begin
  for t in select tablename from pg_tables where schemaname = 'app' loop
    execute format('alter table app.%I enable row level security', t.tablename);
  end loop;
  -- keep updated_at honest
  for t in select table_name from information_schema.columns c join information_schema.tables b using (table_schema, table_name)
           where c.table_schema = 'app' and c.column_name = 'updated_at' and b.table_type = 'BASE TABLE' loop
    execute format('create trigger touch before update on app.%I for each row execute function app.touch()', t.table_name);
  end loop;
  -- readable by everyone
  foreach n in array array['country_config','country_regions','sectors','permissions','roles','role_permissions','journey_steps',
      'metric_definitions','subscription_plans','plan_entitlements','feature_flags','groups'] loop
    execute format('create policy read_all on app.%I for select using (true)', n);
  end loop;
  -- belongs to one person
  foreach n in array array['user_profiles','user_sectors','user_consents','notification_preferences','learning_progress','journey_progress',
      'business_ideas','follows','blocks','conversation_reads','skills_profiles','skills_entries','idempotency_keys','data_requests','assistant_queries'] loop
    execute format('create policy own on app.%I for all using (user_id = app.uid()) with check (user_id = app.uid())', n);
  end loop;
  -- company details: any member reads, permission needed to write
  foreach n in array array['company_profiles','company_sectors','company_offerings','company_certifications','company_references'] loop
    execute format('create policy member_read on app.%I for select using (app.is_member(organisation_id) or app.support_open(organisation_id))', n);
    execute format('create policy member_write on app.%I for all using (app.can(organisation_id, ''company.edit'')) with check (app.can(organisation_id, ''company.edit''))', n);
  end loop;
end $$;

-- Not available to people at all: only the system role touches these.
revoke all on app.email_outbox, app.email_suppressions, app.webhook_events, app.source_records from app_user;
grant select on app.source_records to app_user;
revoke insert, update, delete on app.permissions, app.roles, app.role_permissions, app.journey_steps from app_user;
revoke update, delete, truncate on app.audit_logs, app.user_consents, app.opportunity_history from app_user;
revoke insert, update, delete on app.people, app.public_companies from app_user;

create policy staff_country on app.country_config for update using (app.staff_can('country.manage'));
create policy staff_flags on app.feature_flags for update using (app.staff_can('flags.manage'));
create policy staff_settings on app.system_settings for all using (app.staff_can('flags.manage'));
create policy staff_sectors on app.sectors for all using (app.staff_can('taxonomy.edit')) with check (app.staff_can('taxonomy.edit'));
create policy staff_groups on app.groups for all using (app.staff_can('content.edit')) with check (app.staff_can('content.edit'));
create policy staff_plans on app.subscription_plans for update using (app.staff_can('plans.manage'));

create policy self on app.users for select using (id = app.uid() or app.shares_org(id) or app.staff_can('users.find'));
create policy self_edit on app.users for update using (id = app.uid()) with check (id = app.uid());
revoke update on app.users from app_user;
grant update (display_name, onboarded_at, last_seen_at, updated_at) on app.users to app_user;

create policy org_read on app.organisations for select using (app.is_member(id) or app.staff_can('orgs.find'));
create policy org_edit on app.organisations for update using (app.can(id, 'org.edit')) with check (app.can(id, 'org.edit'));
revoke insert, update, delete on app.organisations from app_user;
grant update (name, buys, supplies, registration_number, official_url, updated_at) on app.organisations to app_user;
create policy members_read on app.organisation_members for select using (app.can(organisation_id, 'members.read') or user_id = app.uid() or app.staff_can('orgs.find'));
create policy member_roles_read on app.member_roles for select using (exists (select 1 from app.organisation_members m where m.id = membership_id));
revoke insert, update, delete on app.organisation_members, app.member_roles, app.staff_roles, app.staff_role_requests from app_user;
create policy staff_roles_read on app.staff_roles for select using (user_id = app.uid() or app.staff_can('staff.manage'));
create policy staff_requests_read on app.staff_role_requests for select using (app.staff_can('staff.manage'));
create policy inv_read on app.invitations for select using (app.can(organisation_id, 'members.invite'));
revoke insert, update, delete on app.invitations from app_user;
create policy join_own on app.join_requests for select using (user_id = app.uid() or app.can(organisation_id, 'members.invite'));
create policy join_ask on app.join_requests for insert with check (user_id = app.uid() and status = 'open');
revoke update, delete on app.join_requests from app_user;
create policy support_read on app.support_access for select using (staff_id = app.uid() or app.can(organisation_id, 'org.read') or app.staff_can('audit.read'));
create policy support_ask on app.support_access for insert with check (staff_id = app.uid() and status = 'requested' and app.staff_can('support.request'));
create policy support_decide on app.support_access for update using (app.can(organisation_id, 'support.approve'));

create policy cases_staff on app.admin_cases for select using (app.staff_can('cases.read') or (user_id = app.uid() and kind in ('suspension','appeal')));
revoke insert, update, delete on app.admin_cases from app_user;
create policy audit_write on app.audit_logs for insert with check (actor_id is not distinct from app.uid());
create policy audit_read on app.audit_logs for select using (app.staff_can('audit.read') or (organisation_id is not null and app.can(organisation_id, 'activity.read')));
create policy notif_read on app.notifications for select using (user_id = app.uid());
create policy notif_mark on app.notifications for update using (user_id = app.uid());
revoke insert, delete on app.notifications from app_user;
create policy reports_make on app.user_reports for insert with check (reporter_id = app.uid());
create policy reports_read on app.user_reports for select using (reporter_id = app.uid() or app.staff_can('reports.handle') or app.staff_can('corrections.handle'));
create policy reports_handle on app.user_reports for update using (app.staff_can('reports.handle') or app.staff_can('corrections.handle'));

create policy files_read on app.files for select using (
  is_public or user_id = app.uid()
  or (organisation_id is not null and (case when purpose = 'quotation' then app.can(organisation_id, 'quote.read') when purpose = 'rfq' then app.can(organisation_id, 'rfq.manage') else app.can(organisation_id, 'docs.read') end))
  or exists (select 1 from app.verification_files v join app.verification_cases c on c.id = v.case_id where v.file_id = files.id and c.assigned_to = app.uid() and app.staff_can('verify.decide'))
  or exists (select 1 from app.quotation_files q where q.file_id = files.id and app.quote_visible(q.quotation_id)));
revoke insert, update, delete on app.files from app_user;

-- Opportunities
create policy src_read on app.data_sources for select using (true);
create policy src_edit on app.data_sources for all using (app.staff_can('sources.edit')) with check (app.staff_can('sources.edit'));
create policy runs_read on app.source_import_runs for select using (app.staff_can('sources.edit'));
revoke insert, update, delete on app.source_import_runs from app_user;
create policy records_read on app.source_records for select using (app.staff_can('sources.edit'));
create policy opp_read on app.opportunities for select using (app.opp_public(status) or app.staff_can('opps.edit') or (submitted_by_org is not null and app.can(submitted_by_org, 'opps.submit')));
create policy opp_staff on app.opportunities for all using (app.staff_can('opps.edit')) with check (app.staff_can('opps.edit') and (status <> 'verified_active' or app.staff_can('opps.publish')));
create policy opp_submit on app.opportunities for insert with check (submitted_by_org is not null and status = 'under_review' and app.can(submitted_by_org, 'opps.submit'));
do $$ declare t text; begin
  foreach t in array array['opportunity_sectors','opportunity_requirements','opportunity_documents','opportunity_history'] loop
    execute format('create policy opp_child_read on app.%I for select using (app.opp_visible(opportunity_id))', t);
    if t <> 'opportunity_history' then
      execute format('create policy opp_child_write on app.%I for all using (app.staff_can(''opps.edit'')) with check (app.staff_can(''opps.edit''))', t);
      execute format('create policy opp_child_submit on app.%I for insert with check (exists (select 1 from app.opportunities o where o.id = opportunity_id and o.submitted_by_org is not null and o.status = ''under_review'' and app.can(o.submitted_by_org, ''opps.submit'')))', t);
    end if;
  end loop;
  foreach t in array array['saved_opportunities','saved_searches'] loop
    execute format('create policy own_or_team on app.%I for all using ((organisation_id is null and user_id = app.uid()) or (organisation_id is not null and app.can(organisation_id, ''opps.team''))) with check (user_id = app.uid() and (organisation_id is null or app.can(organisation_id, ''opps.team'')) or (organisation_id is not null and app.can(organisation_id, ''opps.team'')))', t);
  end loop;
end $$;
create policy history_note on app.opportunity_history for insert with check (app.staff_can('opps.edit') and actor_id = app.uid());
create policy apply_own on app.applications for all using (user_id = app.uid()) with check (user_id = app.uid() and status in ('submitted','withdrawn'));
create policy apply_host on app.applications for select using (exists (select 1 from app.opportunities o where o.id = opportunity_id and o.submitted_by_org is not null and app.can(o.submitted_by_org, 'opps.submit')));
create policy apply_host_edit on app.applications for update using (exists (select 1 from app.opportunities o where o.id = opportunity_id and o.submitted_by_org is not null and app.can(o.submitted_by_org, 'opps.submit')));
revoke update on app.applications from app_user;
grant update (status, message, share_skills_profile, updated_at) on app.applications to app_user;
create policy skills_shared on app.skills_profiles for select using (visibility = 'members' and app.uid() is not null);
create policy skills_entries_shared on app.skills_entries for select using (exists (select 1 from app.skills_profiles s where s.user_id = skills_entries.user_id and s.visibility = 'members') and app.uid() is not null);

-- Verification
create policy ver_read on app.verification_cases for select using (app.can(organisation_id, 'docs.manage') or app.staff_can('verify.decide'));
revoke insert, update, delete on app.verification_cases, app.verification_checks, app.verification_files from app_user;
create policy checks_read on app.verification_checks for select using (exists (select 1 from app.verification_cases c where c.id = case_id));
create policy verfiles_read on app.verification_files for select using (exists (select 1 from app.verification_cases c where c.id = case_id and (c.assigned_to = app.uid() or app.can(c.organisation_id, 'docs.manage'))));

-- Network
create policy conn_read on app.connections for select using (app.can(from_org, 'network.request') or app.can(to_org, 'network.request'));
create policy conn_ask on app.connections for insert with check (app.can(from_org, 'network.request') and requested_by = app.uid() and status = 'pending');
-- Decisions run in the API after it checks which side is acting, so people hold no update right.
revoke update, delete on app.connections, app.person_connections from app_user;
create policy pconn on app.person_connections for select using (app.uid() in (from_user, to_user));
create policy pconn_ask on app.person_connections for insert with check (from_user = app.uid() and status = 'pending');
create policy conv_read on app.conversations for select using (app.in_conversation(id));
create policy party_read on app.conversation_parties for select using (app.in_conversation(conversation_id));
revoke insert, update, delete on app.conversations, app.conversation_parties from app_user;
create policy msg_read on app.messages for select using (app.in_conversation(conversation_id));
create policy msg_send on app.messages for insert with check (sender_id = app.uid() and app.in_conversation(conversation_id) and (sender_org is null or app.can(sender_org, 'network.request')));
revoke update, delete on app.messages from app_user;

-- Procurement
create policy rfq_read on app.rfqs for select using (app.can(organisation_id, 'rfq.manage') or app.support_open(organisation_id) or (status <> 'draft' and visibility = 'public') or app.rfq_visible(id));
create policy rfq_write on app.rfqs for all using (app.can(organisation_id, 'rfq.manage')) with check (app.can(organisation_id, 'rfq.manage'));
do $$ declare t text; begin
  foreach t in array array['rfq_sectors','rfq_items'] loop
    execute format('create policy r on app.%I for select using (app.rfq_visible(rfq_id))', t);
    execute format('create policy w on app.%I for all using (app.rfq_buyer(rfq_id)) with check (app.rfq_buyer(rfq_id))', t);
  end loop;
end $$;
create policy inv_buyer on app.rfq_invitations for all using (app.rfq_buyer(rfq_id)) with check (app.rfq_buyer(rfq_id));
create policy inv_supplier on app.rfq_invitations for select using (app.can(organisation_id, 'quote.read'));
create policy inv_supplier_reply on app.rfq_invitations for update using (app.can(organisation_id, 'quote.manage')) with check (app.can(organisation_id, 'quote.manage'));
revoke update on app.rfq_invitations from app_user;
grant update (status) on app.rfq_invitations to app_user;
create policy quote_read on app.quotations for select using (app.can(organisation_id, 'quote.read') or app.support_open(organisation_id) or (status not in ('draft','withdrawn') and app.rfq_buyer(rfq_id)));
create policy quote_make on app.quotations for insert with check (app.can(organisation_id, 'quote.manage') and app.rfq_visible(rfq_id));
create policy quote_edit on app.quotations for update using (app.can(organisation_id, 'quote.manage') and status in ('draft','submitted')) with check (app.can(organisation_id, 'quote.manage') and status in ('draft','submitted','withdrawn'));
revoke delete on app.quotations from app_user;
create policy qi_read on app.quotation_items for select using (app.quote_visible(quotation_id));
create policy qi_write on app.quotation_items for all using (app.quote_supplier(quotation_id)) with check (app.quote_supplier(quotation_id));
create policy qf_read on app.quotation_files for select using (app.quote_visible(quotation_id));
create policy qf_write on app.quotation_files for all using (app.quote_supplier(quotation_id)) with check (app.quote_supplier(quotation_id) and exists (select 1 from app.files f where f.id = file_id));
create policy cl_read on app.clarifications for select using (app.rfq_buyer(rfq_id) or app.can(organisation_id, 'quote.read'));
create policy cl_ask on app.clarifications for insert with check (asked_by = app.uid() and answer is null and app.can(organisation_id, 'quote.manage') and app.rfq_visible(rfq_id));
create policy cl_answer on app.clarifications for update using (app.rfq_buyer(rfq_id));
create policy out_read on app.procurement_outcomes for select using (app.rfq_buyer(rfq_id));
create policy out_write on app.procurement_outcomes for insert with check (app.rfq_buyer(rfq_id));

-- Content, impact, programmes, events, groups
create policy art_read on app.articles for select using (status = 'published' or app.staff_can('content.edit'));
create policy art_edit on app.articles for all using (app.staff_can('content.edit')) with check (app.staff_can('content.edit') and (kind <> 'legal' or status <> 'published' or app.staff_can('legal.publish')));
create policy as_read on app.article_sources for select using (app.article_visible(article_id));
create policy as_edit on app.article_sources for all using (app.staff_can('content.edit')) with check (app.staff_can('content.edit'));
create policy mentor_read on app.mentor_profiles for select using (user_id = app.uid() or (status = 'listed' and app.uid() is not null) or app.staff_can('content.edit'));
create policy mentor_own on app.mentor_profiles for insert with check (user_id = app.uid() and status = 'pending');
create policy mentor_edit on app.mentor_profiles for update using (user_id = app.uid());
revoke update on app.mentor_profiles from app_user;
grant update (headline, about, topics, country_code, availability, updated_at) on app.mentor_profiles to app_user;
create policy mreq on app.mentor_requests for select using (app.uid() in (mentor_id, user_id));
create policy mreq_ask on app.mentor_requests for insert with check (user_id = app.uid() and status = 'pending');
create policy mreq_decide on app.mentor_requests for update using (mentor_id = app.uid());
create policy prog_read on app.programmes for select using ((is_public and status in ('active','completed')) or app.can(organisation_id, 'programme.manage') or app.in_programme(id));
create policy prog_edit on app.programmes for all using (app.can(organisation_id, 'programme.manage')) with check (app.can(organisation_id, 'programme.manage'));
create policy coh_read on app.cohorts for select using (app.programme_manager(programme_id) or app.in_programme(programme_id));
create policy coh_edit on app.cohorts for all using (app.programme_manager(programme_id)) with check (app.programme_manager(programme_id));
create policy cm_read on app.cohort_members for select using (user_id = app.uid() or app.cohort_manager(cohort_id));
create policy cm_edit on app.cohort_members for update using (user_id = app.uid() or (app.cohort_manager(cohort_id) and consented_at is not null));
revoke insert, delete on app.cohort_members from app_user;
create policy mo_read on app.metric_observations for select using (app.staff_can('impact.record') or (organisation_id is not null and app.can(organisation_id, 'programme.manage')));
create policy mo_write on app.metric_observations for insert with check (recorded_by = app.uid() and basis = 'self_reported' and (app.staff_can('impact.record') or (organisation_id is not null and app.can(organisation_id, 'programme.manage'))));
create policy mo_verify on app.metric_observations for update using (app.staff_can('impact.record'));
create policy assistant_staff on app.assistant_queries for select using (feedback is not null and app.staff_can('corrections.handle'));
create policy ev_read on app.events for select using (status in ('published','cancelled') or app.staff_can('content.edit') or (organisation_id is not null and app.can(organisation_id, 'events.manage')));
create policy ev_edit on app.events for all using ((organisation_id is not null and app.can(organisation_id, 'events.manage')) or app.staff_can('content.edit')) with check (app.staff_can('content.edit') or (organisation_id is not null and app.can(organisation_id, 'events.manage') and status <> 'published'));
create policy er_read on app.event_registrations for select using (user_id = app.uid() or app.event_host(event_id));
create policy er_host on app.event_registrations for update using (app.event_host(event_id));
revoke insert, delete on app.event_registrations from app_user;
create policy gm_own on app.group_members for all using (user_id = app.uid()) with check (user_id = app.uid());
create policy gp_read on app.group_posts for select using (app.in_group(group_id) or app.staff_can('reports.handle'));
create policy gp_write on app.group_posts for insert with check (user_id = app.uid() and app.in_group(group_id));
revoke update, delete on app.group_posts from app_user;
create policy sp_read on app.sponsored_placements for select using ((status = 'approved' and current_date between starts_on and ends_on) or app.staff_can('sponsor.manage'));
create policy sp_edit on app.sponsored_placements for all using (app.staff_can('sponsor.manage')) with check (app.staff_can('sponsor.manage'));
create policy sub_read on app.subscriptions for select using (user_id = app.uid() or (organisation_id is not null and app.can(organisation_id, 'billing.read')) or app.staff_can('plans.manage'));
revoke insert, update, delete on app.subscriptions from app_user;
-- Only a reviewer can mark a certificate as checked, or a skills entry as checked.
revoke insert, update on app.company_certifications, app.skills_entries from app_user;
grant insert (organisation_id, name, issuer, number, valid_until, is_public, file_id), update (name, issuer, number, valid_until, is_public, file_id) on app.company_certifications to app_user;
grant insert (user_id, kind, title, organisation, started_on, ended_on, description, url), update (title, organisation, started_on, ended_on, description, url) on app.skills_entries to app_user;
