# CoreMedia descriptor-vending write-arm recheck

Target: iPhone14,6 / A15 / iOS 27.0.1 / 24A446.

The repository helper ran `fdleak -w /private/var/mobile/Media/iTunes_Control/iTunes` against a newly chosen nonexistent path.

Result:

```text
CONTROL: our own create DENIED errno=1 (Operation not permitted)
handshake established=true
  options=0x0 -> refused: no such file (-17913)
  options=0x1 -> refused: error -12878
  options=0x2 -> refused: error -12878
  options=0x201 -> refused: error -12878
  options=0x202 -> refused: error -12878
  options=0x401 -> refused: error -12878
  options=0x602 -> refused: error -12878
AFTERMATH: probe path still absent errno=1 — nothing was created
```

The confirmed CoreMedia primitive remains read/enumerate/existence-only on this device. No outside-container file was created, no credential mutation occurred, and the helper stayed uid 501.
