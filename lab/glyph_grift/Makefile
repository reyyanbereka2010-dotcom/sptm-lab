# CVE-2026-86950 lab — hardened harness + primitive probe (arm64e/MTE)
CC     ?= clang
PYTHON ?= python3
HARD   = -arch arm64e -march=armv8.5-a+memtag -mbranch-protection=pac-ret+bti -O2 -g
FRAME  = -framework ImageIO -framework CoreGraphics -framework CoreFoundation
ENT    = glyph_ent.plist

.PHONY: all probe render fonts run sim clean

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

clean:
	rm -f probe render trigger.ttf trigger.pdf aa_probe.out
