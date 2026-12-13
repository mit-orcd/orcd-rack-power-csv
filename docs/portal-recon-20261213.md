# Portal recon, 2026-12-13

A dated record of what the live portal returned when it was examined for plan 01, step B. It is
the evidence the version 1 plan is built on.

**The values in this document are observations on that date, not configuration.** The program
must not copy them. What exists on the portal is read by the probe command each time it runs.

## 1. How the recon was done

- Logged in once through CILogon in a Chromium window, using the login helper from the sibling
  rewrite repo run read-only, with session state in a new directory outside every repo
  (`~/.local/state/make-realtime-rack-summary-csv/`). The sibling projects' sessions were not used.
- Made seven requests to the portal, at least two seconds apart, plus the login page load.
- Raw captures are in the gitignored `recon/captures/` directory and are not committed.

| Request | Status | Content type | Seconds | Bytes |
|---|---|---|---|---|
| Bare page, no parameters (HTML) | 200 | text/html | 0.64 | 44,332 |
| Row 9 pod A (JSON) | 200 | application/json | 2.50 | 18,886 |
| `/static/energy/js/pod.js` | 200 | text/javascript | 0.17 | 6,635 |
| Row 11 pod C (HTML) | 200 | text/html | 0.39 | 44,568 |
| Row 11 pod C (JSON) | 200 | application/json | 0.93 | 3,033 |
| Row 1 pod A (JSON) | 200 | application/json | 2.25 | 14,504 |
| Row 9 pod C (JSON) | 200 | application/json | 1.68 | 12,620 |

One earlier request, made before login had succeeded, shows what an expired session looks like:
status 200, content type `text/html`, final URL on `cilogon.org/authorize`. It is not an error
status, so auth failure must be detected from the final URL and content type.

## 2. Answers to the open questions in plan 01

### 2.1 How are the ROW and POD selectors marked up, and do they vary by row?

They are radio inputs inside a form, present in the raw server HTML. No script needs to run to
see them.

**Selector markup, abridged:**

    <form id="podselect" role="form" aria-label="Pod selection">
      <input type="radio" name="rownum" value="1" id="R1_radio" autocomplete="off">1
      <input type="radio" name="rownum" value="2" id="R2_radio" autocomplete="off">2
      ...
      <input type="radio" name="podletter" value="A" id="PA_radio" autocomplete="off">A
      ...
    </form>

- The input `name` attributes (`rownum`, `podletter`) are the same words as the query parameters.
  The page's own script builds its URL from the checked radio values, so the `value` attributes
  are exactly what the server expects.
- No radio is marked `checked` in the server HTML. The page script marks the selected one from
  the URL, defaulting to the first row and the first pod when there are no parameters.
- The selectors were identical on the bare page and on the row 11 pod C page: 11 row values
  and 3 pod values on both. The pod choices do not depend on the row. One request for the bare
  page is enough to read both lists.
- The HTML also contains a grid of 32 cabinet positions for the selected pod, all initially
  marked `norack`. The script clears that mark for each rack present in the JSON. So the HTML
  cannot say which racks exist; only the JSON can.

### 2.2 Does every advertised pair have racks, and what does an empty one look like?

Not every position has a rack, and it is likely that not every pair is full or even populated.
Four of the 33 advertised pairs were sampled:

| Pair | Positions in list | Racks present | Empty positions |
|---|---|---|---|
| Row 1 pod A | 32 | 32 | 0 |
| Row 9 pod A | 32 | 32 | 0 |
| Row 9 pod C | 32 | 24 | 8 |
| Row 11 pod C | 32 | 6 | 26 |

- The `cabinet` list always had 32 entries. A position with no rack is a JSON `null`.
- In every sample, a rack's cabinet number equalled its list index plus one. The program should
  still identify a rack by its `name`, not its index.
- Row 11 pod C had racks on the even side only.
- No fully empty pair was sampled, so its exact shape is **unverified**. It is expected to be a
  list of nulls. The page script also checks for a top-level `error` key, which was never seen.
  The probe must handle both and will establish the facts for all pairs.
- Later the same day, the first full probe found advertised pairs with no racks. They were
  read as empty without error.

### 2.3 Are there keys beyond those known from row 9 pod A?

No new keys. The only top-level key is `cabinet`. Each rack object has:

    {
      "name": "<rack id>",
      "type": "cabinet",
      "no_busplugs": false,
      "data": {
        "bus_side_idx": 1,
        "A": {"name": "A", "active_power": 0.0,
              "current_l1_hires": 0.0, "current_l2_hires": 0.0, "current_l3_hires": 0.0},
        "B": {"name": "B", "active_power": 0.0,
              "current_l1_hires": 0.0, "current_l2_hires": 0.0, "current_l3_hires": 0.0}
      },
      "alert_list": [{"rule": "<rule name>", "message": "<html fragment>"}]
    }

- `alert_list` is absent, not empty, when a rack has no alerts.
- `no_busplugs` was `true` for four racks in row 1 pod A. Those racks reported 0.0 for every
  power and current value and had no alerts. Earlier project notes said this flag was always
  false; that was true only of the one pod then sampled.
- `active_power` is in watts; currents are in amps. All present racks had numeric A and B power.
- Two alert rule names were seen: `cabinet_phasebalance_rule` and `cabinet_power_rule`.

### 2.4 How long does a request take?

JSON requests took 0.9 to 2.5 seconds; HTML 0.4 to 0.6 seconds. Larger pods took longer. A
sequential pass over all 33 advertised pairs with a one second pause between requests would
take roughly one and a half minutes. That is acceptable for version 1, with the consequence
that readings within one run are captured up to that far apart.

For scale, the portal page itself re-requests its JSON every 10 seconds for as long as it is
open, so one paced pass is a lighter load than a few open browser tabs.

### 2.5 Do other pods use the same naming and bus layout?

Yes, in all four samples.

- Every rack has both an A and a B bus, with the same five fields.
- `bus_side_idx` 1 is the odd side and 2 is the even side. The server HTML labels the totals
  boxes `SIDE1` as "ODD SIDE" and `SIDE2` as "EVEN SIDE". Odd-numbered cabinets were on side 1
  and even-numbered on side 2 without exception.
- Rack names all had the same three-part shape. The program does not need to parse them: the
  row and pod are known from the request, and the side comes from `bus_side_idx`.

## 3. Other findings

- The page's own script (`pod.js`) calls the same JSON view the earlier scrapers used:
  the page URL with `rownum`, `podletter`, `rtype=json` and `alerts=true`. There is no other
  data endpoint. Whether the response differs without `alerts=true` was not tested.
- Rack power on the page is bus A plus bus B. Side totals are sums over racks on that side.
- After a fresh login, plain authenticated requests from the browser context worked for both
  HTML and JSON. No page rendering was needed for any data.

## 4. Consequences for the version 1 plan

1. The probe reads the row and pod lists from one HTML request, then makes one JSON request per
   advertised pair. It never needs to guess.
2. Row and pod values are treated as opaque text taken verbatim from the selector `value`
   attributes, in the order the page lists them.
3. The parser must accept `null` positions, a missing `alert_list`, and `no_busplugs: true`.
4. Auth failure is detected by final URL and content type, not by status code.
5. A run is not instantaneous. Each row of output needs the time its own pod was fetched as well
   as the time the run started.
