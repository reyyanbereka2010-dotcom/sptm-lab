# B — Apple-native and paid signing routes (no 7-day expiry, no 3-app cap)

Date: 2026-12-20
Device: iPhone 16e, iOS 27.0.1 (24A446), non-jailbroken, currently free Apple ID
Scope: Apple-native and commercial routes to install an app on iOS 27 without the 7-day profile expiry and without the free-tier 3-app limit. Assume a US Apple Account and one home Mac unless stated.
Labels: [O] observed in a fetched artifact (Apple page or vendor page, accessed 2026-12-20); [I] inferred; [U] unverified.

## Bottom line

- Cheapest durable legitimate route: Apple Developer Program, individual, **$99/yr**, same Apple ID, **ad hoc** (or development) signing. Profiles last **up to 12 months**, no 3-app cap. It is still annual: re-sign and reinstall when the profile expires. [O][I]
- Truly non-expiring installed app: **App Store** or **unlisted App Store** distribution. Apple re-signs the app; the installed app has no provisioning profile and keeps working after membership lapses. Requires $99/yr and App Review. [O]
- No Apple-native route gives a forever profile for ad hoc/enterprise/MDM installs. Enterprise is 12-month profiles / 3-year certs, and $299/yr requires 100+ employees. Supervising a device does not extend expiry. [O]
- Commercial "1-year certificate" sellers are mostly shared-account ad hoc slots or shared enterprise certs. They are cheaper ($0–$20/yr) but third-party-dependent and revocable. [O][I]

## Comparison

| Route | Money | Time (setup / upkeep) | App lifetime on device | 3-app cap? | Device / other caps | Verdict for one user |
|---|---|---|---|---|---|---|
| Free Apple ID (Personal Team) | $0 | 15–30 min / 5–10 min weekly | 7 days | Yes, 3 apps/device | 3 devices and 10 App IDs, both expiring after 7 days | Baseline only |
| Apple Developer Program, individual + **ad hoc** | $99/yr | minutes–48 h / 15–30 min per year | up to 12 months (≤ cert) | No | 100 devices per product family per membership year; registered UDIDs required | **Recommended** |
| Apple Developer Program, individual + development | $99/yr | same / same | up to 12 months (≤ cert) | No | Same 100-device pool; Developer Mode needed for dev-signed builds | Works; ad hoc cleaner |
| App Store (public or **unlisted**) | $99/yr | hours–days + App Review / renew yearly for updates | No profile on device; installed copy does not expire | No | App Review; unlisted link-only | Best if app passes review |
| TestFlight | included in $99/yr | 1–2 h + first-build review / re-upload every 90 days | 90 days per build | No | 10,000 external, 100 internal testers; TestFlight app; external review for first build | Testing only |
| Apple Developer Enterprise Program | $299/yr | weeks (DUNS, verification interview) / annual re-verification | profile 12 months; cert 3 years; 90-day membership grace | No | 100+ employees, legal entity, DUNS, website, separate Apple Account; no UDID list | Not reachable for a single person |
| MDM + Apple Business Manager / Apple Configurator | $0 for ABM/Configurator; + MDM (Jamf Now free ≤3 devices); + signing membership | 1–3 h / annual | unchanged by MDM: still profile-bound (7 days, 12 months, or 3 years) | unchanged | MDM-installed enterprise apps skip manual trust; ABM needs an organization | Automation, not extra lifetime |
| EU / Japan / Brazil alternative marketplaces or web distribution | $99/yr + notarization; EU 5% CTC on digital sales | onboarding + notarization | Notarized apps do not use the 7-day/1-year profile clock; "Apps don't expire" (AltStore PAL) | No | Account region must match and user must be physically in EU/Japan/Brazil | N/A in US |
| Commercial cert/signer services | $0–$20/yr typical | 10 min / re-sign on revoke | usually ≤12 months or until revoke | No | Third-party account/cert; shared certs revoked in waves | Cheap, not durable |
| Apple fee waiver | $0 | enrollment + verification | same as $99 membership | No | Nonprofit, accredited educational institution, or government entity | Check eligibility |

