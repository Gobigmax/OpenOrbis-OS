# BUG-NOTES — root cause & bugs (measured, not guessed)

## BUG 1 (functional): the v1.0.6 web proxy fails on EVERY external URL
**Symptom.** The built-in Internet Browser renders its start page, accepts URLs through
the PS4 on-screen keyboard, navigates, and shows the daemon's styled error page instead
of any external site:

> `Cannot display the page. — bad escape \x at position N`

**Reproduced** on two independent boots (2027-01-01 and 2027-01-02) for example.com,
nip.io, news.ycombinator.com, en.wikipedia.org, and two locally served pages.
Raw responses: `evidence/proxy-bisect-public.txt`, `evidence/proxy-bisect-local.txt`.

**Root cause (pinned by position arithmetic).** The reported error position is not
page-derived — it is a linear function of the *requested URL's length*:

| URL | len | error position | position − len |
|---|---:|---:|---:|
| https://example.com | 19 | 311 | 292 |
| http://example.com | 18 | 310 | 292 |
| https://nip.io | 14 | 306 | 292 |
| https://news.ycombinator.com | 28 | 320 | 292 |
| https://en.wikipedia.org/wiki/PlayStation_4 | 43 | 334 | 291 |
| http://10.0.2.2:8199/clean.html (0 backslashes in content) | 31 | 322 | 291 |
| http://10.0.2.2:8199/esc.html (1 `\x27` in content) | 29 | 320 | 291 |

Fit: `position = 0.9654·len + 292.6`, **r = 0.9998** (`evidence/proxy-position-regression.csv`).

