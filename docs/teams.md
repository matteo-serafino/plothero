# plothero for teams

plothero is a free, open source (Apache-2.0) plotting library for heavy signals. This page is for teams that use it at work and want to support it, get help, or shape what comes next.

## Who this is for

Engineers and data teams who look at a lot of samples: test benches, vehicle and machine logs, IoT sensors, monitoring and telemetry pipelines. If your plots have millions of points and your browser or notebook struggles, this is you.

## What plothero solves

- Millions of points stay smooth. Traces above 5,000 points are decimated with LTTB, Min/Max or M4 in Rust, so zoom and pan stay fast in Plotly.js.
- Zooming re-downsamples on demand, so you see detail where you look.
- It reads like Plotly. Change the import and keep your code.
- It works with numpy, pandas and datetime axes, and runs on Linux, macOS and Windows.
- It stays open. The library is Apache-2.0 and will not become paid.

## How you can help and get help

### Sponsor plothero

Your sponsorship pays for maintenance, releases and docs. Tiers start at 3 EUR per month. The 100 EUR tier and above show your logo here and in the README.

| Tier | Per month | Perk |
| --- | --- | --- |
| Friend | 3 EUR | Thank you |
| Supporter | 5 EUR | Thank you |
| Backer | 25 EUR | Name in the README |
| Team | 100 EUR | Logo in the README and on this page |
| Company | 250 EUR | Logo, plus a 30 minute call per quarter |

[Sponsor on GitHub](https://github.com/sponsors/matteo-serafino){ .md-button .md-button--primary }

### Hire the maintainer

Fixed-scope help from the author, by email and video call.

- **Health check, 600 EUR.** We review your plots, data path and settings. You get a written report with fixes.
- **Integration sprint, 2,400 EUR.** Up to 5 days over 2 to 3 weeks to integrate plothero into your telemetry pipeline or tooling.
- **Support plan, 1,200 EUR per year.** Best-effort answers within 2 working days and priority triage of your bug reports.

Prices exclude VAT. To ask about any of these, join the waitlist below and mention it in the use case.

### Join the waitlist

We are considering team features such as connectors for common telemetry formats, shared views and a hosted viewer. Tell us what you need and we will tell you first.

<form class="ph-waitlist" method="post" action="/api/waitlist">
<div class="ph-field"><label for="ph-email">Work email</label><input id="ph-email" name="email" type="email" required maxlength="254" autocomplete="email" placeholder="you@company.com"></div>
<div class="ph-field"><label for="ph-company">Company</label><input id="ph-company" name="company" type="text" required maxlength="100" autocomplete="organization"></div>
<div class="ph-field"><label for="ph-use">Use case <span class="ph-opt">(optional)</span></label><textarea id="ph-use" name="use_case" rows="3" maxlength="280" placeholder="For example: 50 MHz bench logs, 20 million points per run"></textarea></div>
<div class="ph-hp" aria-hidden="true"><label for="ph-website">Leave this field empty</label><input id="ph-website" name="website" type="text" tabindex="-1" autocomplete="off"></div>
<div class="ph-consent"><input id="ph-consent" name="consent" type="checkbox" required><label for="ph-consent">I agree that plothero stores my email, company and use case to contact me about team features and offers.</label></div>
<button class="md-button md-button--primary" type="submit">Join the waitlist</button>
<p class="ph-privacy"><strong>Privacy.</strong> The data controller is Matteo Serafino. We store only the three fields above, plus the date of your consent, in a database in the EU. Entries are stored in Cloudflare D1, and Cloudflare hosts this site, so Cloudflare acts as our processor. No cookies, no analytics, no third-party scripts. The legal basis is your consent. We delete your entry 12 months after your last consent, or earlier on request. To ask for deletion, open an issue on <a href="https://github.com/matteo-serafino/plothero/issues">GitHub</a>.</p>
</form>

## FAQ

**Is plothero still free?** Yes. The library stays Apache-2.0. Everything above is optional.

**Will you add paid features?** Possibly as separate add-ons, never by taking features out of the open library.

**Who are you?** plothero is built and maintained by Matteo Serafino.

**What do you do with my email?** Only what you signed up for, as described in the privacy note on the form. Delete on request.