## 1. Free Apple ID limits

- Apple documents: up to **10 App IDs** (expire after 7 days), up to **3 devices** (expire after 7 days), up to **3 apps per device**, and provisioning profiles expire **7 days from issuance**. Rebuild and reinstall after expiry. [O] https://developer.apple.com/help/account/basics/about-your-developer-account
- Capabilities such as push, iCloud, Sign in with Apple, Associated Domains and Apple Pay are not available to Personal Teams; App Store Connect, TestFlight and Xcode Cloud require a paid membership. [O] https://developer.apple.com/support/compare-memberships/
- No 2026 announcement changes these limits; iOS 27 does not alter them. [I] Third-party checks in late 2026 report the same 7-day/3-app limits. [U]
- Free workarounds (AltStore/SideStore auto-refresh, LiveContainer) only automate the 7-day refresh or pack multiple apps into one slot; they do not remove the profile expiry. [I]

## 2. Apple Developer Program — $99/yr

Cost and enrollment:
- **$99 per membership year** (local currency elsewhere). Individual enrollment needs an Apple Account with 2FA and legal age of majority; organization enrollment adds legal entity, D-U-N-S Number, work email and website. [O] https://developer.apple.com/programs/whats-included/ , https://developer.apple.com/programs/enroll/
- Individual approval is usually quick (minutes to ~48 h); organization verification can take days. [I]
- Nonprofits, accredited educational institutions and government entities can request a fee waiver. [O] https://developer.apple.com/help/account/membership/programs-overview

Profile lifetimes (all have an `ExpirationDate`; "typically not more than a year", and never longer than the signing certificate). [O] https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles
- **Development profile**: up to 12 months; includes a `ProvisionedDevices` list. Development-signed builds need Developer Mode on the iPhone. [O][I]
- **Ad hoc distribution profile**: up to 12 months; includes the registered device UDIDs; install via Apple Configurator, Xcode, or an HTTPS manifest. No debugger entitlement and no Developer Mode requirement (the latter is [I]).
- **App Store Connect distribution profile**: up to 12 months, no device list. The App Store re-signs the submitted app; the final installed app **has no provisioning profile**, and App Store apps are signed with credentials that do not expire. [O] TN3125; https://developer.apple.com/documentation/technotes/tn3161-inside-code-signing-certificates
- Signing certificates for Apple Development / Apple Distribution are typically valid **one year**. [O] TN3161.
- Teams created after 6 June 2021: development and ad hoc apps must check in with Apple's PPQ service on first launch; the device needs network access to `ppq.apple.com` at that point. Offline profiles are valid 7 days. App Store apps are not affected. [O] https://developer.apple.com/help/account/provisioning-profiles/provisioning-profile-updates/

Limits:
- Devices: **100 per product family per membership year** for both Developer and Enterprise programs. Disabling a device during the year does not free the slot; the list can be reset at the start of a new membership year. Devices are removed automatically 180 days after membership expiration if not opted out. [O] https://developer.apple.com/help/account/devices/devices-overview/
- App IDs: the free tier is 10 per 7 days [O]. Apple's current help does **not** state a paid App ID cap; a legacy 100-per-membership-year cap is reported in older material but not confirmed on today's pages. Treat paid App IDs as effectively uncapped for a single user, with 100 as a legacy ceiling. [I][U]
- The 3-app-per-device limit is a free-tier rule; no per-device app cap is documented for paid ad hoc/development signing. [I]
- Ad hoc builds only install on devices whose UDIDs are in the profile; adding a device requires updating the profile and re-signing/reinstalling. [I]

