/* Stinge API: the one place the page talks to the database.
 *
 * Needs, before this file:
 *   1. supabase-js v2 from a CDN:
 *      <script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>
 *   2. js/config.js, which sets window.STINGE_CONFIG = { url, anonKey }
 *      (copy js/config.example.js; see docs/BACKEND.md).
 *
 * If no config is found, StingeAPI.enabled is false and the page keeps
 * running as the offline demo.
 *
 * Every function returns { data, error }. error is a plain sentence a
 * person can read (the database rules write them that way).
 */
(function () {
  const cfg = window.STINGE_CONFIG || {};
  const enabled = !!(cfg.url && cfg.anonKey && window.supabase);
  const db = enabled ? window.supabase.createClient(cfg.url, cfg.anonKey) : null;

  // Turn a Supabase result into { data, error } with a readable message.
  const wrap = async (p) => {
    try {
      const { data, error } = await p;
      return { data: data ?? null, error: error ? (error.message || "Something went wrong.") : null };
    } catch (e) {
      return { data: null, error: "Couldn't reach Stinge. Check your connection and try again." };
    }
  };
  const me = async () => (await db.auth.getUser()).data.user;

  const api = {
    enabled,

    // ---------- Signing in (email link, no password to store) ----------
    signIn: (email) => wrap(db.auth.signInWithOtp({ email, options: { emailRedirectTo: location.origin + location.pathname } })),
    signOut: () => wrap(db.auth.signOut()),
    session: async () => (await db.auth.getSession()).data.session,
    onAuth: (fn) => db.auth.onAuthStateChange((_event, session) => fn(session)),

    // ---------- Joining with an invite ----------
    // role: 'founder' | 'investor'. Returns your 3 new invite codes.
    join: (code, role, name, acceptedTerms, accredited) =>
      wrap(db.rpc("join_stinge", { invite_code: code, p_role: role, p_name: name, accepted_terms: acceptedTerms, accredited: !!accredited })),

    // ---------- Your profile ----------
    myProfile: async () => {
      const u = await me(); if (!u) return { data: null, error: null };
      return wrap(db.from("profiles").select("*, investor_details(*)").eq("id", u.id).maybeSingle());
    },
    // fields: any of name, title, city, bio, edu (array), jobs (array), avatar_url
    saveProfile: async (fields) => wrap(db.from("profiles").update(fields).eq("id", (await me()).id).select().single()),
    // fields: kind, min_check, max_check, stages, sectors, looks_for
    saveInvestorDetails: async (fields) => wrap(db.from("investor_details").update(fields).eq("user_id", (await me()).id).select().single()),

    // ---------- Startups ----------
    myStartups: async () => wrap(db.from("startup_members").select("member_title, startups(*)").eq("user_id", (await me()).id)),
    // fields: name, line, stage, raise_amount, sectors, city, traction, website
    createStartup: async (fields) => wrap(db.from("startups").insert({ ...fields, owner_id: (await me()).id }).select().single()),
    saveStartup: (id, fields) => wrap(db.from("startups").update(fields).eq("id", id).select().single()),
    startup: (id) => wrap(db.from("startups").select("*, startup_members(member_title, profiles(id, name, title, city, bio, edu, jobs, avatar_url, invited_by))").eq("id", id).single()),
    person: (id) => wrap(db.from("profiles").select("id, name, title, city, bio, edu, jobs, avatar_url, role, invited_by, investor_details(*), startup_members(startups(id, name))").eq("id", id).single()),
    // Name of whoever invited this person ("the Stinge team" if nobody).
    inviterName: async (invitedBy) => {
      if (!invitedBy) return "the Stinge team";
      const r = await wrap(db.from("profiles").select("name").eq("id", invitedBy).maybeSingle());
      return (r.data && r.data.name) || "a Stinge member";
    },
    email: async () => ((await me()) || {}).email || "",

    // ---------- Discover ----------
    discoverInvestors: (n = 20) => wrap(db.rpc("discover_investors", { max_rows: n })),
    discoverStartups: (n = 20) => wrap(db.rpc("discover_startups", { max_rows: n })),
    likesLeft: () => wrap(db.rpc("likes_left")),
    // Founders like investors; investors like startups. action: 'like' | 'pass'
    swipeInvestor: async (investorId, action) =>
      wrap(db.from("swipes").insert({ from_user: (await me()).id, target_investor: investorId, action })),
    swipeStartup: async (startupId, action) =>
      wrap(db.from("swipes").insert({ from_user: (await me()).id, target_startup: startupId, action })),

    // ---------- Matches and chat ----------
    matches: () => wrap(db.from("matches").select("id, created_at, investor_id, startup_id, profiles!matches_investor_id_fkey(name), startups(name)").order("created_at", { ascending: false })),
    messages: (matchId) => wrap(db.from("messages").select("*").eq("match_id", matchId).order("created_at")),
    send: async (matchId, body) => wrap(db.from("messages").insert({ match_id: matchId, sender: (await me()).id, body })),
    // Calls fn(newMessage) whenever someone sends a message on this match.
    // Needs Realtime turned on for the messages table (docs/BACKEND.md).
    listen: (matchId, fn) => db.channel("m-" + matchId)
      .on("postgres_changes", { event: "INSERT", schema: "public", table: "messages", filter: "match_id=eq." + matchId }, (p) => fn(p.new))
      .subscribe(),
    // Ends the conversation for both people, for good. Messages are kept
    // hidden so admins can still review a safety report.
    unmatch: (matchId) => wrap(db.rpc("unmatch", { match_id: matchId })),
    pin: async (matchId) => wrap(db.from("match_pins").insert({ user_id: (await me()).id, match_id: matchId })),
    unpin: async (matchId) => wrap(db.from("match_pins").delete().eq("match_id", matchId).eq("user_id", (await me()).id)),

    // ---------- Coffee chats ----------
    coffeeUnlocked: (matchId) => wrap(db.rpc("coffee_unlocked", { m: matchId })),
    coffee: (matchId) => wrap(db.from("coffee_requests").select("*").eq("match_id", matchId).order("created_at", { ascending: false })),
    // place: 'cafe' | 'coworking' | 'video'; when: a Date
    askCoffee: async (matchId, place, when) =>
      wrap(db.from("coffee_requests").insert({ match_id: matchId, requested_by: (await me()).id, place, proposed_at: when.toISOString() }).select().single()),
    // answer: 'accepted' | 'declined' | 'cancelled'
    answerCoffee: (requestId, answer) => wrap(db.rpc("respond_coffee", { request_id: requestId, answer })),

    // ---------- Invites ----------
    myInvites: () => wrap(db.from("invites").select("code, used_by, used_at, created_at").order("created_at")),

    // ---------- Safety ----------
    block: async (userId) => wrap(db.from("blocks").insert({ blocker: (await me()).id, blocked: userId })),
    unblock: async (userId) => wrap(db.from("blocks").delete().eq("blocker", (await me()).id).eq("blocked", userId)),
    // reason: fake_profile | false_information | harassment | scam | spam | other
    report: async ({ userId, startupId, reason, details }) =>
      wrap(db.from("reports").insert({ reporter: (await me()).id, reported_user: userId || null, reported_startup: startupId || null, reason, details })),

    // ---------- Admin only (the database refuses everyone else) ----------
    adminResetMyDemo: () => wrap(db.rpc("admin_reset_my_demo")),
    adminMakeInvites: (n = 5) => wrap(db.rpc("admin_make_invites", { how_many: n })),
    adminReports: () => wrap(db.from("reports").select("*, reported:profiles!reports_reported_user_fkey(name), startup:startups(name)").order("created_at", { ascending: false })),
    // status: 'open' | 'reviewing' | 'closed'
    adminSetReportStatus: (id, status) => wrap(db.from("reports").update({ status }).eq("id", id)),
  };

  window.StingeAPI = api;
})();
