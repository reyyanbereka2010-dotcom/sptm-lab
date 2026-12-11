# Selector-17 observer recheck — lifecycle oracle remains inconclusive

<!--
[INPUT]: depends on the already-installed SPBYHelper2 `ios17observe` command
         and MiPhone running iOS 27.0.1 / build 24A446.
[OUTPUT]: records the bounded selector-17 post-close observer result without
          treating the absence of a message as a clean negative.
[POS]: device-result note for the IOSurface notification lifetime branch. It
       does not claim a kernel read, write, or replacement primitive.
-->

Date: 2026-11-23  
Device: MiPhone, iPhone SE (3rd generation), `iPhone14,6`  
OS: iOS 27.0.1, build `24A446`  
Helper: already-installed `com.sptm-lab.SPBYHelper2`, uid 501  
Device action: launched the existing bundle only. No app install, IPSW flash,
restore, update, or new iOS image was used.

## Run

```text
ios17observe surfaces=256 wait=3000
```

The helper clamps the bounded wait to 1000 ms and reported:

```text
selector17 async=0x00000000 close=0x00000000
surfaces created+dropped=256 post-close messages=0
oracle: INCONCLUSIVE_NO_POST_CLOSE_MESSAGE (bounded wait is not a negative)
no kernel address/value interpretation performed
```

## Grade

**INCONCLUSIVE — no lifecycle oracle.** The observer created and dropped all
256 surfaces and saw no post-close notification during its bounded one-second
receive window. The command itself labels this outcome inconclusive because a
stale notification could be queued outside that window. No panic, process
fault, kernel pointer, arbitrary read, arbitrary write, credential mutation,
or UID transition was observed.

The IOSurface selector-17 branch remains open for a longer or differently
instrumented lifecycle observer and for the separate same-zone replacement
question. This result is not a clean negative or clean positive for that
branch.