Auto-renewal and what happens after one year:
- Membership auto-renew is available in the US (and listed regions); it can be toggled in Membership details. [O] https://developer.apple.com/help/account/membership/renewal/
- Certificates: **cloud-managed certificates** exist for Xcode Organizer/Xcode Cloud signing and are auto-rotated (new cert created 90 days before expiry when new signing requests are received). Standard certificates must be renewed manually, and there can be two active distribution certs for overlap. [O] https://developer.apple.com/help/account/certificates/cloud-managed-certificates/
- Profiles: **not auto-renewed** by Apple. A new profile must be generated (Xcode automatic signing does this on a rebuild; the portal or App Store Connect does it manually). For in-house distribution Apple notes you can push just a new `.mobileprovision` so the app does not have to be reinstalled; the new profile overrides the old one. [O] Apple Platform Deployment (below). For ad hoc, the equivalent is installing an updated profile (via Configurator/MDM) or rebuilding. [I]
- After the 12-month profile expires, the ad hoc/development app stops launching until re-signed and reinstalled. [O] (Apple's deployment guide says the profile is removed and the app won't launch after expiry; same mechanism.)
- If membership lapses: apps are removed from download and you lose Certificates, Identifiers & Profiles, but users who already installed an App Store app keep using it. Ad hoc/development installs die at profile expiry regardless. Enterprise apps keep running 90 days after membership expiry if certs/profiles are valid. [O] renewal page.
- Re-enrollment after expiry is possible; resubscription is allowed for up to one year after expiry. [O] renewal page.

## 3. Apple Developer Enterprise Program — $299/yr

