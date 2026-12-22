/* A fake StingeAPI for testing the page's live mode without Supabase.
 * Same functions and return shapes as js/api.js, backed by memory.
 * Used only by tests/test_live_ui.py; the real site never loads it.
 */
(function () {
  const ME = "u-me", INV1 = "u-inv1", INV2 = "u-inv2", ST = "s-mine";
  const q = new URLSearchParams(location.search);
  const state = {
    signedIn: q.get("signedin") !== "0" && sessionStorage.getItem("mockOut") !== "1",
    hasProfile: q.get("profile") !== "0",
    me: { id: ME, role: "founder", name: "Tinh Nguyen", title: "CEO", city: "Boston", bio: "", edu: ["Suffolk University, BS Mathematics, 2028"], jobs: [], invited_by: null, is_admin: true, tos_accepted_at: "2026-12-22T15:00:00Z" },
    investors: [
      { id: INV1, name: "Real Angel One", title: "", city: "Boston", bio: "Writes first checks.", edu: [], jobs: [], invited_by: null, invited_by_name: "the Stinge team", kind: "Angel", min_check: 1000, max_check: 25000, stages: ["Pre-seed"], sectors: ["AI"], looks_for: "Fast teams", likesUs: true },
      { id: INV2, name: "Real Angel Two", title: "", city: "Cambridge", bio: "", edu: [], jobs: [], invited_by: ME, invited_by_name: "Tinh Nguyen", kind: "Seed fund", min_check: 50000, max_check: 500000, stages: ["Seed"], sectors: ["Climate"], looks_for: "", likesUs: false },
    ],
    startup: { id: ST, owner_id: ME, name: "Stinge", line: "Coffee chats for founders and investors", stage: "Pre-seed", raise_amount: 100000, sectors: ["AI"], city: "Boston", traction: "", website: "https://stinge.example" },
    swipes: [], matches: [], messages: [], coffee: [], reports: [], left: 10, n: 1,
    invites: [{ code: "STG-AAAA1111", used_by: null }, { code: "STG-BBBB2222", used_by: INV2 }],
  };
  const ok = (data) => Promise.resolve({ data, error: null });
  const err = (m) => Promise.resolve({ data: null, error: m });
  const inv = (id) => state.investors.find((x) => x.id === id);
  window.__mock = state;

  window.StingeAPI = {
    enabled: true,
    signIn: () => ok({}),
    signOut: () => { state.signedIn = false; sessionStorage.setItem("mockOut", "1"); return ok({}); },
    session: async () => (state.signedIn ? { user: { id: ME, email: "tinh@example.com" } } : null),
    onAuth: () => ({}),
    join: (code, role, name) => { if (code !== "STG-JOIN1234") return err("That invite code is not valid."); state.hasProfile = true; state.me.name = name; state.me.role = role; return ok(state.invites); },
    myProfile: () => ok(state.hasProfile ? state.me : null),
    saveProfile: (f) => { Object.assign(state.me, f); return ok(state.me); },
    saveInvestorDetails: (f) => ok(f),
    myStartups: () => ok([{ member_title: "CEO", startups: state.startup }]),
    createStartup: (f) => ok(Object.assign(state.startup, f)),
    saveStartup: (id, f) => (f.raise_amount > 1000000 ? err('new row for relation "startups" violates check constraint') : ok(Object.assign(state.startup, f))),
    startup: (id) => ok({ ...state.startup, startup_members: [{ member_title: "CEO", profiles: state.me }] }),
    person: (id) => { const i = inv(id); return ok({ ...i, investor_details: { kind: i.kind, min_check: i.min_check, max_check: i.max_check, stages: i.stages, sectors: i.sectors, looks_for: i.looks_for } }); },
    inviterName: async (id) => (id ? (id === ME ? state.me.name : "a member") : "the Stinge team"),
    email: async () => "tinh@example.com",
    discoverInvestors: () => ok(state.investors.filter((i) => !state.swipes.find((s) => s.to === i.id))),
    discoverStartups: () => ok([]),
    likesLeft: () => ok(state.left),
    swipeInvestor: (id, action) => {
      if (state.swipes.find((s) => s.to === id)) return err('duplicate key value violates unique constraint "swipes_one_per_investor"');
      if (action === "like") { if (state.left <= 0) return err("You've used all 10 likes this week. They reset on Monday."); state.left--; }
      state.swipes.push({ to: id, action });
      if (action === "like" && inv(id).likesUs) state.matches.push({ id: "m-" + id, investor_id: id, startup_id: ST, created_at: new Date().toISOString() });
      return ok(null);
    },
    swipeStartup: () => err("Investors swipe on startups."),
    matches: () => ok(state.matches.filter((m) => !m.ended)),
    messages: (mid) => ok(state.messages.filter((x) => x.match_id === mid)),
    send: (mid, body) => {
      state.messages.push({ id: state.n++, match_id: mid, sender: ME, body });
      if (body.length >= 20) state.messages.push({ id: state.n++, match_id: mid, sender: INV1, body: "Thanks for writing, happy to chat more about it! #" + state.n });
      return ok(null);
    },
    listen: () => ({}),
    unmatch: (mid) => { const m = state.matches.find((x) => x.id === mid); if (!m) return err("Match not found."); m.ended = true; return ok(null); },
    pin: () => ok(null), unpin: () => ok(null),
    coffeeUnlocked: () => ok(true),
    coffee: (mid) => ok(state.coffee.filter((c) => c.match_id === mid)),
    askCoffee: (mid, place, when) => { if (state.coffee.some((c) => c.match_id === mid && (c.status === "pending" || c.status === "accepted"))) return err('duplicate key value violates unique constraint "one_open_coffee_per_match"'); const c = { id: "c" + state.n++, match_id: mid, requested_by: ME, place, proposed_at: when.toISOString(), status: "pending" }; state.coffee.push(c); return ok(c); },
    answerCoffee: (id, answer) => { const c = state.coffee.find((x) => x.id === id); c.status = answer; return ok(c); },
    myInvites: () => ok(state.invites),
    block: () => ok(null), unblock: () => ok(null),
    report: (r) => { state.reports.push({ id: state.reports.length + 1, created_at: new Date().toISOString(), status: "open", reported: r.userId ? { name: inv(r.userId).name } : null, startup: null, reason: r.reason, details: r.details }); return ok(null); },
    adminResetMyDemo: () => { state.swipes = []; state.matches = []; state.left = 10; return ok(null); },
    adminMakeInvites: () => ok([]),
    adminReports: () => ok(state.reports),
    adminSetReportStatus: (id, status) => { state.reports.find((x) => x.id === id).status = status; return ok(null); },
  };
})();
