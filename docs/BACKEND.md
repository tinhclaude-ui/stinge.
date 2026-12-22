# Stinge backend (phase 2)

The backend is a **Supabase** project: a hosted Postgres database with sign-in built in. Everything Stinge needs to store and every rule that matters lives in [`supabase/schema.sql`](../supabase/schema.sql):

| Part | What it does |
|---|---|
| `profiles` | One row per member: name, title, city, bio, education, past jobs, who invited them. Email and phone stay in Supabase Auth, so other members never see them. |
| `investor_details` | Investor type, check sizes ($50 to $1M), stages, sectors, what they look for. |
| `startups`, `startup_members` | Startups and their teams. The owner joins the team automatically. Only founders can own one. |
| `invites` | Invite codes. Joining uses one up and gives you 3 of your own. |
| `swipes` | Likes and passes. Founders swipe on investors, investors swipe on startups. **10 likes a week**, enforced by the database and reset at midnight Monday, Pacific time (San Francisco). |
| `matches` | Created automatically when both sides like each other. Every teammate on the startup sees the match. |
| `messages`, `match_pins` | Chat and pinned matches. Only people on the match can read or send. **Unmatch** ends the conversation for both sides for good; the messages are kept hidden so admins can review a report. |
| `coffee_requests` | Locked until **each side sends 3 messages of 20+ characters**. The other person has to accept. |
| `blocks`, `reports` | Blocking hides people both ways. Reports are visible to the reporter and admins only. |

Every table has Row Level Security turned on, so the browser can only read or change what the rules allow. Nobody can skip the invite, make themselves an admin, read someone else's chat, or get past the weekly limit by editing the page.

## Tested

`supabase/tests/run_tests.py` loads the schema into a throwaway local Postgres, then acts as different members and checks 73 rules. It covers invites, the like limit, matching, chat privacy, the coffee unlock, unmatching, blocking, reports and admin-only tools. All 73 passed on Postgres 16.

```bash
python3 supabase/tests/run_tests.py -h <host> -p <port> -U postgres
```

The tests use a small stand-in for Supabase Auth (`supabase/tests/local_auth_stub.sql`). They haven't been run against a real Supabase project yet. That's step 6 below.

## On/off switch

`js/config.js` has `live: false` right now, so the site runs only the offline demo (code DEMO-BOS). Nothing in Supabase is deleted: the tables, your admin profile and the team invite codes stay. Before switching `live` back to `true`:

1. Buy the domain and point the site at it.
2. In Supabase, set **Site URL** and **Redirect URLs** (Authentication → URL Configuration) to the new address.
3. Connect Brevo (Authentication → SMTP Settings) with a sender on the new domain, using a freshly generated SMTP key.
4. Free projects pause after a week with little activity. If it's paused, resume it from the dashboard.

## Setting it up (about 15 minutes)

1. **Create a Supabase account and project** at supabase.com. The Free plan is enough for a pilot. Two catches: free projects **pause after a week with little activity** (you resume them from the dashboard), and you get 2 active free projects.
2. **Load the schema.** In the project, open **SQL Editor**, paste all of `supabase/schema.sql` and click **Run**. Run it only once on a new project.
3. **Turn on email sign-in.** Go to **Authentication → Providers → Email** and make sure it's on. Stinge signs people in with an emailed link, so there are no passwords to store.
4. **Set the site address.** Under **Authentication → URL Configuration**, set **Site URL** to the GitHub Pages address (for example `https://tinhclaude-ui.github.io/stinge./`), and add it under **Redirect URLs**.
5. **Turn on live chat.** In **Database → Publications** (or the table's Realtime switch), enable Realtime for the `messages` table.
6. **Connect the site.** Copy `js/config.example.js` to `js/config.js` and paste in the **Project URL** and the **anon / publishable key** from **Project Settings → API**. That key is meant to be public. **Never** put the `service_role` / secret key in the site or on GitHub.
7. **Make yourself the first admin.** Open the site and sign in with your email once, so Supabase creates your account. Then run this in the SQL Editor, using your own email and name:
   ```sql
   insert into public.profiles (id, role, name, is_admin, tos_accepted_at)
   select id, 'founder', 'Tinh Nguyen', true, now() from auth.users where email = 'YOUR-EMAIL';

   -- First invite codes, from "the Stinge team":
   insert into public.invites (code) values ('STG-BOS-0001'), ('STG-BOS-0002'), ('STG-BOS-0003');
   ```
   After this, admins can make more codes from the site (`StingeAPI.adminMakeInvites`).

## What's built and what's next

- [x] Database tables, rules and security (`supabase/schema.sql`)
- [x] Tests for those rules (`supabase/tests/`)
- [x] `js/api.js`: every call the page needs (sign in, join, profiles, startups, discover, swipes, matches, chat, coffee, invites, blocking, reports, admin tools)
- [x] Connect `index.html` to `js/api.js`. When `js/config.js` loads, the page runs on real data: email sign-in, joining with an invite, Discover, likes, matches, chat, coffee chats, unmatch and report, invites, settings, and admin reset and reports. Without `js/config.js` (or with `#demo` at the end of the address) it runs the offline demo, so it still works for showing people.
- [x] Tests for the live page: `tests/test_live_ui.py` clicks through live mode against a fake database (`tests/mock-api.js`). 36 checks, all passing. This proves the page calls the right things; it doesn't prove the real project is set up.
- [x] Schema loaded on the real project (Dec 22, 2026), Realtime on for `messages`, Supabase security check reviewed
- [ ] Try it on the real project (GitHub Pages + your Supabase)
- [ ] Profile photos (Supabase Storage)
- [ ] Email when you get a match or a coffee request
- [ ] Admin page: review reports, remove fake profiles

## Known gaps

- **Accredited status is self-reported.** The database records the date someone confirmed it, but doesn't verify it. Ask a lawyer how much checking we need before launch.
- **Matching is one investor to one startup.** If a founder is on two startups, a single like from an investor matches only the startup the investor liked.
- **No rate limit on messages yet.** Someone could spam a match they're already on. Blocking stops it, but a per-minute limit should come before launch.
