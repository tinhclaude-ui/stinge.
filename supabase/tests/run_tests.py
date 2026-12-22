"""Checks supabase/schema.sql against a throwaway local Postgres.

Usage: python3 supabase/tests/run_tests.py <psql connection args...>
Example: python3 supabase/tests/run_tests.py -h /tmp/pg -p 5433 -U postgres

It creates a fresh database, loads a stand-in for Supabase Auth, loads the
schema, then acts as different signed-in members and checks that the rules
hold. It never touches a real Supabase project.
"""
import subprocess, sys, os, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
CONN = sys.argv[1:] or ["-h", "/tmp/pg", "-p", "5433", "-U", "postgres"]
DB = "stinge_test"

def psql(sql, db=DB, user_id=None):
    if user_id is not None:
        sql = f"begin; set local role authenticated; set local request.jwt.claim.sub = '{user_id}';\n{sql};\ncommit;"
    r = subprocess.run(["psql", *CONN, "-d", db, "-v", "ON_ERROR_STOP=1", "-At", "-q", "-c", sql],
                       capture_output=True, text=True)
    return r.returncode == 0, (r.stdout.strip() if r.returncode == 0 else r.stderr.strip())

passed = failed = 0
def check(name, cond, detail=""):
    global passed, failed
    if cond: passed += 1; print("  PASS", name)
    else: failed += 1; print("  FAIL", name, "->", detail)

def ok(name, sql, user=None, expect=None):
    good, out = psql(sql, user_id=user)
    check(name, good and (expect is None or expect(out)), out)
    return out

def fails(name, sql, user=None, contains=""):
    good, out = psql(sql, user_id=user)
    check(name, (not good) and contains.lower() in out.lower(), out or "it succeeded")

