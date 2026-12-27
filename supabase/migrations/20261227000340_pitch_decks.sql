-- A business sends its pitch deck to investors it chooses. Each investor gets it with a message and may answer, as with every introduction.
alter table app.files drop constraint files_purpose_check;
alter table app.files add constraint files_purpose_check check (purpose in ('logo','company_document','verification','quotation','rfq','skills','pitch_deck'));
-- Deleting the file takes the deck back from everyone at once.
alter table app.investment_interests add column deck_file_id uuid references app.files on delete set null, add column deck_sent_at timestamptz, add column deck_opened_at timestamptz;
create index interests_deck on app.investment_interests (deck_file_id) where deck_file_id is not null;
-- Only colleagues who run the business case find a deck among the company's files. An investor opens it through the introduction.
create policy files_deck on app.files as restrictive for select using (purpose <> 'pitch_deck' or app.can(organisation_id, 'investment.manage'));