The decisive bisect: a **zero-backslash page fails identically** (content-independent),
and a page that *does* contain `\x27` fails at the URL-length-derived position — so the
failing `\x` is not the page's. The constant **291 ≈ 69 + 222**, where 222 is the offset
of the **first `\x22` escape inside `ps4-browser-bridge.js`** (the 19,861-byte minified
bridge the proxy injects into proxied pages), and ~69 is a
`<script id="ps4-bridge-script" data-origin-url="{url}" …>` prefix shell. Conclusion:
the daemon runs `re.sub(pattern, replacement, html)` with the **URL-bearing bridge
injection string as the replacement *template***; Python's `re` template parser
(3.13's sre_parse) rejects the bridge's own `\x22`/`\x27` escapes and raises
`re.error: bad escape \x at position N` — N lands exactly at the first `\x` of the
template: prefix + URL + 222.

**Recommended fix (upstream note).** Pass the injection string through a **function
replacement** so it is never template-parsed:
`re.sub(pattern, lambda m: injection_template, html)` — function results are inserted
verbatim. Do **not** "fix" it by backslash-doubling the template: that would corrupt
the bridge JS itself (`\x22` is meaningful JavaScript in the minified source).

## FIX — shipped, controlled-proven, live-verified (2027-01-02, RAM-only + reversible)
The daemon is a compiled Cython `.so` and `/opt/ps4os` is root-only (700) in the live
guest, so the fix ships as an **initramfs overlay** rather than a guest patch:

- `patch/openps4d-fixed` — drop-in replacement for the `/opt/ps4os/host/openps4d`
  entry script: wraps `re.sub`/`re.subn` — first attempt unchanged (pure passthrough);
  on `re.error` it rebuilds the template as a **callable** that expands only valid
  group references (`\1`…`\99`, `\g<name>`) and inserts every other backslash sequence
  (the bridge's own `\x22`/`\x27`) as literal text — exactly the function-replacement
  semantics recommended above, applied at the `re` boundary because the daemon source
  is not editable.
- `patch/99openorbis-hotfix` — init-bottom hook that installs the shim at boot:
  backs up the original entry script to `/opt/ps4os/host/openps4d.orig`, copies the
  shim over it, `cmp`-verifies, and (optionally, unpublished) injects a wizard-complete
  shell profile. Runs from **`scripts/init-bottom`** — pinned by experiment:
  `scripts/local-bottom` **never executes on a successful live boot** (its caller gates
  it on `local_top_used`/`local_premount_used`, which live boots skip); init-bottom is
  the unconditional pre-`switch_root` phase.
- `patch/build-hotfix-initrd.sh` — reproducible build from the **pristine ISO**
  (checksum-gated): split the initrd (newc walk → 1,240 entries → boundary 36,973,568,
  verified exact), unpack the gzipped main archive, drop in hook + payload, **repack
  with uid 0** (`unshare --map-root-user` — a rootless repack records uid 1001 and the
  kernel panics with `Attempted to kill init!`), concatenate. **The ISO is never
  modified** — the hotfixed initrd boots via direct kernel boot with the original ISO
  still read-only on `-cdrom`.

**Controlled A/B (host-side daemon instance, before any VM test):**
unpatched → `bad escape \x at position 311` for `https://example.com`; patched →
HTTP 200, 20,568-byte rendered HTML containing "Example Domain" **and** the injected
`<script data-origin-url="https://example.com">bridge.js</script>` — zero bad-escape
errors.

**Live verification (hotfix initrd v4, live VM):**
1. Proxy harness `GET /api/browser-proxy?url=https://example.com` → HTTP 200,
   20,568 bytes, correct page, bridge injected, **0 bad escapes**.
2. In the emulated browser: `https://ipinfo.io` typed via the PS4 on-screen keyboard
   → real page rendered, URL bar reads `https://ipinfo.io`
   (screenshot `19-browser-ipinfo-through-fixed-proxy.png`).
3. In the emulated browser: content-tile click → full **Bing** homepage rendered
   through the proxy (OCR-readable page text: "Make Bing your homepage",
   "Experience beauty every day", the photo-of-the-day caption), URL bar reads
   `www.bing.com/` (screenshot `20-browser-bing-through-fixed-proxy.png`). Under the
   old bug this heavy JS-bearing page failed instantly and uniformly.

**Honest scope note:** the belt-and-suspenders `sitecustomize.py` append
(`patch/sitecustomize-shim.py`) was a **no-op in the live guest** — the target path is
absent at init-bottom time; the verified fix is the entry-script replacement alone.
The sitecustomize shim is retained for environments where that path exists.
Rollback: stock ISO boot — or in a patched live session, the original entry script
sits at `/opt/ps4os/host/openps4d.orig`.

**Why pkg-zone.com still works.** The shell keeps a direct-load allowlist
(`sc = ['pkg-zone.com']` in the minified `shell.js`): allowlisted hosts are loaded
straight into the browser iframe (`frame.src = url`) with **no proxy call at all**, so
the broken rewriter never runs. That is why the built-in PlayStation™Store tile works
while every typed URL fails. The bug is therefore *availability-class, not
security-class*: the proxy is a reliability bottleneck, not an attack surface opened by
this bug.

## CONFIRMED CEILING (not a bug, the physics of this rig): ~25 s-class input lag
**SwiftShader-on-TCG remains the input-latency ceiling — unchanged, no "100×" anything.**

- Prior committed distribution (settled 2 h session, `glm evidence/latency_raw.csv` +
  `FINDINGS.md` §2b): measurable samples [7.1, 20.6, 21.2, 30, 35, 95] s →
  **p50 ≈ 25.6 s, p95 ≈ 95 s, p99 right-censored (≥95 s)**; lossless ordered input queue.
- Fresh boot 2027-01-02 (installer screen, early-saturation phase), frame-delta pacing
  (`evidence/pacing-settle.txt`): settle times **41 s, 55 s, and 3 runs that never
  stabilized within the 120 s cap** — the deep-stall tail (prior: 60–105 s) is real and
  the pacing harness correctly *refuses* to call such frames stable.
- Mechanism (unchanged, previously proven): no KMS driver for the emulated std-VGA →
  Chromium GPU process renders the shell's WebGL wave with SwiftShader on CPU
  (≈1.24 vCPU continuous; `kmsro: driver missing` in the Xorg log) → CPU-PSI starvation
  on 2 vCPU → multi-second event-loop pauses. Timer-throttling is NOT the cause
  (Chromium's disable-throttling flags are already in the shell's launch line).

**Honest bottom line for operators:** budget ≥25 s per UI key (deep stalls up to ~2 min
right after UI boot); use the `paced` command so the wait adapts to the actual frame
settle instead of a fixed sleep, and never blind-retry a key — the queue is lossless
and duplicates land minutes later.

## Minor robustness note (patched in this bundle)
The original probe scripts could hang indefinitely on a wedged daemon/socket. The
patched `probe/daemon_ctl.py` runs every command under a SIGALRM watchdog (default
30 s; `paced` lifts its own deadline to max_wait + 45 s — the interaction was found the
hard way, see `BISECT-LOG.md` step 3).
