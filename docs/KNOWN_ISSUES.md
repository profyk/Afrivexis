# Known issues

| Issue | Effect | What to do |
|---|---|---|
| No live service has been connected | Email, WhatsApp, written AI answers and tender import are tested only with stand-ins | Test each one in staging, see [Launch steps](LAUNCH.md) |
| The app has not run on a real phone | Small faults may appear in keyboards, links and sign-in | Make a `preview` build and test on a cheap Android phone and an iPhone |
| No push notifications | The app shows alerts when opened. Email still arrives | On the [roadmap](ROADMAP.md) |
| File upload is off | Company papers can be listed with dates, not attached | Connect a virus scanner |
| WhatsApp message format is unconfirmed | Alerts could be refused by Meta | Try with Meta's test number before turning it on |
| Four languages are drafts | Wording may be wrong | A fluent speaker checks each in the admin panel |
| All legal documents are drafts | They say so on the page | Lawyer |
| Two South African guides are hidden | They wait for a review | A researcher checks the sources and publishes |
| No country figures yet | The country page says so | Run the worker once with access to `api.worldbank.org` |
| No analytics tool | You see members and queues, not visits | Choose one that respects privacy, then update the cookie notice |
| Payment is not built | Nothing can be sold | Choose a provider after registering the company |
| The staff list of all notices takes about a second at 500,000 | Slower desk work | Filter by status or search |
| Messages refresh every 20 seconds | A short delay | Live updates are on the roadmap |
| The app icon holds the full name | Hard to read when small | Ask a designer for the symbol alone |
| No outside security test | Unknown faults may remain | Before launch |
