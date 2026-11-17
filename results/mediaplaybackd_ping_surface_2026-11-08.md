# mediaplaybackd FigXPC ping surface — 2026-11-08

Using the repo's local `xpcsend` command, the uid-501 helper sent the FigXPC
ping operation (`.Operation=0x2e706e67`) to the external repository's
mediaplaybackd services:

```text
asset, formatreader, videocompositor, videotarget, samplegenerator, player
```

All six services returned a dictionary with `.ErrorReturn=0`, a server token,
and a process-state-monitor endpoint. This proves the service names and basic
FigXPC envelope are reachable from the app. It does not yet exercise a media
operation or provide a kernel primitive; the generic `xpcsend` path cannot
construct the typed Fig pixel-buffer/memory-recipient objects required by the
video compositor and AVE pipeline.

The helper remained uid 501.
