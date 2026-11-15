# Path branches

The kernel read/write fork (G1/G2 in `docs/GREY_AREAS.md`) is branch-pinned:

| Branch | Doc | Posture |
|---|---|---|
| `main` | `docs/GREY_AREAS.md` | analysis record; CLOSED-leaning |
| `kern-read-open` | `docs/paths/kern-read-OPEN.md` | continuation if a real kread/kwrite lands `[O]` |
| `kern-read-closed` | `docs/paths/kern-read-CLOSED.md` | close-out; five decisive tests listed |

Switch with `git switch kern-read-open` / `git switch kern-read-closed`.
Merge back into `main` only with a graded `[O]`/`[C]` verdict written to
`STATUS.md`.
