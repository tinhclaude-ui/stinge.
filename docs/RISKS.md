# Flaws, risks and open questions

Researched December 2026. Each claim links to its source. This is not legal advice.

## 1. Many swipe apps for fundraising already exist

| App | What it is | Source |
|---|---|---|
| Unicorn (NYC, 2016) | Swipe matching between accredited investors and startups raising $20K–$800K, with 15-second video pitches | https://builtin.com/articles/unicorn-launches-app |
| Axial (2016) | Investors swipe right on companies their algorithm suggests | https://www.entrepreneur.com/article/273488 |
| Tinvesta (2022) | "Create a profile, swipe, match." 4 followers on Product Hunt | https://www.producthunt.com/products/tinvesta/launches |
| Swipy (Jan 2026) | Tinder-style app for startups, founders and investors. 23 followers on Product Hunt | https://www.producthunt.com/products/swipy/launches |
| House of Pitches (2026) | "A dating app, but for fundraising," with bookable office hours. 2 followers on Product Hunt | https://www.producthunt.com/products/house-of-pitches/makers |
| Parsers VC Venture Matching | "Tinder for venture capital" built on a database of funds and startups | https://www.producthunt.com/p/predictive-investments-by-parsers-vc/venture-matching |

**What this means:** swiping alone doesn't set Stinge apart, and the low follower counts suggest it doesn't win users either. Stinge needs a different reason to exist, such as a local network (Boston), invite-based trust and the earned coffee chat.

## 2. Securities law (the biggest risk)

- **No fees tied to deals.** Taking a percentage of money raised looks like transaction-based compensation, the classic sign of a broker-dealer. AngelList and FundersClub received SEC no-action relief partly because they took no commissions on their platforms. https://www.mintz.com/insights-center/viewpoints/2166/2018-04-two-recent-sec-no-action-letters-establish-standards
- **General solicitation.** Rule 506(b), the most common private-offering exemption, bans general solicitation. https://www.sec.gov/resources-small-businesses/building-blocks/general-solicitation A pre-existing, substantive relationship is one way to avoid it, but that relationship has to be between the investor and the **issuer or its agent** (such as its broker-dealer). https://www.sec.gov/capitalraising/building-blocks/general-solicitation
  - **Flaw in the invite idea:** an invite from another *user* doesn't by itself create that relationship for the startup. Invite-only access helps with trust, but don't treat it as legal cover.
  - Online platforms have been punished for even small general solicitation under 506(b). https://www.crowdfundinsider.com/2017/10/123423-pitfalls-funding-platforms-continuing-raise-capital-internet-rule-506b/
- **Accredited investors.** An individual generally qualifies with income over $200K ($300K jointly) in each of the last two years, or net worth over $1M not counting their home. https://www.sec.gov/resources-small-businesses/capital-raising-building-blocks/accredited-investors The demo's checkbox is self-reported, and a real version needs a lawyer to decide how much verification is required.
- **Safest framing for v1:** Stinge sets up conversations only. Founders don't post fundraising terms or decks to the whole network, Stinge handles no money, and it takes no deal fees. Revenue should come from flat subscriptions, if it charges at all.

## 3. Product flaws in the current design

1. **"10 matches a week" vs. "10 likes a week."** You can't cap matches directly, because they depend on the other person. The demo caps *likes*. Decide which one you mean.
2. **The two sides are very unequal.** Investors are far fewer and get flooded with requests. If founders and investors both get 10 likes, investors will be overwhelmed. Consider fewer likes for founders, or letting investors see who liked them.
3. **Invite-only makes it hard to start.** Neither side gets value until the other side shows up. Seed both sides by hand in one city (Boston) before opening invites.
4. **Gaming the "meaningful conversation" rule.** Three 20-character messages are easy to fake. Better options later: both people tap "I'd like to meet," a short shared agenda, or a minimum time window.
5. **Self-reported traction.** Startups can exaggerate. Label it clearly, and add verification later (LinkedIn, company domain email).
6. **Simulated matches.** In the demo, sample profiles like you back automatically. A real match needs two real people.

## 4. Safety

- Fake investors and fake founders are both possible. Require verified identity before a coffee chat, and offer video as the default first meeting.
- Default to public places, let users report and block, and never allow money or documents to be requested in chat.
- Massachusetts requires a written information security program from businesses that hold residents' personal information (201 CMR 17.00). Plan for it before storing real users' data.

## 5. Small checks ($50 to $1M), like Kickstarter

The demo now shows check sizes from $50 to $1M. Small checks change the legal picture:

- **Kickstarter is not investing.** Backers pledge money for rewards and get no ownership. If Stinge ever handles small pledges for rewards, it's a different business from investing.
- **Small *equity* checks from the public usually mean Regulation Crowdfunding.** All Reg CF transactions must happen online through an SEC-registered broker-dealer or funding portal. A company can raise at most $5 million through crowdfunding in 12 months, and non-accredited investors have yearly limits (for example, the greater of $2,500 or 5% of income or net worth when either is under $124,000). https://www.sec.gov/smallbusiness/exemptofferings/regcrowdfunding and https://www.sec.gov/resources-small-businesses/regulation-crowdfunding-guidance-issuers
- **Mismatch in the demo:** Stinge still asks investors to confirm accredited status, but a $50 check mostly suits non-accredited people. Choose one path:
  1. Keep Stinge accredited-only and introductions-only (small checks are just a profile label), or
  2. Partner with a registered Reg CF funding portal and send founders there to actually raise. Stinge stays the place to meet.

## Open questions for Tinh

- Likes or matches: which should the weekly limit apply to?
- Should investors pay, founders pay, or nobody at first?
- Boston only at launch, or Boston plus SF?
