# Portal recon, 2026-12-14: what a saved login needs

A dated record of two things: what the program's saved login held, and a trial against the
live portal to find out how much of it the portal needs. It is the evidence for
[plan 05](plans/20261214-05-minimal-session-state.md).

No cookie value appears here, or was printed while this was done. Cookies are named, and the
sites they belong to are described.

## 1. What the saved login held

The state directory was examined read-only, after one login and a day of use.

**The cookie file held 28 cookies.**

| Set by | Cookies | What they are |
|---|---|---|
| The portal | 2 | `sessionid`, expiring two weeks after the login, and `csrftoken` |
| CILogon | 7 | Its session, its load balancer, and the remembered choice of identity provider |
| The institution's sign-on and identity provider | 8 | Sign-on sessions and a device token lasting over a year |
| The second-factor service | 7 | Its session and trusted-browser tokens, some lasting over a year |
| Google | 4 | reCAPTCHA and tracking cookies picked up on the way |

**Beside it was a whole browser profile:** 22 MB in 317 files. It held a second copy of the
cookies; the browsing history of the login, 25 addresses of which 21 carried query strings;
page and script caches; local and session storage; and session-restore files. It held no saved
passwords.

**Why.** The login step saved every cookie the browser held, whatever its site, and the
browser ran on a persistent profile kept in the state directory.

## 2. The trial

Each trial started a fresh browser context with no profile, gave it a chosen subset of the
saved cookies, and asked for the portal page and for one pod's JSON. Six requests, two seconds
apart, made by a scratch script in the git-ignored `recon/` directory using the program's own
URL builder.

| Trial | Cookies given | Page | Pod JSON |
|---|---|---|---|
| 1 | Both portal cookies, nothing else | 200, the portal page | 200, JSON, every rack present |
| 2 | `sessionid` only | 200, the portal page | 200, JSON, every rack present |
| 3 | `csrftoken` only | Sent to the CILogon login page | Sent to the CILogon login page |

## 3. Findings

1. **`sessionid` is the credential, and it is enough.** With it alone, both the page and the
   data are served. Without it, the portal sends the request to log in.
2. **`csrftoken` is not needed for reading.** The program only reads.
3. **Nothing from any other site is needed.** Trials 1 and 2 gave the browser no cookie from
   CILogon, the institution or the second-factor service.
4. **The portal does not re-issue its session cookie.** No response in trials 1 and 2 set a
   cookie, so there is nothing to write back after a run. The saved cookie stays as the login
   left it.
5. **A request with no login leaves cookies behind.** In trial 3 the browser context ended up
   holding a new anonymous `sessionid` from the portal and four cookies from CILogon. The
   program never saves cookies outside `auth login`, so these are dropped with the context.
6. **No browser profile is needed.** Every trial ran without one.

## 4. Consequences for the program

1. The saved login is one file holding the portal's session cookie, for the portal's own host.
2. Each command starts a fresh browser context and gives it that cookie. No profile is kept.
3. A login is checked from a fresh context that has only the saved file, since the login
   browser itself still holds everything in section 1.
4. Two commands can run at once: they no longer share a profile. This was seen to work.
5. Every login is a full sign-in. Nothing from the identity providers is remembered.

## 5. A real sign-in, afterwards

With the program changed, the saved cookie was set aside and the user signed in through
`auth login`: CILogon, the institution's sign-on, and the second factor.

- The state directory then held one file with one cookie, the portal's `sessionid`, newly
  issued and expiring 14.0 days later. The state check passed.
- `auth status`, from a fresh browser with only that file, reported a valid session.
- An earlier attempt with the saved cookie still in place opened the window on the portal
  page and closed it at once: a valid login is not replaced.

## 6. Not established

- Whether the portal ends a session before the cookie's two weeks are up.
- Whether the old state ever made a later login shorter. It cannot now.
