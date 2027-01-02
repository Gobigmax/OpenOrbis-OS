# GAME-TEST — lightweight game launch attempt (honest blocker record)

**Requested:** pick one small/lightweight title (minimal 2D/test/homebrew preferred)
with a realistic shot of booting under KVM-free QEMU/TCG from
`github.com/huggingfacer04/ps4-games-database`, attempt launch, record FPS/lag/blockers.

## 1. What the repository actually is
`ps4-games-database` is a **retail-game download-links index**, not a game/test-app
library. One JSON file (`ps4_games_expanded.json`), 17,065 entries, each:

```json
{ "name": "<retail title>", "page_url": "https://dlpsgame.com/<title>-ps4-download-free/",
  "download_links": {"mediafire": ["https://filecrypt.cc/Container/….html", …],
                     "1file": ["https://1fichier.com/?…"], "other": []},
  "total_links": N }
```

- 6,450 / 17,065 entries carry at least one link; all links route to third-party
  mirrors (1fichier ×15,339, filecrypt.cc ×11,646, romsfun.com ×7,336,
  dlpsgame.com ×5,978, mediafire ×3,440) of **commercial retail PKGs**.
- Keyword sweep of all 17,065 names for homebrew/test/demo/beta/prototype
  entries: **zero**. Every apparent hit is a word-coincidence inside a retail
  title ("Book of **Demons**", "The Turing **Test**", "Crusty **Demons**").
- The smallest/lightweight *sounding* candidates are still commercial retail
  games: *Puyo Puyo Tetris*, *Shovel Knight*, *Breakout*, *Chess Ultra*.
- The DB carries **no file sizes**, no homebrew, no SDK test apps, no 2D tech demos.

## 2. Blocker A (policy): no doctrine-compliant candidate exists
The session's standing doctrine (and this bundle's scope guardrails) prohibit
downloading or running commercial/retail games. Since **every entry in this
database is a commercial retail title**, there is no candidate that can be
legitimately fetched from this source. **No PKG was downloaded.**

## 3. Blocker B (technical, independent of A): no GPU path in this rig
Even with a hypothetically legitimate PKG, this rig cannot boot a game:

1. OpenOrbis-OS launches installed games through **shadPS4** (its Store/start-page
   surface; verified present in the v1.0.6 shell).
2. shadPS4 **requires a Vulkan 1.3-capable GPU device**.
3. This rig has none — twice over:
   - **Guest side:** no KMS driver for the emulated std-VGA (`kmsro: driver
     missing` in `/tmp/ps4os-xorg.log`); the shell renders via SwiftShader
     software GL on CPU (the same mechanism behind the ~25 s input-lag ceiling,
     BUG-NOTES.md).
   - **Host side:** the sandbox has no GPU and no Vulkan 1.3 ICD (established in
     the prior sandbox GPU survey: software GL/WebGPU-compat only).
4. Under KVM-free TCG, a software-Vulkan workaround would still contend with the
   proven 2-vCPU saturation — a game would not reach interactive frame rates
   even if it booted.

## 4. Outcome
**No launch attempt was made — no candidate could be selected without violating
Blocker A, and Blocker B makes the attempt moot in this environment.** Nothing
from this database was downloaded, and nothing was committed to any repository.
For a meaningful lightweight-game test, the input must be a **homebrew or SDK
test app** (e.g. an OpenOrbis-PS4-Toolchain sample built from source), run on
hardware (or an emulator host) with a Vulkan 1.3 device — out of scope for this
sandbox, and left as the recommended follow-up elsewhere.
