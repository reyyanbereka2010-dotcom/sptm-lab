# CVE-2026-86950 lab — hardened harness + primitive probe (arm64e/MTE)
CC     ?= clang
PYTHON ?= $(HOME)/sptm-lab/venv/bin/python
PYLOC  ?= $(HOME)/pwnenv/bin/python
# NOTE: do NOT add -mbranch-protection=pac-ret on this toolchain. clang 21 here
# emits a prologue of `paciasp; pacibsp` with an epilogue of `autiasp; retab`,
# i.e. B-key signed then A-key authenticated, and every binary built that way
# bus-errors at the first function return (including a two-line main).
# Plain -arch arm64e already gives canonical `pacibsp` ... `retab`, which is
# full PAC-protected returns, and it runs.
HARD   = -arch arm64e -march=armv8.5-a+memtag -O2 -g
LEGACY_PAC = -arch arm64e -march=armv8.5-a+memtag -mbranch-protection=pac-ret+bti -O2 -g
FRAME  = -framework ImageIO -framework CoreGraphics -framework CoreFoundation
ENT    = glyph_ent.plist

.PHONY: all probe render fonts run sim clean locate

all: probe render trigger.pdf

# hardened harness: PAC + BTI + MTE-ready (link against system CoreGraphics)
render: render_mte_pac.c
	$(CC) $(HARD) -o $@ $< $(FRAME)

# primitive probe: runtime CG resolution, conversion-mismatch sim, MTE walk, PAC survey
probe: aa_probe.c
	$(CC) $(HARD) -o $@ $< $(FRAME)

# same probe, xzone malloc pure-data tagging engaged via entitlement
probe-mte: probe
	codesign -s - --entitlements $(ENT) probe
	@echo "probe signed with checked-allocations (+enable-pure-data)"

# trigger fonts (vendored Calif generators)
trigger.ttf: fonts/gen_font.py
	$(PYTHON) fonts/gen_font.py $@
trigger.pdf: fonts/gen_pdf.py trigger.ttf
	$(PYTHON) fonts/gen_pdf.py $@ trigger.ttf

run: render trigger.pdf
	./render trigger.pdf; echo "exit=$$?"

sim: probe
	./probe | tee aa_probe.out

# patch-state + stack-primitive map for a CoreGraphics image from a dsc/IPSW.
# Exit 0 = vulnerable, 1 = patched. No symbols or addresses needed.
locate:
	@test -n "$(CG)" || { echo "usage: make locate CG=/path/to/CoreGraphics"; exit 2; }
	@$(PYLOC) aa_locate.py $(CG); rc=$$?; \
	  echo "aa_locate exit=$$rc (0=vulnerable, 1=patched)"; exit 0

clean:
	rm -f probe render trigger.ttf trigger.pdf aa_probe.out
