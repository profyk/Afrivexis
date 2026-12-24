"""Once a day: which new posts are such a good match that someone wants to hear about them. The backend sends the message, see services/api/app/feed_personal.py."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import UUID

from .db import transaction

MORNING = 5  # UTC, which is 07:00 in South Africa. The same hour as the message about merchants that someone follows
PEOPLE = 1000
# In someone's own country, new since yesterday, and at least two things fit: a chosen topic, a chosen industry, their region.
# Of each topic only the 20 newest a country are compared, so a day with thousands of tenders costs no more than a quiet one.
FIND = """
with people as (select p.user_id, p.country_code, p.region_id from user_profiles p join users u on u.id = p.user_id and u.status = 'active'
    where p.personalise and p.country_code is not null and p.user_id > %(after)s order by p.user_id limit %(n)s),
likes as (select p.user_id, p.country_code, 't:' || t.code as tag from people p join user_topics t on t.user_id = p.user_id union select p.user_id, p.country_code, 's:' || s.code from people p join user_sectors u on u.user_id = p.user_id join sectors s on s.id = u.sector_id),
news as (select * from (select i.kind, i.item_id, i.organisation_id, i.country_code, i.region_id, i.at, t.tag, row_number() over (partition by i.country_code, t.tag order by i.at desc, i.item_id) as place
    from feed_index i cross join lateral unnest(i.tags) t(tag) where i.at >= %(a)s and i.at < %(b)s and not i.sensitive and i.kind <> 'lesson' and t.tag !~ '^w:' and (i.until is null or i.until > now() + interval '2 days')) x where x.place <= 20),
fits as (select l.user_id, n.kind, n.item_id, n.organisation_id, n.region_id, n.at, count(*) as points from likes l join news n on n.country_code = l.country_code and n.tag = l.tag group by 1, 2, 3, 4, 5, 6),
strong as (select f.*, f.points + (f.region_id is not null and f.region_id = p.region_id)::int as total from fits f join people p on p.user_id = f.user_id),
told as (select s.* from strong s where s.total >= 2
    and not exists (select 1 from feed_removed x where x.kind = s.kind and x.item_id = s.item_id)
    and not exists (select 1 from feed_marks m where m.user_id = s.user_id and m.mark = 'hidden' and ((m.kind = s.kind and m.item_id = s.item_id) or (m.kind = 'merchant' and m.item_id = s.organisation_id)))
    and not exists (select 1 from follows w where w.user_id = s.user_id and w.organisation_id = s.organisation_id)
    and not exists (select 1 from organisation_members m where m.user_id = s.user_id and m.organisation_id = s.organisation_id and m.status = 'active')),
done as (insert into feed_notices (user_id, day, posts, kind, item_id)
    select distinct on (user_id) user_id, %(day)s, count(*) over (partition by user_id), kind, item_id from told order by user_id, total desc, at desc, item_id on conflict do nothing returning 1)
select (select max(user_id::text)::uuid from people) as last, (select count(*) from done) as told"""


async def find_matches(now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    until = now.replace(hour=MORNING, minute=0, second=0, microsecond=0)
    if now < until:
        return 0
    async with transaction() as db:
        if not await db.val("select count(*) = 2 from feature_flags where key in ('feed', 'feed_personal') and enabled") or await db.val("select 1 from job_runs where name = 'feed_worker_matches' and last_ok and last_run_at >= %(t)s", t=until):
            return 0
    n, last = 0, UUID(int=0)
    while True:
        async with transaction() as db:
            r = await db.one(FIND, after=last, n=PEOPLE, a=until - timedelta(days=1), b=until, day=until.date())
        if not r or not r["last"]:
            break
        n, last = n + r["told"], r["last"]
    async with transaction() as db:
        await db.run("insert into job_runs values ('feed_worker_matches', now(), true, null, %(n)s) on conflict (name) do update set last_run_at = now(), last_ok = true, last_error = null, last_count = excluded.last_count", n=n)
    return n