Requirements (all [O] https://developer.apple.com/programs/enterprise/):
- **100 or more employees**, legal entity (no DBA, fictitious business, trade name or branch), D-U-N-S Number, publicly available organization website, separate Apple Account from any App Store developer account, and a person with binding authority.
- Must pass Apple's verification interview and continuous evaluation; Apple may contact the organization; renewal is re-verified; Apple may reject at its discretion.
- Intended only for proprietary in-house apps distributed to the organization's own employees, with systems to ensure only employees download them. Using it as a public sideloading channel violates the terms. [O][I]

Lifetimes and limits:
- In-house distribution profiles: `ProvisionsAllDevices` (no UDID list) and **expire 12 months after issue**. After expiry the profile is removed and the app won't launch. [O] TN3125 + https://support.apple.com/en-gb/guide/deployment/depce7cefc4d/web
- Enterprise distribution certificate: **3 years**, or until membership expires, whichever is first. Two independent certificates can be active for overlap. [O] same deployment page.
- No per-device registration; third-party documentation describes unlimited devices. Apple's pages do not publish a numeric device cap for in-house distribution. [O] no numeric cap; "unlimited" per vendor [U/I].
- Revocation risk: the certificate is checked via Apple OCSP; a revoked cert stops apps launching, and the OCSP response is cached 3–7 days, so revocation takes effect at latest after the next restart/cache expiry. [O] deployment page.
- Manual install requires trust (iOS 18+: "Allow & Restart"); MDM install establishes trust automatically. [O] https://support.apple.com/en-us/118254
- Membership expiry: apps keep running **90 days** after expiration if certs/profiles remain valid. [O] renewal page.
- Time: application, D-U-N-S, verification interview, and continuous evaluation; realistically days to weeks, with annual re-verification. [I]
- For a single user, the 100-employee bar is the blocker. Buying an "enterprise certificate" from a third party is using someone else's program membership outside its terms. [I]

## 4. MDM / Apple Business Manager / Apple Configurator (supervised)

What they do:
- **Apple Configurator** (free) can supervise a device and install a signed `.ipa` (Add > Apps > Choose from my Mac). [O] https://support.apple.com/guide/apple-configurator-mac/add-apps-to-a-device-cad4cd08c03/mac
- **Apple Business Manager / Apple Business** is free but is an organization service; its Business ID is a D-U-N-S Number or EIN. [O] https://support.apple.com/guide/business/sign-up-and-verify-your-organization-axm402206497/web
- **MDM** (e.g., Jamf Now, free for up to 3 devices; about $4/device/month above that) can enroll, supervise, install apps, and push provisioning profiles. [O] https://www.jamf.com/products/jamf-now/ ; price [O third-party]
- MDM-installed enterprise apps are managed and **trust is established automatically** (no manual "Untrusted Enterprise Developer" prompt). Manual installs still require trust / Allow & Restart on iOS 18+. [O] support.apple.com/en-us/118254

Can a supervised device install a self-signed/enterprise app that never expires?
- **No.** iOS still requires an Apple-issued signing certificate and provisioning profile; "self-signed" does not bypass that. Every profile has an `ExpirationDate` (typically ≤ 1 year), and the app stops launching when the profile expires or is removed. [O][I]
- Supervision changes trust and management, not lifetime. Free-account builds stay 7 days; paid ad hoc/development stays ≤ 12 months; Enterprise stays 12 months for the profile / 3 years for the cert. [O][I]
- MDM helps at renewal: it can install a new `.mobileprovision` without reinstalling the app, and can redeploy a re-signed IPA. The profile must still be generated after renewal. [O] deployment page (profile-only update); [I] for ad hoc equivalents.
- For one home Mac and one iPhone, MDM adds setup and a dependency (ABM organization, MDM server) without removing the annual renewal. Apple Configurator alone (free) can install the ad hoc IPA and is enough. [I]
- Using Apple Configurator to "supervise" with a free Apple ID does not lift the 7-day/3-app limits. [I]

## 5. TestFlight

- Included with the $99 Apple Developer Program; not available to free accounts. [O] compare-memberships.
- A build can be tested for **90 days**; after that it is unavailable to testers. [O] https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/
- Up to **10,000 external testers** and **100 internal testers** (App Store Connect users). Testers need the TestFlight app. [O] same page.
- External testing: the first build added to an external group goes to App Review; later builds usually do not need full review. [O] same page.
- Apple re-signs TestFlight builds like App Store builds; the 90-day limit still applies. [O] TN3161; [O] TestFlight help.
- Cost: $99/yr; upkeep is re-uploading/reviewing a build every 90 days (4x/year). [I] Time: review typically ~1 day. [I] Not a permanent install.

## 6. EU alternative app marketplaces / notarization (and Japan, Brazil)

Availability as of 2026-12-20:
- Alternative app distribution is available in **Brazil, Japan, and the European Union**. The Apple Account's country/region must be set to one of those, and the user must be **physically located** there. [O] https://support.apple.com/en-us/118110 , https://support.apple.com/en-us/117767
- Japan: alternative marketplaces and other changes begin with **iOS 26.2** under the Mobile Software Competition Act. [O] https://developer.apple.com/support/app-distribution-in-japan/
- EU: alternative marketplaces and web distribution since iOS 17.4/17.5; EU users can install from a developer's website. Web distribution and marketplace operation require an organization membership. [O] https://developer.apple.com/support/alternative-app-marketplace-in-the-eu ; [O] EU license addendum.
- Brazil: alternative marketplaces available; Apple's Support page lists Brazil alongside Japan/EU. [O] https://support.apple.com/en-us/117767
- If you leave the eligible region, previously installed apps keep working; for 90 days you can still install/update alternatively distributed apps. [O] support 118110.
- **Not available in the US.** A US-region Apple Account cannot use this route without changing region and physically being in an eligible country. [O]

Mechanics and cost:
- All apps distributed this way go through Apple **Notarization** (automated + human baseline review); App Store Connect submission is required, so paid Apple Developer Program membership is required. [O] support 117767/118110; App Store Connect is member-only [O] compare-memberships.
- Apps installed from alternative marketplaces do not carry the 7-day/1-year ad hoc profile clock; AltStore PAL's documentation states "Apps don't expire" and "No installed app limit". [O third-party] https://faq.altstore.io/llms-full.txt ; Apple does not document a profile expiry for this channel. [I]
- EU money terms as of October 1, 2026: unified business terms; the Core Technology Fee was replaced by a **5% Core Technology Commission** on digital transactions in apps distributed outside the App Store (0% for a free app with no digital sales). [O] https://developer.apple.com/support/apps-in-the-eu
- Japan/Brazil business terms differ; assume 5%-style commissions on digital sales; not verified here. [U]
- Time: notarization is usually quick (minutes to hours), plus marketplace onboarding/KYC and App Store Connect setup. [I][U]
- For a single US user: not applicable; if you relocate to the EU/Japan/Brazil, this is the only free-of-profile-expiry route besides the App Store.

## 7. App Store and unlisted App Store

- Requires the $99/yr Apple Developer Program and App Review. App Review is required before distribution; unlisted distribution also requires the app to be submitted to App Review first and is link-only (not searchable). [O] https://developer.apple.com/support/unlisted-app-distribution/
- Installed App Store apps have **no provisioning profile**; Apple re-signs them with non-expiring credentials. Certificate/profile expiry only matters at submission. [O] TN3125, TN3161.
- If membership lapses, the app is removed from download, but users who already installed it keep using it. [O] renewal page.
- Cost: $99/yr; 15–30% commission only on paid digital goods (free app: none). [O] what's-included.
- Constraints: App Review Guidelines; app must be complete and not a beta; unlisted still reviewed; review time typically 24–48 h. [O for requirement; I for timing].
- This is the only route where "install once, works forever" is true without annual re-signing.

## 8. Commercial "1-year certificate" / signer services

What they actually sell:
- A `p12` certificate + `.mobileprovision` profile, usually either (a) a **UDID slot on someone else's paid $99 developer account** (ad hoc profile, up to 12 months, max 100 devices, account owner can remove devices) or (b) a **shared Enterprise in-house certificate** (no UDID list, profile 12 months, cert 3 years, but Apple can revoke at any time). [O] cert.fish guide says a provider "registers one iPhone on an Apple developer account and supplies a signing certificate and provisioning profile"; [I] for the ad hoc characterization; TN3125 for profile types.
- The "signer" apps (ESign, Scarlet, GBox, KSign, Feather) are IPA signers/installers, not Apple-issued authorities. They run on-device with an imported `p12`/profile, or bundle a shared cert. [O] https://scarletios.com/esign-vs-ksign-vs-feather

Representative offers and observed reliability:
| Service | Advertised price | Mechanism | Observed reliability |
|---|---|---|---|
| Signulous | $19.99/yr per iOS device; unlimited apps; certificate replacement after revocation; annual auto-renew [O] signulous.com/register | UDID-based slot on a shared developer account [I]; community reports group developer account | 1-year profile; replacement on revoke claimed; account-flag risk remains [I] |
| cert.fish | £6.75 one-time per iPhone, valid up to one year, one free replacement if revoked within 90 days [O] cert.fish/buy | Registers one iPhone on an Apple developer account and supplies cert/profile [O] | Same ad hoc-slot risk; 90-day replacement only |
| Scarlet | free [O] | Built-in shared **Enterprise** certificate; signs from its own library [O] | Revoked on 23 Oct 2026; apps stop until re-signed [O] scarletios.com |
| ESign | free app; you supply cert [O] | Closed-source on-device signer; no official site; KSign project calls it "end of service" [O third-party] | Depends entirely on imported cert; shared Telegram certs die in days [I/U] |
| GBox / KSign / Feather | free apps; you supply cert [O] | BYO cert signers; some GBox bundles ship with a free shared cert [O third-party] | Same as ESign; Feather/KSign open source |
| Telegram cert sellers | roughly 425–1,400 RUB/yr (~$5–17) quoted in one 2026 write-up; replacement guarantee 1–3 months [U] | Shared cert or slot | High revoke churn [U] |

Key points:
- A "1-year certificate" is not permanent: it is a profile/cert with a hard `ExpirationDate` of at most 12 months (ad hoc/enterprise profile) or 3 years (enterprise cert). [O] TN3125; deployment page.
- Shared enterprise certs are revoked in waves when Apple sees non-employee use; every app signed with the cert stops at once. DNS/OCSP blocking only delays the check; it does not restore a revoked cert. [O] support 118254; [I] for DNS trick.
- An ad hoc slot on someone else's account is more stable than a shared enterprise cert (Apple rarely revokes a normal distribution cert), but you are tied to that account's renewal, device list, and goodwill; the account holder could remove your UDID. [I]
- Privacy/trust: you give a UDID (and sometimes install a configuration profile); ESign/Scarlet/GBox are closed source, so you cannot verify what they do with a cert or IPA. [O][I]

## 9. Recommendation for one user, home Mac, one iPhone 16e on iOS 27.0.1

1. **Buy the $99/yr Apple Developer Program as an individual** with the existing Apple ID. Turn on membership auto-renew. [O] auto-renew US.
2. Sign the app **ad hoc** (or development for debugging). Register the iPhone's UDID (one of 100 slots). Ad hoc avoids Developer Mode and the debugger entitlement; use Xcode archive/export or Apple Configurator to install. [O] Apple Configurator install; [I] for the Developer Mode distinction.
3. Expect **12 months** per install, then regenerate the profile, re-sign and reinstall (15–30 min once a year). Set a reminder at month 11. No 7-day refresh, no 3-app limit. Use cloud-managed certs if you sign via Xcode Organizer/Xcode Cloud so cert rotation is automatic. [O/I]
4. If the app can pass App Review and you want "install once, never stops even if I stop paying": ship it as an **unlisted App Store** app. That removes the yearly reinstall; you keep paying $99/yr only for updates and downloads. [O]
5. Do **not** chase Enterprise for a single user: $299/yr plus 100-employee/legal-entity/D-U-N-S/interview requirements, and profiles still expire yearly. Shared "enterprise cert" services are outside program terms and revoke-prone. [O][I]
6. MDM/supervision is optional: free Apple Configurator can install the ad hoc IPA; Jamf Now (free ≤ 3 devices) can push renewals silently, but it does not extend lifetime. [O/I]
7. TestFlight is only for 90-day testing. Alternative marketplaces matter only if you are in the EU, Japan, or Brazil. [O]
8. If $0 is mandatory: stay on the free account and refresh weekly, or check whether you qualify for an Apple Developer Program fee waiver (nonprofit/education/government). [O]

Cost over 3 years: $297 for your own account (vs ~$60 for a $20/yr service). The $20/yr services are cheaper but not more durable: they still expire at one year, and they add a third party that can revoke or drop you. [I]

## Sources (fetched 2026-12-20)

Apple:
- https://developer.apple.com/help/account/basics/about-your-developer-account
- https://developer.apple.com/support/compare-memberships/
- https://developer.apple.com/programs/whats-included/
- https://developer.apple.com/programs/enroll/
- https://developer.apple.com/help/account/devices/devices-overview/
- https://developer.apple.com/help/account/membership/renewal/
- https://developer.apple.com/help/account/provisioning-profiles/provisioning-profile-updates/
- https://developer.apple.com/documentation/technotes/tn3125-inside-code-signing-provisioning-profiles
- https://developer.apple.com/documentation/technotes/tn3161-inside-code-signing-certificates
- https://developer.apple.com/programs/enterprise/
- https://support.apple.com/en-gb/guide/deployment/depce7cefc4d/web
- https://support.apple.com/en-us/118254
- https://developer.apple.com/help/app-store-connect/test-a-beta-version/testflight-overview/
- https://developer.apple.com/help/account/certificates/cloud-managed-certificates/
- https://support.apple.com/en-us/117767
- https://support.apple.com/en-us/118110
- https://developer.apple.com/support/unlisted-app-distribution/
- https://developer.apple.com/support/app-distribution-in-japan/
- https://developer.apple.com/support/alternative-app-marketplace-in-the-eu
- https://developer.apple.com/support/apps-in-the-eu
- https://support.apple.com/guide/apple-configurator-mac/add-apps-to-a-device-cad4cd08c03/mac
- https://support.apple.com/guide/business/sign-up-and-verify-your-organization-axm402206497/web
- https://developer.apple.com/help/account/membership/programs-overview

Commercial / third-party (labeled accordingly in text):
- https://signulous.com/register
- https://cert.fish/buy
- https://cert.fish/guide/methods/certificate-providers-compared
- https://scarletios.com/esign-vs-ksign-vs-feather
- https://www.jamf.com/products/jamf-now/
- https://faq.altstore.io/llms-full.txt
