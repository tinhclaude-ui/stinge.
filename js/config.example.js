// Copy this file to js/config.js and fill in your Supabase project's values.
// Find them in Supabase: Project Settings -> API.
//
// The "anon" / publishable key is meant to be public: it's safe in the browser
// because Row Level Security (supabase/schema.sql) decides what each person
// can see and do. NEVER put the service_role / secret key here or in GitHub.
window.STINGE_CONFIG = {
  live: true, // false = everyone gets the offline demo
  url: "https://YOUR-PROJECT-ID.supabase.co",
  anonKey: "YOUR-ANON-OR-PUBLISHABLE-KEY",
};