# ---- fresh database ----
psql(f"drop database if exists {DB}", db="postgres")
psql(f"create database {DB}", db="postgres")
for f in ["local_auth_stub.sql", "../schema.sql"]:
    r = subprocess.run(["psql", *CONN, "-d", DB, "-v", "ON_ERROR_STOP=1", "-q", "-f", os.path.join(HERE, f)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print("Loading", f, "failed:\n", r.stderr); sys.exit(1)
print("Schema loaded.")

U = {k: str(uuid.uuid4()) for k in ["admin", "ana", "ken", "dana", "priya", "stranger", "eve"]}
psql("insert into auth.users (id, email) values " + ",".join(f"('{v}','{k}@example.com')" for k, v in U.items()))
# The first admin is created by hand, the way BACKEND.md describes.
psql(f"insert into public.profiles (id, role, name, is_admin, tos_accepted_at) values ('{U['admin']}','founder','Tinh',true,now())")

print("\nInvites and joining")
codes = ok("admin makes Stinge-team invites", "select code from public.admin_make_invites(4)", U["admin"],
           lambda o: len(o.splitlines()) == 4).splitlines()
fails("non-admin can't make team invites", "select public.admin_make_invites(1)", U["stranger"], "admins only")
fails("bad code is rejected", "select public.join_stinge('NOPE-123',  'founder','X',true)", U["stranger"], "not valid")
fails("must accept terms", f"select public.join_stinge('{codes[0]}','founder','Ana',false)", U["ana"], "terms")
fails("investor must confirm accreditation", f"select public.join_stinge('{codes[1]}','investor','Dana',true,false)", U["dana"], "accredited")
my = ok("Ana joins as a founder and gets 3 invites", f"select code from public.join_stinge('{codes[0]}','founder','Ana Lopes',true)",
        U["ana"], lambda o: len(o.splitlines()) == 3).splitlines()
fails("a used code can't be reused", f"select public.join_stinge('{codes[0]}','founder','Eve',true)", U["eve"], "not valid")
fails("can't join twice", f"select public.join_stinge('{codes[2]}','founder','Ana again',true)", U["ana"], "already")
ok("Ken joins with Ana's invite", f"select public.join_stinge('{my[0]}','founder','Ken Tran',true)", U["ken"])
ok("Ken shows as invited by Ana", f"select (select name from public.profiles where id=p.invited_by) from public.profiles p where id='{U['ken']}'",
   U["ken"], lambda o: o == "Ana Lopes")
ok("Dana joins as an investor", f"select public.join_stinge('{codes[1]}','investor','Dana Whitfield',true,true)", U["dana"])
ok("Priya joins as an investor", f"select public.join_stinge('{codes[2]}','investor','Priya Raman',true,true)", U["priya"])
ok("Ana sees only her own invite codes", "select count(*) from public.invites", U["ana"], lambda o: o == "3")
fails("can't make yourself an admin", f"update public.profiles set is_admin=true where id='{U['ana']}'", U["ana"], "permission denied")
ok("not-joined user sees no profiles", "select count(*) from public.profiles", U["stranger"], lambda o: o == "0")
fails("can't skip the invite by inserting a profile", f"insert into public.profiles (id,role,name,tos_accepted_at) values ('{U['stranger']}','founder','Sneaky',now())", U["stranger"], "permission denied")

print("\nProfiles and startups")
ok("Ana edits her own profile", f"update public.profiles set title='CEO', edu=array['MIT, BS, 2020'] where id='{U['ana']}'", U["ana"])
ok("Ana can't edit Ken's profile (0 rows)", f"with u as (update public.profiles set name='hacked' where id='{U['ken']}' returning 1) select count(*) from u", U["ana"], lambda o: o == "0")
st = ok("Ana creates Tidepool Labs", "insert into public.startups (owner_id,name,line,stage,raise_amount,sectors,website) values "
        f"('{U['ana']}','Tidepool Labs','Water sensors','Pre-seed',150000,array['Climate'],'https://tidepool.example') returning id",
        U["ana"]).split("\n")[0]
ok("Ana is added to the team automatically", f"select count(*) from public.startup_members where startup_id='{st}'", U["ana"], lambda o: o == "1")
ok("Ana adds Ken to the team", f"insert into public.startup_members (startup_id,user_id,member_title) values ('{st}','{U['ken']}','CTO')", U["ana"])
fails("investors can't own startups", f"insert into public.startups (owner_id,name) values ('{U['dana']}','Fund Co')", U["dana"], "only founders")
fails("bad website is rejected", f"update public.startups set website='javascript:alert(1)' where id='{st}'", U["ana"], "check constraint")
fails("raise over $1M is rejected", f"update public.startups set raise_amount=2000000 where id='{st}'", U["ana"], "check constraint")
fails("unknown sector is rejected", f"update public.startups set sectors=array['Crypto'] where id='{st}'", U["ana"], "check constraint")
ok("Dana sets check sizes", f"update public.investor_details set min_check=500, max_check=5000, sectors=array['Climate'] where user_id='{U['dana']}'", U["dana"])
fails("min check above max is rejected", f"update public.investor_details set min_check=9000 where user_id='{U['dana']}'", U["dana"], "check constraint")

print("\nSwipes, the weekly limit and matching")
ok("Ana's feed shows both investors", "select count(*) from public.discover_investors()", U["ana"], lambda o: o == "2")
ok("Dana's feed shows the startup", "select count(*) from public.discover_startups()", U["dana"], lambda o: o == "1")
fails("founders can't swipe on startups", f"insert into public.swipes (from_user,target_startup,action) values ('{U['ana']}','{st}','like')", U["ana"], "founders swipe on investors")
fails("can't swipe as someone else", f"insert into public.swipes (from_user,target_investor,action) values ('{U['ken']}','{U['dana']}','like')", U["ana"], "row-level security")
ok("Ana likes Dana", f"insert into public.swipes (from_user,target_investor,action) values ('{U['ana']}','{U['dana']}','like')", U["ana"])
ok("no match yet (one-sided)", "select count(*) from public.matches", U["ana"], lambda o: o == "0")
ok("Dana likes Tidepool -> match", f"insert into public.swipes (from_user,target_startup,action) values ('{U['dana']}','{st}','like')", U["dana"])
mid = ok("Ana sees the match", "select id from public.matches", U["ana"], lambda o: len(o) == 36)
ok("Ken (teammate) sees the match too", "select count(*) from public.matches", U["ken"], lambda o: o == "1")
ok("Priya doesn't see it", "select count(*) from public.matches", U["priya"], lambda o: o == "0")
ok("Ana's feed no longer shows Dana", "select count(*) from public.discover_investors()", U["ana"], lambda o: o == "1")
fails("can't like the same person twice", f"insert into public.swipes (from_user,target_investor,action) values ('{U['ana']}','{U['dana']}','like')", U["ana"], "duplicate")
ok("Ana can't see Dana's swipes", "select count(*) from public.swipes", U["ana"], lambda o: o == "1")
ok("likes_left counts down", "select public.likes_left()", U["ana"], lambda o: o == "9")
# Fill the week: 9 more likes using fake investor rows made by the admin (as the database owner).
fakes = [str(uuid.uuid4()) for _ in range(10)]
psql("insert into auth.users (id) values " + ",".join(f"('{f}')" for f in fakes))
psql("insert into public.profiles (id,role,name,tos_accepted_at,accredited_confirmed_at) values " +
     ",".join(f"('{f}','investor','Fake {i}',now(),now())" for i, f in enumerate(fakes)))
for f in fakes[:9]:
    psql(f"insert into public.swipes (from_user,target_investor,action) values ('{U['ana']}','{f}','like')", user_id=U["ana"])
ok("10 likes used", "select public.likes_left()", U["ana"], lambda o: o == "0")
fails("the 11th like is blocked", f"insert into public.swipes (from_user,target_investor,action) values ('{U['ana']}','{fakes[9]}','like')", U["ana"], "10 likes")
ok("passing still works after the limit", f"insert into public.swipes (from_user,target_investor,action) values ('{U['ana']}','{fakes[9]}','pass')", U["ana"])

print("\nMessages and coffee chats")
ok("Ana messages the match", f"insert into public.messages (match_id,sender,body) values ('{mid}','{U['ana']}','Hi Dana, thanks for the like!')", U["ana"])
fails("Priya can't message a match she's not on", f"insert into public.messages (match_id,sender,body) values ('{mid}','{U['priya']}','hello there friend')", U["priya"], "row-level security")
ok("Priya can't read it (0 rows)", "select count(*) from public.messages", U["priya"], lambda o: o == "0")
fails("coffee is locked at first", f"insert into public.coffee_requests (match_id,requested_by,place,proposed_at) values ('{mid}','{U['ana']}','cafe',now()+interval '2 days')", U["ana"], "unlock")
for i in range(2):
    psql(f"insert into public.messages (match_id,sender,body) values ('{mid}','{U['ken']}','Message number {i} from the founders side')", user_id=U["ken"])
for i in range(3):
    psql(f"insert into public.messages (match_id,sender,body) values ('{mid}','{U['dana']}','Reply number {i} from the investor side')", user_id=U["dana"])
ok("coffee unlocks after 3 real messages each", f"select public.coffee_unlocked('{mid}')", U["ana"], lambda o: o == "t")
cid = ok("Ana asks for coffee", f"insert into public.coffee_requests (match_id,requested_by,place,proposed_at) values ('{mid}','{U['ana']}','cafe',now()+interval '2 days') returning id", U["ana"]).split("\n")[0]
fails("only one open request per match", f"insert into public.coffee_requests (match_id,requested_by,place,proposed_at) values ('{mid}','{U['dana']}','video',now()+interval '3 days')", U["dana"], "duplicate")
fails("Ana can't accept her own request", f"select public.respond_coffee('{cid}','accepted')", U["ana"], "other person")
ok("Dana accepts", f"select status from public.respond_coffee('{cid}','accepted')", U["dana"], lambda o: o == "accepted")

print("\nUnmatching")
fails("Priya can't unmatch a match she's not on", f"select public.unmatch('{mid}')", U["priya"], "not found")
ok("Ken pins the match", f"insert into public.match_pins (user_id,match_id) values ('{U['ken']}','{mid}')", U["ken"])
ok("Dana unmatches", f"select public.unmatch('{mid}')", U["dana"])
ok("the match is gone for Dana", "select count(*) from public.matches", U["dana"], lambda o: o == "0")
ok("and gone for Ana and Ken", "select count(*) from public.matches", U["ken"], lambda o: o == "0")
ok("Ana can't read the old messages", "select count(*) from public.messages", U["ana"], lambda o: o == "0")
fails("Ana can't send new messages", f"insert into public.messages (match_id,sender,body) values ('{mid}','{U['ana']}','Are you still there Dana?')", U["ana"], "row-level security")
ok("the accepted coffee chat was cancelled", f"select status from public.coffee_requests where id='{cid}'", None, lambda o: o == "cancelled")
ok("Ken's pin was removed", "select count(*) from public.match_pins", None, lambda o: o == "0")
fails("unmatching twice fails", f"select public.unmatch('{mid}')", U["dana"], "not found")
ok("a re-like can't bring the match back", f"insert into public.swipes (from_user,target_investor,action) values ('{U['ken']}','{U['dana']}','like'); select count(*) from public.matches where ended_at is null", U["ken"], lambda o: o.endswith("0"))
ok("admin can still read the messages for safety reviews", f"select count(*) from public.messages where match_id='{mid}'", U["admin"], lambda o: int(o) >= 6)

print("\nBlocking, reporting and admin tools")
ok("Priya blocks Ana", f"insert into public.blocks (blocker,blocked) values ('{U['priya']}','{U['ana']}')", U["priya"])
ok("Ana no longer sees Priya", f"select count(*) from public.profiles where id='{U['priya']}'", U["ana"], lambda o: o == "0")
ok("Priya no longer sees Tidepool (Ana's startup)", "select count(*) from public.discover_startups()", U["priya"], lambda o: o == "0")
ok("Ken reports a fake profile", f"insert into public.reports (reporter,reported_user,reason) values ('{U['ken']}','{fakes[0]}','fake_profile')", U["ken"])
ok("Ana can't see Ken's report", "select count(*) from public.reports", U["ana"], lambda o: o == "0")
ok("admin sees all reports", "select count(*) from public.reports", U["admin"], lambda o: o == "1")
fails("non-admin can't reset demo", "select public.admin_reset_my_demo()", U["ana"], "admins only")
psql(f"insert into public.investor_details (user_id) values ('{fakes[0]}')")
psql(f"insert into public.swipes (from_user,target_investor,action) values ('{U['admin']}','{fakes[0]}','like')", user_id=U["admin"])
ok("admin resets their own demo swipes", "select public.admin_reset_my_demo(); select count(*) from public.swipes", U["admin"], lambda o: o.endswith("0"))

print(f"\n{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
