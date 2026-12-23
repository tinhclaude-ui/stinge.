# Pourr

*Getting dreams started, one pour at a time.* (Formerly called Stinge, short for "start-up Hinge.")

An app that connects startups with investors, and a bit less romantic than hinge. 

Pourr is an invite-only matching app for startup founders and investors. Founders see an investor's type, check size, stages and sectors. Investors see the startup and the team behind it. Both sides connect or pass, and each gets 10 likes a week. A match opens a chat, and a coffee chat unlocks only after both people have had a real conversation.

This repo holds the site and its backend (Supabase).

**Right now the site runs the demo for everyone.** Real accounts are switched off until Stoffee has its own domain and email sender. Use the code **DEMO-BOS** to get in. Every profile is fictional and nothing gets sent to anyone.

The backend is built and tested but parked. To turn real accounts back on, set `live: true` in `js/config.js` (see [docs/BACKEND.md](docs/BACKEND.md)). Then people sign in with an emailed link and join with an invite code, and `#demo` at the end of the address still opens the demo.

## Run the demo

Open `index.html` in any browser. There's no build step and nothing to install.

- Invite code: `DEMO-BOS`
- Pick founder or investor. You can switch sides later from the header.
- Click **Like** or **Pass**, or use the right and left arrow keys.
- Sample profiles that are set to like you back create a match.
- In Matches, the other person's full profile stays visible above the chat. Right-click a match (or press and hold on a phone) to pin it to the top.
- **Settings:** set an imaginary username, email, phone number and password (the password is never saved), turn on dark mode, choose notifications, edit your own profile with a live preview, and read the Terms of Service.
- **People and startups are separate.** In investor view, tap a team member to open their profile ("Building ___"), then tap the startup name to jump back to the startup's page. Startups show a website link, and opening it first shows a "You're leaving Pourr" warning.
- **Education and past jobs:** optional fields on people's profiles, shown only when filled in.
- **Unmatch:** in a chat (or right-click a match), tap Unmatch and confirm. The conversation ends for both people and the match disappears. **Unmatch and report** also asks what happened (fake profile, false information, harassment, scam, spam or something else). Admins see reports in Settings.
- **Reset profiles** (on Discover, admin only): open the demo with `#admin` at the end of the address to show it; turn it off in Settings. It brings back every founder and investor profile, refills likes and clears matches so you can show the demo again. Your account and settings stay.
- **Invites:** codes marked as given turn green.
- **Filters:** pick your filters, then tap **Discover** to apply them. Nothing changes until you do.
- **Invited by:** every profile shows who vouched for that person.
- **Profile picture:** upload a JPG, PNG or WebP photo (cropped to a circle and saved only in your browser), or pick a color for your initials. It shows in the header and on your profile preview.
- You must agree to the Terms of Service to join. They include a rule against falsifying any information.
- Send at least 3 messages of 20+ characters. The demo replies for the sample profile, and once you've sent 3 messages the coffee chat unlocks.

Every profile is a fictional sample. The demo starts over every time you refresh the page: back to the invite screen, with every sample profile, 10 likes and no matches. Only dark mode, admin mode and the sound setting are remembered.

## Phase 1 rules (as built)

| Rule | Value | Where in code |
|---|---|---|
| Weekly likes | 10 per side, resets Monday | `LIMIT` |
| Coffee unlock | Each person sends 3 messages of 20+ characters | `NEED`, `MINLEN` |
| Invites | 3 codes per member | `S.codes` |
| Investor entry | Self-reported accredited checkbox | gate form |

## Docs

- [docs/RISKS.md](docs/RISKS.md): flaws, legal risks and open questions. Read this before building further.
- [docs/ROADMAP.md](docs/ROADMAP.md): proposed phases after this demo.
- [docs/BACKEND.md](docs/BACKEND.md): the phase 2 backend (Supabase). Covers what's built, how it was tested and how to set it up.

## Not legal advice

Pourr is meant only for introductions. Matching founders with investors raises US securities-law questions, covered in RISKS.md. Talk to a securities lawyer before any real launch.

## Sounds

- `sounds/coffee-chat-accepted.mp3` (built into the page): "Game magical potion drink" from Mixkit, trimmed and leveled. The Mixkit free license allows commercial use with no credit required.
- `sounds/how-it-works.mp3`: Tinh reading How it works, played by the Listen button. The step highlight follows `CUES` in `index.html` (seconds where each step starts). If the file can't play, the device's built-in voice reads the steps instead.
- The match chime is generated in the browser.
