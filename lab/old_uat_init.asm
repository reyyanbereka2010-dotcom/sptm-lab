
sptm-27.0.1/24A446__iPhone14,6/Firmware/sptm.t8110.release:	file format mach-o arm64

Disassembly of section __TEXT_EXEC,__text:

fffffff0270a0388 <__start>:
fffffff0270af4d4: d503237f     	pacibsp
fffffff0270af4d8: d10443ff     	sub	sp, sp, #0x110
fffffff0270af4dc: a90b6ffc     	stp	x28, x27, [sp, #0xb0]
fffffff0270af4e0: a90c67fa     	stp	x26, x25, [sp, #0xc0]
fffffff0270af4e4: a90d5ff8     	stp	x24, x23, [sp, #0xd0]
fffffff0270af4e8: a90e57f6     	stp	x22, x21, [sp, #0xe0]
fffffff0270af4ec: a90f4ff4     	stp	x20, x19, [sp, #0xf0]
fffffff0270af4f0: a9107bfd     	stp	x29, x30, [sp, #0x100]
fffffff0270af4f4: 910403fd     	add	x29, sp, #0x100
fffffff0270af4f8: b0000268     	adrp	x8, 0xfffffff0270fc000
fffffff0270af4fc: 91000108     	add	x8, x8, #0x0
fffffff0270af500: f9400108     	ldr	x8, [x8]
fffffff0270af504: f81a03a8     	stur	x8, [x29, #-0x60]
fffffff0270af508: d0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270af50c: 912aa800     	add	x0, x0, #0xaaa
fffffff0270af510: 9400be9d     	bl	0xfffffff0270def84 <__start+0x3ebfc>
fffffff0270af514: 9400c102     	bl	0xfffffff0270df91c <__start+0x3f594>
fffffff0270af518: f0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270af51c: f900dd00     	str	x0, [x8, #0x1b8]
fffffff0270af520: b4006c00     	cbz	x0, 0xfffffff0270b02a0 <__start+0xff18>
fffffff0270af524: b0ffff08     	adrp	x8, 0xfffffff027090000
fffffff0270af528: f9430113     	ldr	x19, [x8, #0x600]
fffffff0270af52c: b4006c73     	cbz	x19, 0xfffffff0270b02b8 <__start+0xff30>
fffffff0270af530: f90027ff     	str	xzr, [sp, #0x48]
fffffff0270af534: d0fffaa2     	adrp	x2, 0xfffffff027005000
fffffff0270af538: 91268842     	add	x2, x2, #0x9a2
fffffff0270af53c: 910123e3     	add	x3, sp, #0x48
fffffff0270af540: aa1303e0     	mov	x0, x19
fffffff0270af544: d2800001     	mov	x1, #0x0        ; =0
fffffff0270af548: 940004da     	bl	0xfffffff0270b08b0 <__start+0x10528>
fffffff0270af54c: 7100041f     	cmp	w0, #0x1
fffffff0270af550: 54006c01     	b.ne	0xfffffff0270b02d0 <__start+0xff48>
fffffff0270af554: f94027f4     	ldr	x20, [sp, #0x48]
fffffff0270af558: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af55c: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af560: a9401664     	ldp	x4, x5, [x19]
fffffff0270af564: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af568: 912c26b5     	add	x21, x21, #0xb09
fffffff0270af56c: 910203e2     	add	x2, sp, #0x80
fffffff0270af570: 910183e3     	add	x3, sp, #0x60
fffffff0270af574: aa1403e0     	mov	x0, x20
fffffff0270af578: aa1503e1     	mov	x1, x21
fffffff0270af57c: 94000553     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af580: 7100041f     	cmp	w0, #0x1
fffffff0270af584: 54000281     	b.ne	0xfffffff0270af5d4 <__start+0xf24c>
fffffff0270af588: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af58c: 7100111f     	cmp	w8, #0x4
fffffff0270af590: 540067a1     	b.ne	0xfffffff0270b0284 <__start+0xfefc>
fffffff0270af594: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af598: b4000208     	cbz	x8, 0xfffffff0270af5d8 <__start+0xf250>
fffffff0270af59c: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af5a0: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af5a4: a9401664     	ldp	x4, x5, [x19]
fffffff0270af5a8: 910203e2     	add	x2, sp, #0x80
fffffff0270af5ac: 910183e3     	add	x3, sp, #0x60
fffffff0270af5b0: aa1403e0     	mov	x0, x20
fffffff0270af5b4: aa1503e1     	mov	x1, x21
fffffff0270af5b8: 94000544     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af5bc: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af5c0: 7100111f     	cmp	w8, #0x4
fffffff0270af5c4: 54006601     	b.ne	0xfffffff0270b0284 <__start+0xfefc>
fffffff0270af5c8: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af5cc: b9400108     	ldr	w8, [x8]
fffffff0270af5d0: 14000002     	b	0xfffffff0270af5d8 <__start+0xf250>
fffffff0270af5d4: d2800008     	mov	x8, #0x0        ; =0
fffffff0270af5d8: f0ffff09     	adrp	x9, 0xfffffff027092000
fffffff0270af5dc: f940dd29     	ldr	x9, [x9, #0x1b8]
fffffff0270af5e0: f9000928     	str	x8, [x9, #0x10]
fffffff0270af5e4: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af5e8: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af5ec: a9401664     	ldp	x4, x5, [x19]
fffffff0270af5f0: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af5f4: 912c96b5     	add	x21, x21, #0xb25
fffffff0270af5f8: 910203e2     	add	x2, sp, #0x80
fffffff0270af5fc: 910183e3     	add	x3, sp, #0x60
fffffff0270af600: aa1403e0     	mov	x0, x20
fffffff0270af604: aa1503e1     	mov	x1, x21
fffffff0270af608: 94000530     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af60c: 7100041f     	cmp	w0, #0x1
fffffff0270af610: 540002c1     	b.ne	0xfffffff0270af668 <__start+0xf2e0>
fffffff0270af614: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af618: 7100111f     	cmp	w8, #0x4
fffffff0270af61c: 54006341     	b.ne	0xfffffff0270b0284 <__start+0xfefc>
fffffff0270af620: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af624: b4000248     	cbz	x8, 0xfffffff0270af66c <__start+0xf2e4>
fffffff0270af628: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af62c: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af630: a9401664     	ldp	x4, x5, [x19]
fffffff0270af634: 910203e2     	add	x2, sp, #0x80
fffffff0270af638: 910183e3     	add	x3, sp, #0x60
fffffff0270af63c: aa1403e0     	mov	x0, x20
fffffff0270af640: aa1503e1     	mov	x1, x21
fffffff0270af644: 94000521     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af648: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af64c: 7100111f     	cmp	w8, #0x4
fffffff0270af650: 540061a1     	b.ne	0xfffffff0270b0284 <__start+0xfefc>
fffffff0270af654: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af658: b9400108     	ldr	w8, [x8]
fffffff0270af65c: 7100011f     	cmp	w8, #0x0
fffffff0270af660: 1a9f07e8     	cset	w8, ne
fffffff0270af664: 14000002     	b	0xfffffff0270af66c <__start+0xf2e4>
fffffff0270af668: 52800008     	mov	w8, #0x0        ; =0
fffffff0270af66c: f0ffff09     	adrp	x9, 0xfffffff027092000
fffffff0270af670: f940dd36     	ldr	x22, [x9, #0x1b8]
fffffff0270af674: 390202c8     	strb	w8, [x22, #0x80]
fffffff0270af678: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af67c: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af680: a9401664     	ldp	x4, x5, [x19]
fffffff0270af684: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af688: 912d02b5     	add	x21, x21, #0xb40
fffffff0270af68c: 910203e2     	add	x2, sp, #0x80
fffffff0270af690: 910183e3     	add	x3, sp, #0x60
fffffff0270af694: aa1403e0     	mov	x0, x20
fffffff0270af698: aa1503e1     	mov	x1, x21
fffffff0270af69c: 9400050b     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af6a0: 7100041f     	cmp	w0, #0x1
fffffff0270af6a4: 54006ec1     	b.ne	0xfffffff0270b047c <__start+0x100f4>
fffffff0270af6a8: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af6ac: 7100211f     	cmp	w8, #0x8
fffffff0270af6b0: 54005e61     	b.ne	0xfffffff0270b027c <__start+0xfef4>
fffffff0270af6b4: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af6b8: f9400108     	ldr	x8, [x8]
fffffff0270af6bc: f9008ec8     	str	x8, [x22, #0x118]
fffffff0270af6c0: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af6c4: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af6c8: a9401664     	ldp	x4, x5, [x19]
fffffff0270af6cc: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af6d0: 912d5eb5     	add	x21, x21, #0xb57
fffffff0270af6d4: 910203e2     	add	x2, sp, #0x80
fffffff0270af6d8: 910183e3     	add	x3, sp, #0x60
fffffff0270af6dc: aa1403e0     	mov	x0, x20
fffffff0270af6e0: aa1503e1     	mov	x1, x21
fffffff0270af6e4: 940004f9     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af6e8: 7100041f     	cmp	w0, #0x1
fffffff0270af6ec: 54006c81     	b.ne	0xfffffff0270b047c <__start+0x100f4>
fffffff0270af6f0: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af6f4: 7100211f     	cmp	w8, #0x8
fffffff0270af6f8: 54005c21     	b.ne	0xfffffff0270b027c <__start+0xfef4>
fffffff0270af6fc: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af700: f9400108     	ldr	x8, [x8]
fffffff0270af704: f140111f     	cmp	x8, #0x4, lsl #12 ; =0x4000
fffffff0270af708: 54005f03     	b.lo	0xfffffff0270b02e8 <__start+0xff60>
fffffff0270af70c: 92403509     	and	x9, x8, #0x3fff
fffffff0270af710: b5005ec9     	cbnz	x9, 0xfffffff0270b02e8 <__start+0xff60>
fffffff0270af714: d34efd01     	lsr	x1, x8, #14
fffffff0270af718: f90092c1     	str	x1, [x22, #0x120]
fffffff0270af71c: f9408ec0     	ldr	x0, [x22, #0x118]
fffffff0270af720: 52800022     	mov	w2, #0x1        ; =1
fffffff0270af724: 9400be79     	bl	0xfffffff0270df108 <__start+0x3ed80>
fffffff0270af728: f0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270af72c: f940dd16     	ldr	x22, [x8, #0x1b8]
fffffff0270af730: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af734: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af738: a9401664     	ldp	x4, x5, [x19]
fffffff0270af73c: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af740: 912f5ab5     	add	x21, x21, #0xbd6
fffffff0270af744: 910203e2     	add	x2, sp, #0x80
fffffff0270af748: 910183e3     	add	x3, sp, #0x60
fffffff0270af74c: aa1403e0     	mov	x0, x20
fffffff0270af750: aa1503e1     	mov	x1, x21
fffffff0270af754: 940004dd     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af758: 7100041f     	cmp	w0, #0x1
fffffff0270af75c: 54006901     	b.ne	0xfffffff0270b047c <__start+0x100f4>
fffffff0270af760: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af764: 7100211f     	cmp	w8, #0x8
fffffff0270af768: 540058a1     	b.ne	0xfffffff0270b027c <__start+0xfef4>
fffffff0270af76c: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af770: f9400108     	ldr	x8, [x8]
fffffff0270af774: f90086c8     	str	x8, [x22, #0x108]
fffffff0270af778: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af77c: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af780: a9401664     	ldp	x4, x5, [x19]
fffffff0270af784: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af788: 912fc2b5     	add	x21, x21, #0xbf0
fffffff0270af78c: 910203e2     	add	x2, sp, #0x80
fffffff0270af790: 910183e3     	add	x3, sp, #0x60
fffffff0270af794: aa1403e0     	mov	x0, x20
fffffff0270af798: aa1503e1     	mov	x1, x21
fffffff0270af79c: 940004cb     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af7a0: 7100041f     	cmp	w0, #0x1
fffffff0270af7a4: 540066c1     	b.ne	0xfffffff0270b047c <__start+0x100f4>
fffffff0270af7a8: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af7ac: 7100211f     	cmp	w8, #0x8
fffffff0270af7b0: 54005661     	b.ne	0xfffffff0270b027c <__start+0xfef4>
fffffff0270af7b4: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af7b8: f9400108     	ldr	x8, [x8]
fffffff0270af7bc: f140111f     	cmp	x8, #0x4, lsl #12 ; =0x4000
fffffff0270af7c0: 54005a01     	b.ne	0xfffffff0270b0300 <__start+0xff78>
fffffff0270af7c4: 52800028     	mov	w8, #0x1        ; =1
fffffff0270af7c8: f9008ac8     	str	x8, [x22, #0x110]
fffffff0270af7cc: f94086c0     	ldr	x0, [x22, #0x108]
fffffff0270af7d0: 52800021     	mov	w1, #0x1        ; =1
fffffff0270af7d4: 52800022     	mov	w2, #0x1        ; =1
fffffff0270af7d8: 9400be4c     	bl	0xfffffff0270df108 <__start+0x3ed80>
fffffff0270af7dc: f0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270af7e0: f940dd16     	ldr	x22, [x8, #0x1b8]
fffffff0270af7e4: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af7e8: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af7ec: a9401664     	ldp	x4, x5, [x19]
fffffff0270af7f0: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af7f4: 91316ab5     	add	x21, x21, #0xc5a
fffffff0270af7f8: 910203e2     	add	x2, sp, #0x80
fffffff0270af7fc: 910183e3     	add	x3, sp, #0x60
fffffff0270af800: aa1403e0     	mov	x0, x20
fffffff0270af804: aa1503e1     	mov	x1, x21
fffffff0270af808: 940004b0     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af80c: 7100041f     	cmp	w0, #0x1
fffffff0270af810: 54006361     	b.ne	0xfffffff0270b047c <__start+0x100f4>
fffffff0270af814: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af818: 7100211f     	cmp	w8, #0x8
fffffff0270af81c: 54005301     	b.ne	0xfffffff0270b027c <__start+0xfef4>
fffffff0270af820: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af824: f9400108     	ldr	x8, [x8]
fffffff0270af828: f90036c8     	str	x8, [x22, #0x68]
fffffff0270af82c: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af830: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af834: a9401664     	ldp	x4, x5, [x19]
fffffff0270af838: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af83c: 9131aab5     	add	x21, x21, #0xc6a
fffffff0270af840: 910203e2     	add	x2, sp, #0x80
fffffff0270af844: 910183e3     	add	x3, sp, #0x60
fffffff0270af848: aa1403e0     	mov	x0, x20
fffffff0270af84c: aa1503e1     	mov	x1, x21
fffffff0270af850: 9400049e     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af854: 7100041f     	cmp	w0, #0x1
fffffff0270af858: 54006121     	b.ne	0xfffffff0270b047c <__start+0x100f4>
fffffff0270af85c: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af860: 7100211f     	cmp	w8, #0x8
fffffff0270af864: 540050c1     	b.ne	0xfffffff0270b027c <__start+0xfef4>
fffffff0270af868: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af86c: f9400108     	ldr	x8, [x8]
fffffff0270af870: f140111f     	cmp	x8, #0x4, lsl #12 ; =0x4000
fffffff0270af874: 54005523     	b.lo	0xfffffff0270b0318 <__start+0xff90>
fffffff0270af878: 92403509     	and	x9, x8, #0x3fff
fffffff0270af87c: b50054e9     	cbnz	x9, 0xfffffff0270b0318 <__start+0xff90>
fffffff0270af880: d34efd01     	lsr	x1, x8, #14
fffffff0270af884: f9003ac1     	str	x1, [x22, #0x70]
fffffff0270af888: f94036c0     	ldr	x0, [x22, #0x68]
fffffff0270af88c: 52800042     	mov	w2, #0x2        ; =2
fffffff0270af890: 9400be1e     	bl	0xfffffff0270df108 <__start+0x3ed80>
fffffff0270af894: f94036c0     	ldr	x0, [x22, #0x68]
fffffff0270af898: f0000288     	adrp	x8, 0xfffffff027102000
fffffff0270af89c: 91010108     	add	x8, x8, #0x40
fffffff0270af8a0: f8bfc108     	ldapr	x8, [x8]
fffffff0270af8a4: d0000269     	adrp	x9, 0xfffffff0270fd000
fffffff0270af8a8: 36405448     	tbz	w8, #0x8, 0xfffffff0270b0330 <__start+0xffa8>
fffffff0270af8ac: b949f928     	ldr	w8, [x9, #0x9f8]
fffffff0270af8b0: 34000308     	cbz	w8, 0xfffffff0270af910 <__start+0xf588>
fffffff0270af8b4: d2800009     	mov	x9, #0x0        ; =0
fffffff0270af8b8: d000026a     	adrp	x10, 0xfffffff0270fd000
fffffff0270af8bc: 9128014a     	add	x10, x10, #0xa00
fffffff0270af8c0: 14000004     	b	0xfffffff0270af8d0 <__start+0xf548>
fffffff0270af8c4: 91000529     	add	x9, x9, #0x1
fffffff0270af8c8: f1000508     	subs	x8, x8, #0x1
fffffff0270af8cc: 54000220     	b.eq	0xfffffff0270af910 <__start+0xf588>
fffffff0270af8d0: 8b09052c     	add	x12, x9, x9, lsl #1
fffffff0270af8d4: 8b0c0d4b     	add	x11, x10, x12, lsl #3
fffffff0270af8d8: ca0b0150     	eor	x16, x10, x11
fffffff0270af8dc: f24a261f     	tst	x16, #0xffc0000000000000
fffffff0270af8e0: 54000040     	b.eq	0xfffffff0270af8e8 <__start+0xf560>
fffffff0270af8e4: f2f9144b     	movk	x11, #0xc8a2, lsl #48
fffffff0270af8e8: f940016d     	ldr	x13, [x11]
fffffff0270af8ec: eb0d000c     	subs	x12, x0, x13
fffffff0270af8f0: 54fffea3     	b.lo	0xfffffff0270af8c4 <__start+0xf53c>
fffffff0270af8f4: b940116e     	ldr	w14, [x11, #0x10]
fffffff0270af8f8: 8b0e39ad     	add	x13, x13, x14, lsl #14
fffffff0270af8fc: eb0d001f     	cmp	x0, x13
fffffff0270af900: 54fffe22     	b.hs	0xfffffff0270af8c4 <__start+0xf53c>
fffffff0270af904: f9400568     	ldr	x8, [x11, #0x8]
fffffff0270af908: 8b080180     	add	x0, x12, x8
fffffff0270af90c: 14000002     	b	0xfffffff0270af914 <__start+0xf58c>
fffffff0270af910: 9400bcb3     	bl	0xfffffff0270debdc <__start+0x3e854>
fffffff0270af914: f0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270af918: f940dd16     	ldr	x22, [x8, #0x1b8]
fffffff0270af91c: f9003ec0     	str	x0, [x22, #0x78]
fffffff0270af920: f94027f4     	ldr	x20, [sp, #0x48]
fffffff0270af924: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af928: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af92c: a9401664     	ldp	x4, x5, [x19]
fffffff0270af930: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af934: 913352b5     	add	x21, x21, #0xcd4
fffffff0270af938: 910203e2     	add	x2, sp, #0x80
fffffff0270af93c: 910183e3     	add	x3, sp, #0x60
fffffff0270af940: aa1403e0     	mov	x0, x20
fffffff0270af944: aa1503e1     	mov	x1, x21
fffffff0270af948: 94000460     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af94c: 7100041f     	cmp	w0, #0x1
fffffff0270af950: 54005961     	b.ne	0xfffffff0270b047c <__start+0x100f4>
fffffff0270af954: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af958: 7100211f     	cmp	w8, #0x8
fffffff0270af95c: 54004901     	b.ne	0xfffffff0270b027c <__start+0xfef4>
fffffff0270af960: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af964: f9400108     	ldr	x8, [x8]
fffffff0270af968: f90096c8     	str	x8, [x22, #0x128]
fffffff0270af96c: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270af970: b90063ff     	str	wzr, [sp, #0x60]
fffffff0270af974: a9401664     	ldp	x4, x5, [x19]
fffffff0270af978: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af97c: 913396b5     	add	x21, x21, #0xce5
fffffff0270af980: 910203e2     	add	x2, sp, #0x80
fffffff0270af984: 910183e3     	add	x3, sp, #0x60
fffffff0270af988: aa1403e0     	mov	x0, x20
fffffff0270af98c: aa1503e1     	mov	x1, x21
fffffff0270af990: 9400044e     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270af994: 7100041f     	cmp	w0, #0x1
fffffff0270af998: 54005721     	b.ne	0xfffffff0270b047c <__start+0x100f4>
fffffff0270af99c: b94063e8     	ldr	w8, [sp, #0x60]
fffffff0270af9a0: 7100211f     	cmp	w8, #0x8
fffffff0270af9a4: 540046c1     	b.ne	0xfffffff0270b027c <__start+0xfef4>
fffffff0270af9a8: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270af9ac: f9400108     	ldr	x8, [x8]
fffffff0270af9b0: f140111f     	cmp	x8, #0x4, lsl #12 ; =0x4000
fffffff0270af9b4: 54004cc3     	b.lo	0xfffffff0270b034c <__start+0xffc4>
fffffff0270af9b8: 92403509     	and	x9, x8, #0x3fff
fffffff0270af9bc: b5004c89     	cbnz	x9, 0xfffffff0270b034c <__start+0xffc4>
fffffff0270af9c0: d34efd01     	lsr	x1, x8, #14
fffffff0270af9c4: f9009ac1     	str	x1, [x22, #0x130]
fffffff0270af9c8: f94096c0     	ldr	x0, [x22, #0x128]
fffffff0270af9cc: 52800042     	mov	w2, #0x2        ; =2
fffffff0270af9d0: 9400bdce     	bl	0xfffffff0270df108 <__start+0x3ed80>
fffffff0270af9d4: d2800018     	mov	x24, #0x0       ; =0
fffffff0270af9d8: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270af9dc: 913a8ab5     	add	x21, x21, #0xea2
fffffff0270af9e0: d0fffab6     	adrp	x22, 0xfffffff027005000
fffffff0270af9e4: 913c26d6     	add	x22, x22, #0xf09
fffffff0270af9e8: 52800028     	mov	w8, #0x1        ; =1
fffffff0270af9ec: 14000005     	b	0xfffffff0270afa00 <__start+0xf678>
fffffff0270af9f0: 52800008     	mov	w8, #0x0        ; =0
fffffff0270af9f4: 52800038     	mov	w24, #0x1       ; =1
fffffff0270af9f8: b9402fe9     	ldr	w9, [sp, #0x2c]
fffffff0270af9fc: 36000e49     	tbz	w9, #0x0, 0xfffffff0270afbc4 <__start+0xf83c>
fffffff0270afa00: a9097fff     	stp	xzr, xzr, [sp, #0x90]
fffffff0270afa04: d0fffabb     	adrp	x27, 0xfffffff027005000
fffffff0270afa08: 913a0f7b     	add	x27, x27, #0xe83
fffffff0270afa0c: a9087fff     	stp	xzr, xzr, [sp, #0x80]
fffffff0270afa10: b9002fe8     	str	w8, [sp, #0x2c]
fffffff0270afa14: 37000168     	tbnz	w8, #0x0, 0xfffffff0270afa40 <__start+0xf6b8>
fffffff0270afa18: 52800028     	mov	w8, #0x1        ; =1
fffffff0270afa1c: f90007e8     	str	x8, [sp, #0x8]
fffffff0270afa20: d0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270afa24: 913a0d08     	add	x8, x8, #0xe83
fffffff0270afa28: f90003e8     	str	x8, [sp]
fffffff0270afa2c: 910203fb     	add	x27, sp, #0x80
fffffff0270afa30: 910203e0     	add	x0, sp, #0x80
fffffff0270afa34: d0fffaa3     	adrp	x3, 0xfffffff027005000
fffffff0270afa38: 913a1c63     	add	x3, x3, #0xe87
fffffff0270afa3c: 94000298     	bl	0xfffffff0270b049c <__start+0x10114>
fffffff0270afa40: d2800017     	mov	x23, #0x0       ; =0
fffffff0270afa44: 8b180719     	add	x25, x24, x24, lsl #1
fffffff0270afa48: 52800078     	mov	w24, #0x3       ; =3
fffffff0270afa4c: 14000005     	b	0xfffffff0270afa60 <__start+0xf6d8>
fffffff0270afa50: f900079f     	str	xzr, [x28, #0x8]
fffffff0270afa54: 910006f7     	add	x23, x23, #0x1
fffffff0270afa58: f1000718     	subs	x24, x24, #0x1
fffffff0270afa5c: 54fffca0     	b.eq	0xfffffff0270af9f0 <__start+0xf668>
fffffff0270afa60: f0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270afa64: f940dd08     	ldr	x8, [x8, #0x1b8]
fffffff0270afa68: 91050108     	add	x8, x8, #0x140
fffffff0270afa6c: 8b191108     	add	x8, x8, x25, lsl #4
fffffff0270afa70: 8b17111c     	add	x28, x8, x23, lsl #4
fffffff0270afa74: a9077fff     	stp	xzr, xzr, [sp, #0x70]
fffffff0270afa78: a9067fff     	stp	xzr, xzr, [sp, #0x60]
fffffff0270afa7c: b0fffb68     	adrp	x8, 0xfffffff02701c000
fffffff0270afa80: 911b4108     	add	x8, x8, #0x6d0
fffffff0270afa84: f877791a     	ldr	x26, [x8, x23, lsl #3]
fffffff0270afa88: a9006bfb     	stp	x27, x26, [sp]
fffffff0270afa8c: 910183e0     	add	x0, sp, #0x60
fffffff0270afa90: aa1503e3     	mov	x3, x21
fffffff0270afa94: 94000282     	bl	0xfffffff0270b049c <__start+0x10114>
fffffff0270afa98: f9002fff     	str	xzr, [sp, #0x58]
fffffff0270afa9c: b90057ff     	str	wzr, [sp, #0x54]
fffffff0270afaa0: a9401664     	ldp	x4, x5, [x19]
fffffff0270afaa4: 910183e1     	add	x1, sp, #0x60
fffffff0270afaa8: 910163e2     	add	x2, sp, #0x58
fffffff0270afaac: 910153e3     	add	x3, sp, #0x54
fffffff0270afab0: aa1403e0     	mov	x0, x20
fffffff0270afab4: 94000405     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afab8: 7100041f     	cmp	w0, #0x1
fffffff0270afabc: 540002e1     	b.ne	0xfffffff0270afb18 <__start+0xf790>
fffffff0270afac0: b94057e8     	ldr	w8, [sp, #0x54]
fffffff0270afac4: 7100211f     	cmp	w8, #0x8
fffffff0270afac8: 54000c01     	b.ne	0xfffffff0270afc48 <__start+0xf8c0>
fffffff0270afacc: f9402fe8     	ldr	x8, [sp, #0x58]
fffffff0270afad0: b4000248     	cbz	x8, 0xfffffff0270afb18 <__start+0xf790>
fffffff0270afad4: f9002fff     	str	xzr, [sp, #0x58]
fffffff0270afad8: b90057ff     	str	wzr, [sp, #0x54]
fffffff0270afadc: a9401664     	ldp	x4, x5, [x19]
fffffff0270afae0: 910183e1     	add	x1, sp, #0x60
fffffff0270afae4: 910163e2     	add	x2, sp, #0x58
fffffff0270afae8: 910153e3     	add	x3, sp, #0x54
fffffff0270afaec: aa1403e0     	mov	x0, x20
fffffff0270afaf0: 940003f6     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afaf4: b94057e8     	ldr	w8, [sp, #0x54]
fffffff0270afaf8: 7100211f     	cmp	w8, #0x8
fffffff0270afafc: 54000a61     	b.ne	0xfffffff0270afc48 <__start+0xf8c0>
fffffff0270afb00: f9402fe8     	ldr	x8, [sp, #0x58]
fffffff0270afb04: f9400108     	ldr	x8, [x8]
fffffff0270afb08: f9000388     	str	x8, [x28]
fffffff0270afb0c: f240351f     	tst	x8, #0x3fff
fffffff0270afb10: 54000060     	b.eq	0xfffffff0270afb1c <__start+0xf794>
fffffff0270afb14: 14000056     	b	0xfffffff0270afc6c <__start+0xf8e4>
fffffff0270afb18: f900039f     	str	xzr, [x28]
fffffff0270afb1c: a9006bfb     	stp	x27, x26, [sp]
fffffff0270afb20: 910183e0     	add	x0, sp, #0x60
fffffff0270afb24: aa1603e3     	mov	x3, x22
fffffff0270afb28: 9400025d     	bl	0xfffffff0270b049c <__start+0x10114>
fffffff0270afb2c: f9002fff     	str	xzr, [sp, #0x58]
fffffff0270afb30: b90057ff     	str	wzr, [sp, #0x54]
fffffff0270afb34: a9401664     	ldp	x4, x5, [x19]
fffffff0270afb38: 910183e1     	add	x1, sp, #0x60
fffffff0270afb3c: 910163e2     	add	x2, sp, #0x58
fffffff0270afb40: 910153e3     	add	x3, sp, #0x54
fffffff0270afb44: aa1403e0     	mov	x0, x20
fffffff0270afb48: 940003e0     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afb4c: 7100041f     	cmp	w0, #0x1
fffffff0270afb50: 54fff801     	b.ne	0xfffffff0270afa50 <__start+0xf6c8>
fffffff0270afb54: b94057e8     	ldr	w8, [sp, #0x54]
fffffff0270afb58: 7100211f     	cmp	w8, #0x8
fffffff0270afb5c: 54000761     	b.ne	0xfffffff0270afc48 <__start+0xf8c0>
fffffff0270afb60: f9402fe8     	ldr	x8, [sp, #0x58]
fffffff0270afb64: b4fff768     	cbz	x8, 0xfffffff0270afa50 <__start+0xf6c8>
fffffff0270afb68: f9002fff     	str	xzr, [sp, #0x58]
fffffff0270afb6c: b90057ff     	str	wzr, [sp, #0x54]
fffffff0270afb70: a9401664     	ldp	x4, x5, [x19]
fffffff0270afb74: 910183e1     	add	x1, sp, #0x60
fffffff0270afb78: 910163e2     	add	x2, sp, #0x58
fffffff0270afb7c: 910153e3     	add	x3, sp, #0x54
fffffff0270afb80: aa1403e0     	mov	x0, x20
fffffff0270afb84: 940003d1     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afb88: b94057e8     	ldr	w8, [sp, #0x54]
fffffff0270afb8c: 7100211f     	cmp	w8, #0x8
fffffff0270afb90: 540005c1     	b.ne	0xfffffff0270afc48 <__start+0xf8c0>
fffffff0270afb94: f9402fe8     	ldr	x8, [sp, #0x58]
fffffff0270afb98: f9400108     	ldr	x8, [x8]
fffffff0270afb9c: f240351f     	tst	x8, #0x3fff
fffffff0270afba0: 540024e1     	b.ne	0xfffffff0270b003c <__start+0xfcb4>
fffffff0270afba4: d34efd01     	lsr	x1, x8, #14
fffffff0270afba8: f9000781     	str	x1, [x28, #0x8]
fffffff0270afbac: b4fff548     	cbz	x8, 0xfffffff0270afa54 <__start+0xf6cc>
fffffff0270afbb0: f9400380     	ldr	x0, [x28]
fffffff0270afbb4: b4fff500     	cbz	x0, 0xfffffff0270afa54 <__start+0xf6cc>
fffffff0270afbb8: 52800022     	mov	w2, #0x1        ; =1
fffffff0270afbbc: 9400bd53     	bl	0xfffffff0270df108 <__start+0x3ed80>
fffffff0270afbc0: 17ffffa5     	b	0xfffffff0270afa54 <__start+0xf6cc>
fffffff0270afbc4: f0fffb22     	adrp	x2, 0xfffffff027016000
fffffff0270afbc8: 91298042     	add	x2, x2, #0xa60
fffffff0270afbcc: 910123e3     	add	x3, sp, #0x48
fffffff0270afbd0: aa1303e0     	mov	x0, x19
fffffff0270afbd4: d2800001     	mov	x1, #0x0        ; =0
fffffff0270afbd8: 94000336     	bl	0xfffffff0270b08b0 <__start+0x10528>
fffffff0270afbdc: 7100041f     	cmp	w0, #0x1
fffffff0270afbe0: 54003d41     	b.ne	0xfffffff0270b0388 <__start+0x10000>
fffffff0270afbe4: f90033ff     	str	xzr, [sp, #0x60]
fffffff0270afbe8: b90057ff     	str	wzr, [sp, #0x54]
fffffff0270afbec: f94027f4     	ldr	x20, [sp, #0x48]
fffffff0270afbf0: a9401664     	ldp	x4, x5, [x19]
fffffff0270afbf4: d0fffaa1     	adrp	x1, 0xfffffff027005000
fffffff0270afbf8: 9135ec21     	add	x1, x1, #0xd7b
fffffff0270afbfc: 910183e2     	add	x2, sp, #0x60
fffffff0270afc00: 910153e3     	add	x3, sp, #0x54
fffffff0270afc04: aa1403e0     	mov	x0, x20
fffffff0270afc08: 940003b0     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afc0c: 7100041f     	cmp	w0, #0x1
fffffff0270afc10: 540003c1     	b.ne	0xfffffff0270afc88 <__start+0xf900>
fffffff0270afc14: b94057e8     	ldr	w8, [sp, #0x54]
fffffff0270afc18: 7100111f     	cmp	w8, #0x4
fffffff0270afc1c: f0000296     	adrp	x22, 0xfffffff027102000
fffffff0270afc20: 910102d6     	add	x22, x22, #0x40
fffffff0270afc24: 54003e41     	b.ne	0xfffffff0270b03ec <__start+0x10064>
fffffff0270afc28: f94033e8     	ldr	x8, [sp, #0x60]
fffffff0270afc2c: b9400108     	ldr	w8, [x8]
fffffff0270afc30: 7100011f     	cmp	w8, #0x0
fffffff0270afc34: 1a9f07e8     	cset	w8, ne
fffffff0270afc38: f0ffff09     	adrp	x9, 0xfffffff027092000
fffffff0270afc3c: f940dd29     	ldr	x9, [x9, #0x1b8]
fffffff0270afc40: 39068128     	strb	w8, [x9, #0x1a0]
fffffff0270afc44: 14000017     	b	0xfffffff0270afca0 <__start+0xf918>
fffffff0270afc48: 52800109     	mov	w9, #0x8        ; =8
fffffff0270afc4c: a90123e9     	stp	x9, x8, [sp, #0x10]
fffffff0270afc50: d0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270afc54: 9111a108     	add	x8, x8, #0x468
fffffff0270afc58: 910183e9     	add	x9, sp, #0x60
fffffff0270afc5c: a90027e8     	stp	x8, x9, [sp]
fffffff0270afc60: d0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270afc64: 9111e000     	add	x0, x0, #0x478
fffffff0270afc68: 94010e25     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270afc6c: d0fffaa9     	adrp	x9, 0xfffffff027005000
fffffff0270afc70: 913bad29     	add	x9, x9, #0xeeb
fffffff0270afc74: a90123fa     	stp	x26, x8, [sp, #0x10]
fffffff0270afc78: a9006fe9     	stp	x9, x27, [sp]
fffffff0270afc7c: d0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270afc80: 913ac400     	add	x0, x0, #0xeb1
fffffff0270afc84: 94010e1e     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270afc88: f0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270afc8c: f940dd08     	ldr	x8, [x8, #0x1b8]
fffffff0270afc90: 52800029     	mov	w9, #0x1        ; =1
fffffff0270afc94: 39068109     	strb	w9, [x8, #0x1a0]
fffffff0270afc98: f0000296     	adrp	x22, 0xfffffff027102000
fffffff0270afc9c: 910102d6     	add	x22, x22, #0x40
fffffff0270afca0: a9401664     	ldp	x4, x5, [x19]
fffffff0270afca4: d0fffaa1     	adrp	x1, 0xfffffff027005000
fffffff0270afca8: 91373021     	add	x1, x1, #0xdcc
fffffff0270afcac: 910183e2     	add	x2, sp, #0x60
fffffff0270afcb0: 910153e3     	add	x3, sp, #0x54
fffffff0270afcb4: aa1403e0     	mov	x0, x20
fffffff0270afcb8: 94000384     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afcbc: 7100041f     	cmp	w0, #0x1
fffffff0270afcc0: d0000277     	adrp	x23, 0xfffffff0270fd000
fffffff0270afcc4: 54000301     	b.ne	0xfffffff0270afd24 <__start+0xf99c>
fffffff0270afcc8: b94057e8     	ldr	w8, [sp, #0x54]
fffffff0270afccc: 7100111f     	cmp	w8, #0x4
fffffff0270afcd0: 540039e1     	b.ne	0xfffffff0270b040c <__start+0x10084>
fffffff0270afcd4: f94033e8     	ldr	x8, [sp, #0x60]
fffffff0270afcd8: 3940010a     	ldrb	w10, [x8]
fffffff0270afcdc: 51000549     	sub	w9, w10, #0x1
fffffff0270afce0: f0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270afce4: f940dd08     	ldr	x8, [x8, #0x1b8]
fffffff0270afce8: 39068509     	strb	w9, [x8, #0x1a1]
fffffff0270afcec: 5100a14a     	sub	w10, w10, #0x28
fffffff0270afcf0: 7100255f     	cmp	w10, #0x9
fffffff0270afcf4: 54000203     	b.lo	0xfffffff0270afd34 <__start+0xf9ac>
fffffff0270afcf8: 12001d28     	and	w8, w9, #0xff
fffffff0270afcfc: 11000508     	add	w8, w8, #0x1
fffffff0270afd00: 52800609     	mov	w9, #0x30       ; =48
fffffff0270afd04: 5280050a     	mov	w10, #0x28      ; =40
fffffff0270afd08: d0fffaab     	adrp	x11, 0xfffffff027005000
fffffff0270afd0c: 912b396b     	add	x11, x11, #0xace
fffffff0270afd10: a90127ea     	stp	x10, x9, [sp, #0x10]
fffffff0270afd14: a90023eb     	stp	x11, x8, [sp]
fffffff0270afd18: d0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270afd1c: 91381400     	add	x0, x0, #0xe05
fffffff0270afd20: 94010df7     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270afd24: f0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270afd28: f940dd08     	ldr	x8, [x8, #0x1b8]
fffffff0270afd2c: 528004e9     	mov	w9, #0x27       ; =39
fffffff0270afd30: 39068509     	strb	w9, [x8, #0x1a1]
fffffff0270afd34: 92401d29     	and	x9, x9, #0xff
fffffff0270afd38: cb0903e9     	neg	x9, x9
fffffff0270afd3c: 9280000a     	mov	x10, #-0x1      ; =-1
fffffff0270afd40: 9ac92549     	lsr	x9, x10, x9
fffffff0270afd44: 925c2929     	and	x9, x9, #0x7ff000000000
fffffff0270afd48: f900d509     	str	x9, [x8, #0x1a8]
fffffff0270afd4c: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270afd50: b9005bff     	str	wzr, [sp, #0x58]
fffffff0270afd54: a9401664     	ldp	x4, x5, [x19]
fffffff0270afd58: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270afd5c: 91397eb5     	add	x21, x21, #0xe5f
fffffff0270afd60: 910203e2     	add	x2, sp, #0x80
fffffff0270afd64: 910163e3     	add	x3, sp, #0x58
fffffff0270afd68: aa1403e0     	mov	x0, x20
fffffff0270afd6c: aa1503e1     	mov	x1, x21
fffffff0270afd70: 94000356     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afd74: 7100041f     	cmp	w0, #0x1
fffffff0270afd78: 54000281     	b.ne	0xfffffff0270afdc8 <__start+0xfa40>
fffffff0270afd7c: b9405be8     	ldr	w8, [sp, #0x58]
fffffff0270afd80: 7100111f     	cmp	w8, #0x4
fffffff0270afd84: 54002801     	b.ne	0xfffffff0270b0284 <__start+0xfefc>
fffffff0270afd88: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270afd8c: b40001e8     	cbz	x8, 0xfffffff0270afdc8 <__start+0xfa40>
fffffff0270afd90: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270afd94: b9005bff     	str	wzr, [sp, #0x58]
fffffff0270afd98: a9401664     	ldp	x4, x5, [x19]
fffffff0270afd9c: 910203e2     	add	x2, sp, #0x80
fffffff0270afda0: 910163e3     	add	x3, sp, #0x58
fffffff0270afda4: aa1403e0     	mov	x0, x20
fffffff0270afda8: aa1503e1     	mov	x1, x21
fffffff0270afdac: 94000347     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afdb0: b9405be8     	ldr	w8, [sp, #0x58]
fffffff0270afdb4: 7100111f     	cmp	w8, #0x4
fffffff0270afdb8: 54002661     	b.ne	0xfffffff0270b0284 <__start+0xfefc>
fffffff0270afdbc: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270afdc0: b9400108     	ldr	w8, [x8]
fffffff0270afdc4: 14000002     	b	0xfffffff0270afdcc <__start+0xfa44>
fffffff0270afdc8: 52800808     	mov	w8, #0x40       ; =64
fffffff0270afdcc: f0ffff09     	adrp	x9, 0xfffffff027092000
fffffff0270afdd0: f940dd29     	ldr	x9, [x9, #0x1b8]
fffffff0270afdd4: f900d928     	str	x8, [x9, #0x1b0]
fffffff0270afdd8: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270afddc: b9005bff     	str	wzr, [sp, #0x58]
fffffff0270afde0: a9401664     	ldp	x4, x5, [x19]
fffffff0270afde4: d0fffab5     	adrp	x21, 0xfffffff027005000
fffffff0270afde8: 9139c6b5     	add	x21, x21, #0xe71
fffffff0270afdec: 910203e2     	add	x2, sp, #0x80
fffffff0270afdf0: 910163e3     	add	x3, sp, #0x58
fffffff0270afdf4: aa1403e0     	mov	x0, x20
fffffff0270afdf8: aa1503e1     	mov	x1, x21
fffffff0270afdfc: 94000333     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afe00: 7100041f     	cmp	w0, #0x1
fffffff0270afe04: 540002c1     	b.ne	0xfffffff0270afe5c <__start+0xfad4>
fffffff0270afe08: b9405be8     	ldr	w8, [sp, #0x58]
fffffff0270afe0c: 7100111f     	cmp	w8, #0x4
fffffff0270afe10: 540023a1     	b.ne	0xfffffff0270b0284 <__start+0xfefc>
fffffff0270afe14: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270afe18: b4000228     	cbz	x8, 0xfffffff0270afe5c <__start+0xfad4>
fffffff0270afe1c: f90043ff     	str	xzr, [sp, #0x80]
fffffff0270afe20: b9005bff     	str	wzr, [sp, #0x58]
fffffff0270afe24: a9401664     	ldp	x4, x5, [x19]
fffffff0270afe28: d0fffab3     	adrp	x19, 0xfffffff027005000
fffffff0270afe2c: 9139c673     	add	x19, x19, #0xe71
fffffff0270afe30: 910203e2     	add	x2, sp, #0x80
fffffff0270afe34: 910163e3     	add	x3, sp, #0x58
fffffff0270afe38: aa1403e0     	mov	x0, x20
fffffff0270afe3c: aa1303e1     	mov	x1, x19
fffffff0270afe40: 94000322     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270afe44: b9405be8     	ldr	w8, [sp, #0x58]
fffffff0270afe48: 7100111f     	cmp	w8, #0x4
fffffff0270afe4c: 540030c1     	b.ne	0xfffffff0270b0464 <__start+0x100dc>
fffffff0270afe50: f94043e8     	ldr	x8, [sp, #0x80]
fffffff0270afe54: b9400108     	ldr	w8, [x8]
fffffff0270afe58: 14000002     	b	0xfffffff0270afe60 <__start+0xfad8>
fffffff0270afe5c: 52802008     	mov	w8, #0x100      ; =256
fffffff0270afe60: f0ffff09     	adrp	x9, 0xfffffff027092000
fffffff0270afe64: f940dd33     	ldr	x19, [x9, #0x1b8]
fffffff0270afe68: f900de68     	str	x8, [x19, #0x1b8]
fffffff0270afe6c: f9400a68     	ldr	x8, [x19, #0x10]
fffffff0270afe70: f100051f     	cmp	x8, #0x1
fffffff0270afe74: 54000740     	b.eq	0xfffffff0270aff5c <__start+0xfbd4>
fffffff0270afe78: b5001748     	cbnz	x8, 0xfffffff0270b0160 <__start+0xfdd8>
fffffff0270afe7c: f8bfc2c8     	ldapr	x8, [x22]
fffffff0270afe80: 37382728     	tbnz	w8, #0x7, 0xfffffff0270b0364 <__start+0xffdc>
fffffff0270afe84: 52800140     	mov	w0, #0xa        ; =10
fffffff0270afe88: 52800021     	mov	w1, #0x1        ; =1
fffffff0270afe8c: 9400bb99     	bl	0xfffffff0270decf0 <__start+0x3e968>
fffffff0270afe90: f9000e60     	str	x0, [x19, #0x18]
fffffff0270afe94: 52800048     	mov	w8, #0x2        ; =2
fffffff0270afe98: 39000008     	strb	w8, [x0]
fffffff0270afe9c: f9400e74     	ldr	x20, [x19, #0x18]
fffffff0270afea0: f8bfc2c8     	ldapr	x8, [x22]
fffffff0270afea4: 37382608     	tbnz	w8, #0x7, 0xfffffff0270b0364 <__start+0xffdc>
fffffff0270afea8: 52800140     	mov	w0, #0xa        ; =10
fffffff0270afeac: 52800021     	mov	w1, #0x1        ; =1
fffffff0270afeb0: 9400bb90     	bl	0xfffffff0270decf0 <__start+0x3e968>
fffffff0270afeb4: 94008c27     	bl	0xfffffff0270d2f50 <__start+0x32bc8>
fffffff0270afeb8: 39400288     	ldrb	w8, [x20]
fffffff0270afebc: 721f091f     	tst	w8, #0xe
fffffff0270afec0: 540027e0     	b.eq	0xfffffff0270b03bc <__start+0x10034>
fffffff0270afec4: f9000a80     	str	x0, [x20, #0x10]
fffffff0270afec8: f9400e68     	ldr	x8, [x19, #0x18]
fffffff0270afecc: 52800809     	mov	w9, #0x40       ; =64
fffffff0270afed0: 79003109     	strh	w9, [x8, #0x18]
fffffff0270afed4: 52800049     	mov	w9, #0x2        ; =2
fffffff0270afed8: 39006909     	strb	w9, [x8, #0x1a]
fffffff0270afedc: f9400e69     	ldr	x9, [x19, #0x18]
fffffff0270afee0: 39400128     	ldrb	w8, [x9]
fffffff0270afee4: 721f091f     	tst	w8, #0xe
fffffff0270afee8: 54002720     	b.eq	0xfffffff0270b03cc <__start+0x10044>
fffffff0270afeec: f9400920     	ldr	x0, [x9, #0x10]
fffffff0270afef0: f8bfc2c8     	ldapr	x8, [x22]
fffffff0270afef4: 364029c8     	tbz	w8, #0x8, 0xfffffff0270b042c <__start+0x100a4>
fffffff0270afef8: b949fae8     	ldr	w8, [x23, #0x9f8]
fffffff0270afefc: 34000ae8     	cbz	w8, 0xfffffff0270b0058 <__start+0xfcd0>
fffffff0270aff00: d2800009     	mov	x9, #0x0        ; =0
fffffff0270aff04: d000026a     	adrp	x10, 0xfffffff0270fd000
fffffff0270aff08: 9128014a     	add	x10, x10, #0xa00
fffffff0270aff0c: 14000004     	b	0xfffffff0270aff1c <__start+0xfb94>
fffffff0270aff10: 91000529     	add	x9, x9, #0x1
fffffff0270aff14: f1000508     	subs	x8, x8, #0x1
fffffff0270aff18: 54000a00     	b.eq	0xfffffff0270b0058 <__start+0xfcd0>
fffffff0270aff1c: 8b09052c     	add	x12, x9, x9, lsl #1
fffffff0270aff20: 8b0c0d4b     	add	x11, x10, x12, lsl #3
fffffff0270aff24: ca0b0150     	eor	x16, x10, x11
fffffff0270aff28: f24a261f     	tst	x16, #0xffc0000000000000
fffffff0270aff2c: 54000040     	b.eq	0xfffffff0270aff34 <__start+0xfbac>
fffffff0270aff30: f2f9144b     	movk	x11, #0xc8a2, lsl #48
fffffff0270aff34: f940016d     	ldr	x13, [x11]
fffffff0270aff38: eb0d000c     	subs	x12, x0, x13
fffffff0270aff3c: 54fffea3     	b.lo	0xfffffff0270aff10 <__start+0xfb88>
fffffff0270aff40: b940116e     	ldr	w14, [x11, #0x10]
fffffff0270aff44: 8b0e39ad     	add	x13, x13, x14, lsl #14
fffffff0270aff48: eb0d001f     	cmp	x0, x13
fffffff0270aff4c: 54fffe22     	b.hs	0xfffffff0270aff10 <__start+0xfb88>
fffffff0270aff50: f9400568     	ldr	x8, [x11, #0x8]
fffffff0270aff54: 8b080180     	add	x0, x12, x8
fffffff0270aff58: 14000041     	b	0xfffffff0270b005c <__start+0xfcd4>
fffffff0270aff5c: f8bfc2c8     	ldapr	x8, [x22]
fffffff0270aff60: 37382028     	tbnz	w8, #0x7, 0xfffffff0270b0364 <__start+0xffdc>
fffffff0270aff64: 52800140     	mov	w0, #0xa        ; =10
fffffff0270aff68: 52800021     	mov	w1, #0x1        ; =1
fffffff0270aff6c: 9400bb61     	bl	0xfffffff0270decf0 <__start+0x3e968>
fffffff0270aff70: f9000e60     	str	x0, [x19, #0x18]
fffffff0270aff74: 52800108     	mov	w8, #0x8        ; =8
fffffff0270aff78: 39000008     	strb	w8, [x0]
fffffff0270aff7c: f9400e74     	ldr	x20, [x19, #0x18]
fffffff0270aff80: f8bfc2c8     	ldapr	x8, [x22]
fffffff0270aff84: 37381f08     	tbnz	w8, #0x7, 0xfffffff0270b0364 <__start+0xffdc>
fffffff0270aff88: 52800140     	mov	w0, #0xa        ; =10
fffffff0270aff8c: 52800021     	mov	w1, #0x1        ; =1
fffffff0270aff90: 9400bb58     	bl	0xfffffff0270decf0 <__start+0x3e968>
fffffff0270aff94: 94008bef     	bl	0xfffffff0270d2f50 <__start+0x32bc8>
fffffff0270aff98: 39400288     	ldrb	w8, [x20]
fffffff0270aff9c: 721f091f     	tst	w8, #0xe
fffffff0270affa0: 540020e0     	b.eq	0xfffffff0270b03bc <__start+0x10034>
fffffff0270affa4: f9000a80     	str	x0, [x20, #0x10]
fffffff0270affa8: f9400e68     	ldr	x8, [x19, #0x18]
fffffff0270affac: 52800809     	mov	w9, #0x40       ; =64
fffffff0270affb0: 79003109     	strh	w9, [x8, #0x18]
fffffff0270affb4: 52800049     	mov	w9, #0x2        ; =2
fffffff0270affb8: 39006909     	strb	w9, [x8, #0x1a]
fffffff0270affbc: f9400e69     	ldr	x9, [x19, #0x18]
fffffff0270affc0: 39400128     	ldrb	w8, [x9]
fffffff0270affc4: 721f091f     	tst	w8, #0xe
fffffff0270affc8: 54002020     	b.eq	0xfffffff0270b03cc <__start+0x10044>
fffffff0270affcc: f9400920     	ldr	x0, [x9, #0x10]
fffffff0270affd0: f8bfc2c8     	ldapr	x8, [x22]
fffffff0270affd4: 364023a8     	tbz	w8, #0x8, 0xfffffff0270b0448 <__start+0x100c0>
fffffff0270affd8: b949fae8     	ldr	w8, [x23, #0x9f8]
fffffff0270affdc: 340007c8     	cbz	w8, 0xfffffff0270b00d4 <__start+0xfd4c>
fffffff0270affe0: d2800009     	mov	x9, #0x0        ; =0
fffffff0270affe4: d000026a     	adrp	x10, 0xfffffff0270fd000
fffffff0270affe8: 9128014a     	add	x10, x10, #0xa00
fffffff0270affec: 14000004     	b	0xfffffff0270afffc <__start+0xfc74>
fffffff0270afff0: 91000529     	add	x9, x9, #0x1
fffffff0270afff4: f1000508     	subs	x8, x8, #0x1
fffffff0270afff8: 540006e0     	b.eq	0xfffffff0270b00d4 <__start+0xfd4c>
fffffff0270afffc: 8b09052c     	add	x12, x9, x9, lsl #1
fffffff0270b0000: 8b0c0d4b     	add	x11, x10, x12, lsl #3
fffffff0270b0004: ca0b0150     	eor	x16, x10, x11
fffffff0270b0008: f24a261f     	tst	x16, #0xffc0000000000000
fffffff0270b000c: 54000040     	b.eq	0xfffffff0270b0014 <__start+0xfc8c>
fffffff0270b0010: f2f9144b     	movk	x11, #0xc8a2, lsl #48
fffffff0270b0014: f940016d     	ldr	x13, [x11]
fffffff0270b0018: eb0d000c     	subs	x12, x0, x13
fffffff0270b001c: 54fffea3     	b.lo	0xfffffff0270afff0 <__start+0xfc68>
fffffff0270b0020: b940116e     	ldr	w14, [x11, #0x10]
fffffff0270b0024: 8b0e39ad     	add	x13, x13, x14, lsl #14
fffffff0270b0028: eb0d001f     	cmp	x0, x13
fffffff0270b002c: 54fffe22     	b.hs	0xfffffff0270afff0 <__start+0xfc68>
fffffff0270b0030: f9400568     	ldr	x8, [x11, #0x8]
fffffff0270b0034: 8b080180     	add	x0, x12, x8
fffffff0270b0038: 14000028     	b	0xfffffff0270b00d8 <__start+0xfd50>
fffffff0270b003c: b0fffaa9     	adrp	x9, 0xfffffff027005000
fffffff0270b0040: 913bad29     	add	x9, x9, #0xeeb
fffffff0270b0044: a90123fa     	stp	x26, x8, [sp, #0x10]
fffffff0270b0048: a9006fe9     	stp	x9, x27, [sp]
fffffff0270b004c: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b0050: 913c6000     	add	x0, x0, #0xf18
fffffff0270b0054: 94010d2a     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b0058: 9400bae1     	bl	0xfffffff0270debdc <__start+0x3e854>
fffffff0270b005c: d0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270b0060: f940dd08     	ldr	x8, [x8, #0x1b8]
fffffff0270b0064: f9408509     	ldr	x9, [x8, #0x108]
fffffff0270b0068: 92748d29     	and	x9, x9, #0xfffffffff000
fffffff0270b006c: b2400529     	orr	x9, x9, #0x3
fffffff0270b0070: f9000809     	str	x9, [x0, #0x10]
fffffff0270b0074: 3946810a     	ldrb	w10, [x8, #0x1a0]
fffffff0270b0078: 3946850b     	ldrb	w11, [x8, #0x1a1]
fffffff0270b007c: 4b0b03ec     	neg	w12, w11
fffffff0270b0080: 92800009     	mov	x9, #-0x1       ; =-1
fffffff0270b0084: 9acc252c     	lsr	x12, x9, x12
fffffff0270b0088: 7200015f     	tst	w10, #0x1
fffffff0270b008c: d2c0020a     	mov	x10, #0x1000000000 ; =68719476736
fffffff0270b0090: 9a9f114a     	csel	x10, x10, xzr, ne
fffffff0270b0094: 92dff20d     	mov	x13, #-0xff9000000001 ; =-280993940373505
fffffff0270b0098: f2e0000d     	movk	x13, #0x0, lsl #48
fffffff0270b009c: 9a8c11ae     	csel	x14, x13, x12, ne
fffffff0270b00a0: 5280002c     	mov	w12, #0x1       ; =1
fffffff0270b00a4: f900126a     	str	x10, [x19, #0x20]
fffffff0270b00a8: a902ba6c     	stp	x12, x14, [x19, #0x28]
fffffff0270b00ac: b0fffb4a     	adrp	x10, 0xfffffff027019000
fffffff0270b00b0: 3dc25540     	ldr	q0, [x10, #0x950]
fffffff0270b00b4: 3d800fe0     	str	q0, [sp, #0x30]
fffffff0270b00b8: f9401fea     	ldr	x10, [sp, #0x38]
fffffff0270b00bc: f900226a     	str	x10, [x19, #0x40]
fffffff0270b00c0: f9401bea     	ldr	x10, [sp, #0x30]
fffffff0270b00c4: f9001e6a     	str	x10, [x19, #0x38]
fffffff0270b00c8: 9acb212a     	lsl	x10, x9, x11
fffffff0270b00cc: a904fe6a     	stp	x10, xzr, [x19, #0x48]
fffffff0270b00d0: 14000022     	b	0xfffffff0270b0158 <__start+0xfdd0>
fffffff0270b00d4: 9400bac2     	bl	0xfffffff0270debdc <__start+0x3e854>
fffffff0270b00d8: d0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270b00dc: f940dd08     	ldr	x8, [x8, #0x1b8]
fffffff0270b00e0: f9408509     	ldr	x9, [x8, #0x108]
fffffff0270b00e4: 92748d29     	and	x9, x9, #0xfffffffff000
fffffff0270b00e8: b2400529     	orr	x9, x9, #0x3
fffffff0270b00ec: f9000809     	str	x9, [x0, #0x10]
fffffff0270b00f0: 39468109     	ldrb	w9, [x8, #0x1a0]
fffffff0270b00f4: 3946850a     	ldrb	w10, [x8, #0x1a1]
fffffff0270b00f8: 4b0a03eb     	neg	w11, w10
fffffff0270b00fc: 9280000c     	mov	x12, #-0x1      ; =-1
fffffff0270b0100: 9acb258b     	lsr	x11, x12, x11
fffffff0270b0104: 9aca218a     	lsl	x10, x12, x10
fffffff0270b0108: 92dff20d     	mov	x13, #-0xff9000000001 ; =-280993940373505
fffffff0270b010c: f2e0000d     	movk	x13, #0x0, lsl #48
fffffff0270b0110: d2c0020e     	mov	x14, #0x1000000000 ; =68719476736
fffffff0270b0114: 5280002f     	mov	w15, #0x1       ; =1
fffffff0270b0118: 7200013f     	tst	w9, #0x1
fffffff0270b011c: aa0a03e9     	mov	x9, x10
fffffff0270b0120: 9a8e03ee     	csel	x14, xzr, x14, eq
fffffff0270b0124: 9a8d016b     	csel	x11, x11, x13, eq
fffffff0270b0128: 9a8f014a     	csel	x10, x10, x15, eq
fffffff0270b012c: 9a9f018c     	csel	x12, x12, xzr, eq
fffffff0270b0130: a9022a6e     	stp	x14, x10, [x19, #0x20]
fffffff0270b0134: a903326b     	stp	x11, x12, [x19, #0x30]
fffffff0270b0138: 5280002a     	mov	w10, #0x1       ; =1
fffffff0270b013c: d2c0040b     	mov	x11, #0x2000000000 ; =137438953472
fffffff0270b0140: 8b0b012b     	add	x11, x9, x11
fffffff0270b0144: f900226a     	str	x10, [x19, #0x40]
fffffff0270b0148: a904fe6b     	stp	x11, xzr, [x19, #0x48]
fffffff0270b014c: 92dffa0a     	mov	x10, #-0xffd000000001 ; =-281268818280449
fffffff0270b0150: f2e0000a     	movk	x10, #0x0, lsl #48
fffffff0270b0154: 8b0a0129     	add	x9, x9, x10
fffffff0270b0158: f9002e69     	str	x9, [x19, #0x58]
fffffff0270b015c: aa0803f3     	mov	x19, x8
fffffff0270b0160: 3901827f     	strb	wzr, [x19, #0x60]
fffffff0270b0164: f9409660     	ldr	x0, [x19, #0x128]
fffffff0270b0168: f8bfc2c8     	ldapr	x8, [x22]
fffffff0270b016c: 364011a8     	tbz	w8, #0x8, 0xfffffff0270b03a0 <__start+0x10018>
fffffff0270b0170: b949fae8     	ldr	w8, [x23, #0x9f8]
fffffff0270b0174: 34000308     	cbz	w8, 0xfffffff0270b01d4 <__start+0xfe4c>
fffffff0270b0178: d2800009     	mov	x9, #0x0        ; =0
fffffff0270b017c: b000026a     	adrp	x10, 0xfffffff0270fd000
fffffff0270b0180: 9128014a     	add	x10, x10, #0xa00
fffffff0270b0184: 14000004     	b	0xfffffff0270b0194 <__start+0xfe0c>
fffffff0270b0188: 91000529     	add	x9, x9, #0x1
fffffff0270b018c: f1000508     	subs	x8, x8, #0x1
fffffff0270b0190: 54000220     	b.eq	0xfffffff0270b01d4 <__start+0xfe4c>
fffffff0270b0194: 8b09052c     	add	x12, x9, x9, lsl #1
fffffff0270b0198: 8b0c0d4b     	add	x11, x10, x12, lsl #3
fffffff0270b019c: ca0b0150     	eor	x16, x10, x11
fffffff0270b01a0: f24a261f     	tst	x16, #0xffc0000000000000
fffffff0270b01a4: 54000040     	b.eq	0xfffffff0270b01ac <__start+0xfe24>
fffffff0270b01a8: f2f9144b     	movk	x11, #0xc8a2, lsl #48
fffffff0270b01ac: f940016d     	ldr	x13, [x11]
fffffff0270b01b0: eb0d000c     	subs	x12, x0, x13
fffffff0270b01b4: 54fffea3     	b.lo	0xfffffff0270b0188 <__start+0xfe00>
fffffff0270b01b8: b940116e     	ldr	w14, [x11, #0x10]
fffffff0270b01bc: 8b0e39ad     	add	x13, x13, x14, lsl #14
fffffff0270b01c0: eb0d001f     	cmp	x0, x13
fffffff0270b01c4: 54fffe22     	b.hs	0xfffffff0270b0188 <__start+0xfe00>
fffffff0270b01c8: f9400568     	ldr	x8, [x11, #0x8]
fffffff0270b01cc: 8b080180     	add	x0, x12, x8
fffffff0270b01d0: 14000002     	b	0xfffffff0270b01d8 <__start+0xfe50>
fffffff0270b01d4: 9400ba82     	bl	0xfffffff0270debdc <__start+0x3e854>
fffffff0270b01d8: d2800008     	mov	x8, #0x0        ; =0
fffffff0270b01dc: d2800049     	mov	x9, #0x2        ; =2
fffffff0270b01e0: f2e963a9     	movk	x9, #0x4b1d, lsl #48
fffffff0270b01e4: f9000009     	str	x9, [x0]
fffffff0270b01e8: 529fffe9     	mov	w9, #0xffff     ; =65535
fffffff0270b01ec: b9001809     	str	w9, [x0, #0x18]
fffffff0270b01f0: f903201f     	str	xzr, [x0, #0x640]
fffffff0270b01f4: 52800029     	mov	w9, #0x1        ; =1
fffffff0270b01f8: 3918e009     	strb	w9, [x0, #0x638]
fffffff0270b01fc: 91008009     	add	x9, x0, #0x20
fffffff0270b0200: 5280082a     	mov	w10, #0x41      ; =65
fffffff0270b0204: 8b08050b     	add	x11, x8, x8, lsl #1
fffffff0270b0208: 8b0b0d2b     	add	x11, x9, x11, lsl #3
fffffff0270b020c: b900017f     	str	wzr, [x11]
fffffff0270b0210: f900057f     	str	xzr, [x11, #0x8]
fffffff0270b0214: f900097f     	str	xzr, [x11, #0x10]
fffffff0270b0218: 91000508     	add	x8, x8, #0x1
fffffff0270b021c: f100054a     	subs	x10, x10, #0x1
fffffff0270b0220: 54ffff21     	b.ne	0xfffffff0270b0204 <__start+0xfe7c>
fffffff0270b0224: d0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270b0228: f940dd08     	ldr	x8, [x8, #0x1b8]
fffffff0270b022c: f9009d00     	str	x0, [x8, #0x138]
fffffff0270b0230: f940d909     	ldr	x9, [x8, #0x1b0]
fffffff0270b0234: d37ced29     	lsl	x9, x9, #4
fffffff0270b0238: 91012129     	add	x9, x9, #0x48
fffffff0270b023c: f900e109     	str	x9, [x8, #0x1c0]
fffffff0270b0240: f85a03a8     	ldur	x8, [x29, #-0x60]
fffffff0270b0244: 90000269     	adrp	x9, 0xfffffff0270fc000
fffffff0270b0248: 91000129     	add	x9, x9, #0x0
fffffff0270b024c: f9400129     	ldr	x9, [x9]
fffffff0270b0250: eb08013f     	cmp	x9, x8
fffffff0270b0254: 54001221     	b.ne	0xfffffff0270b0498 <__start+0x10110>
fffffff0270b0258: 52800000     	mov	w0, #0x0        ; =0
fffffff0270b025c: a9507bfd     	ldp	x29, x30, [sp, #0x100]
fffffff0270b0260: a94f4ff4     	ldp	x20, x19, [sp, #0xf0]
fffffff0270b0264: a94e57f6     	ldp	x22, x21, [sp, #0xe0]
fffffff0270b0268: a94d5ff8     	ldp	x24, x23, [sp, #0xd0]
fffffff0270b026c: a94c67fa     	ldp	x26, x25, [sp, #0xc0]
fffffff0270b0270: a94b6ffc     	ldp	x28, x27, [sp, #0xb0]
fffffff0270b0274: 910443ff     	add	sp, sp, #0x110
fffffff0270b0278: d65f0fff     	retab
fffffff0270b027c: 52800109     	mov	w9, #0x8        ; =8
fffffff0270b0280: 14000002     	b	0xfffffff0270b0288 <__start+0xff00>
fffffff0270b0284: 52800089     	mov	w9, #0x4        ; =4
fffffff0270b0288: b0fffaaa     	adrp	x10, 0xfffffff027005000
fffffff0270b028c: 9111a14a     	add	x10, x10, #0x468
fffffff0270b0290: a90123e9     	stp	x9, x8, [sp, #0x10]
fffffff0270b0294: f90007f5     	str	x21, [sp, #0x8]
fffffff0270b0298: f90003ea     	str	x10, [sp]
fffffff0270b029c: 17fffe71     	b	0xfffffff0270afc60 <__start+0xf8d8>
fffffff0270b02a0: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b02a4: 912b3908     	add	x8, x8, #0xace
fffffff0270b02a8: f90003e8     	str	x8, [sp]
fffffff0270b02ac: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b02b0: 912ad400     	add	x0, x0, #0xab5
fffffff0270b02b4: 94010c92     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b02b8: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b02bc: 912b3908     	add	x8, x8, #0xace
fffffff0270b02c0: f90003e8     	str	x8, [sp]
fffffff0270b02c4: f0fffaa0     	adrp	x0, 0xfffffff027007000
fffffff0270b02c8: 911e6400     	add	x0, x0, #0x799
fffffff0270b02cc: 94010c8c     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b02d0: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b02d4: 912b3908     	add	x8, x8, #0xace
fffffff0270b02d8: a90003e8     	stp	x8, x0, [sp]
fffffff0270b02dc: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b02e0: 912b9400     	add	x0, x0, #0xae5
fffffff0270b02e4: 94010c86     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b02e8: b0fffaa9     	adrp	x9, 0xfffffff027005000
fffffff0270b02ec: 912b3929     	add	x9, x9, #0xace
fffffff0270b02f0: a90023e9     	stp	x9, x8, [sp]
fffffff0270b02f4: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b02f8: 912db800     	add	x0, x0, #0xb6e
fffffff0270b02fc: 94010c80     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b0300: b0fffaa9     	adrp	x9, 0xfffffff027005000
fffffff0270b0304: 912b3929     	add	x9, x9, #0xace
fffffff0270b0308: a90023e9     	stp	x9, x8, [sp]
fffffff0270b030c: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b0310: 91302800     	add	x0, x0, #0xc0a
fffffff0270b0314: 94010c7a     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b0318: b0fffaa9     	adrp	x9, 0xfffffff027005000
fffffff0270b031c: 912b3929     	add	x9, x9, #0xace
fffffff0270b0320: a90023e9     	stp	x9, x8, [sp]
fffffff0270b0324: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b0328: 9131e800     	add	x0, x0, #0xc7a
fffffff0270b032c: 94010c74     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b0330: d0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270b0334: f940e508     	ldr	x8, [x8, #0x1c8]
fffffff0270b0338: 90ffff09     	adrp	x9, 0xfffffff027090000
fffffff0270b033c: f947f929     	ldr	x9, [x9, #0xff0]
fffffff0270b0340: cb080008     	sub	x8, x0, x8
fffffff0270b0344: 8b090100     	add	x0, x8, x9
fffffff0270b0348: 17fffd73     	b	0xfffffff0270af914 <__start+0xf58c>
fffffff0270b034c: b0fffaa9     	adrp	x9, 0xfffffff027005000
fffffff0270b0350: 912b3929     	add	x9, x9, #0xace
fffffff0270b0354: a90023e9     	stp	x9, x8, [sp]
fffffff0270b0358: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b035c: 9133d800     	add	x0, x0, #0xcf6
fffffff0270b0360: 94010c67     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b0364: c8dffeca     	ldar	x10, [x22]
fffffff0270b0368: b0fffb08     	adrp	x8, 0xfffffff027011000
fffffff0270b036c: 91163108     	add	x8, x8, #0x58c
fffffff0270b0370: 52801009     	mov	w9, #0x80       ; =128
fffffff0270b0374: a900abe9     	stp	x9, x10, [sp, #0x8]
fffffff0270b0378: f90003e8     	str	x8, [sp]
fffffff0270b037c: b0fffb00     	adrp	x0, 0xfffffff027011000
fffffff0270b0380: 91152800     	add	x0, x0, #0x54a
fffffff0270b0384: 94010c5e     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b0388: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b038c: 912b3908     	add	x8, x8, #0xace
fffffff0270b0390: a90003e8     	stp	x8, x0, [sp]
fffffff0270b0394: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b0398: 91356400     	add	x0, x0, #0xd59
fffffff0270b039c: 94010c58     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b03a0: d0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270b03a4: f940e508     	ldr	x8, [x8, #0x1c8]
fffffff0270b03a8: 90ffff09     	adrp	x9, 0xfffffff027090000
fffffff0270b03ac: f947f929     	ldr	x9, [x9, #0xff0]
fffffff0270b03b0: cb080008     	sub	x8, x0, x8
fffffff0270b03b4: 8b090100     	add	x0, x8, x9
fffffff0270b03b8: 17ffff88     	b	0xfffffff0270b01d8 <__start+0xfe50>
fffffff0270b03bc: 52800029     	mov	w9, #0x1        ; =1
fffffff0270b03c0: d0fffaaa     	adrp	x10, 0xfffffff027006000
fffffff0270b03c4: 9100154a     	add	x10, x10, #0x5
fffffff0270b03c8: 14000004     	b	0xfffffff0270b03d8 <__start+0x10050>
fffffff0270b03cc: 52800029     	mov	w9, #0x1        ; =1
fffffff0270b03d0: b0fffaaa     	adrp	x10, 0xfffffff027005000
fffffff0270b03d4: 913e994a     	add	x10, x10, #0xfa6
fffffff0270b03d8: a900a7e8     	stp	x8, x9, [sp, #0x8]
fffffff0270b03dc: f90003ea     	str	x10, [sp]
fffffff0270b03e0: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b03e4: 913f1400     	add	x0, x0, #0xfc5
fffffff0270b03e8: 94010c45     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b03ec: f9000be8     	str	x8, [sp, #0x10]
fffffff0270b03f0: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b03f4: 912b3908     	add	x8, x8, #0xace
fffffff0270b03f8: 52800089     	mov	w9, #0x4        ; =4
fffffff0270b03fc: a90027e8     	stp	x8, x9, [sp]
fffffff0270b0400: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b0404: 91365000     	add	x0, x0, #0xd94
fffffff0270b0408: 94010c3d     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b040c: f9000be8     	str	x8, [sp, #0x10]
fffffff0270b0410: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b0414: 912b3908     	add	x8, x8, #0xace
fffffff0270b0418: 52800089     	mov	w9, #0x4        ; =4
fffffff0270b041c: a90027e8     	stp	x8, x9, [sp]
fffffff0270b0420: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b0424: 91376c00     	add	x0, x0, #0xddb
fffffff0270b0428: 94010c35     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b042c: d0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270b0430: f940e508     	ldr	x8, [x8, #0x1c8]
fffffff0270b0434: 90ffff09     	adrp	x9, 0xfffffff027090000
fffffff0270b0438: f947f929     	ldr	x9, [x9, #0xff0]
fffffff0270b043c: cb080008     	sub	x8, x0, x8
fffffff0270b0440: 8b090100     	add	x0, x8, x9
fffffff0270b0444: 17ffff06     	b	0xfffffff0270b005c <__start+0xfcd4>
fffffff0270b0448: d0ffff08     	adrp	x8, 0xfffffff027092000
fffffff0270b044c: f940e508     	ldr	x8, [x8, #0x1c8]
fffffff0270b0450: 90ffff09     	adrp	x9, 0xfffffff027090000
fffffff0270b0454: f947f929     	ldr	x9, [x9, #0xff0]
fffffff0270b0458: cb080008     	sub	x8, x0, x8
fffffff0270b045c: 8b090100     	add	x0, x8, x9
fffffff0270b0460: 17ffff1e     	b	0xfffffff0270b00d8 <__start+0xfd50>
fffffff0270b0464: 52800089     	mov	w9, #0x4        ; =4
fffffff0270b0468: b0fffaaa     	adrp	x10, 0xfffffff027005000
fffffff0270b046c: 9111a14a     	add	x10, x10, #0x468
fffffff0270b0470: a90123e9     	stp	x9, x8, [sp, #0x10]
fffffff0270b0474: f90007f3     	str	x19, [sp, #0x8]
fffffff0270b0478: 17ffff88     	b	0xfffffff0270b0298 <__start+0xff10>
fffffff0270b047c: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b0480: 9111a108     	add	x8, x8, #0x468
fffffff0270b0484: a900d7e0     	stp	x0, x21, [sp, #0x8]
fffffff0270b0488: f90003e8     	str	x8, [sp]
fffffff0270b048c: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b0490: 91113400     	add	x0, x0, #0x44d
fffffff0270b0494: 94010c1a     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b0498: 97ffd98b     	bl	0xfffffff0270a6ac4 <__start+0x673c>
fffffff0270b049c: d503237f     	pacibsp
fffffff0270b04a0: d10083ff     	sub	sp, sp, #0x20
fffffff0270b04a4: a9017bfd     	stp	x29, x30, [sp, #0x10]
fffffff0270b04a8: 910043fd     	add	x29, sp, #0x10
fffffff0270b04ac: aa0303e4     	mov	x4, x3
fffffff0270b04b0: 910043a8     	add	x8, x29, #0x10
fffffff0270b04b4: f90007e8     	str	x8, [sp, #0x8]
fffffff0270b04b8: 910043a5     	add	x5, x29, #0x10
fffffff0270b04bc: 52800401     	mov	w1, #0x20       ; =32
fffffff0270b04c0: 52800002     	mov	w2, #0x0        ; =0
fffffff0270b04c4: 52800403     	mov	w3, #0x20       ; =32
fffffff0270b04c8: 97ffd528     	bl	0xfffffff0270a5968 <__start+0x55e0>
fffffff0270b04cc: a9417bfd     	ldp	x29, x30, [sp, #0x10]
fffffff0270b04d0: 910083ff     	add	sp, sp, #0x20
fffffff0270b04d4: d65f0fff     	retab
fffffff0270b04d8: d503237f     	pacibsp
fffffff0270b04dc: d10183ff     	sub	sp, sp, #0x60
fffffff0270b04e0: a9044ff4     	stp	x20, x19, [sp, #0x40]
fffffff0270b04e4: a9057bfd     	stp	x29, x30, [sp, #0x50]
fffffff0270b04e8: 910143fd     	add	x29, sp, #0x50
fffffff0270b04ec: 90ffff08     	adrp	x8, 0xfffffff027090000
fffffff0270b04f0: f9430113     	ldr	x19, [x8, #0x600]
fffffff0270b04f4: b4000553     	cbz	x19, 0xfffffff0270b059c <__start+0x10214>
fffffff0270b04f8: b0fffaa2     	adrp	x2, 0xfffffff027005000
fffffff0270b04fc: 91268842     	add	x2, x2, #0x9a2
fffffff0270b0500: d10063a3     	sub	x3, x29, #0x18
fffffff0270b0504: aa1303e0     	mov	x0, x19
fffffff0270b0508: d2800001     	mov	x1, #0x0        ; =0
fffffff0270b050c: 940000e9     	bl	0xfffffff0270b08b0 <__start+0x10528>
fffffff0270b0510: 3100041f     	cmn	w0, #0x1
fffffff0270b0514: 540003a0     	b.eq	0xfffffff0270b0588 <__start+0x10200>
fffffff0270b0518: f81e03bf     	stur	xzr, [x29, #-0x20]
fffffff0270b051c: b0fffb02     	adrp	x2, 0xfffffff027011000
fffffff0270b0520: 912d3042     	add	x2, x2, #0xb4c
fffffff0270b0524: d10083a3     	sub	x3, x29, #0x20
fffffff0270b0528: aa1303e0     	mov	x0, x19
fffffff0270b052c: d2800001     	mov	x1, #0x0        ; =0
fffffff0270b0530: 940000e0     	bl	0xfffffff0270b08b0 <__start+0x10528>
fffffff0270b0534: 7100041f     	cmp	w0, #0x1
fffffff0270b0538: 540003e1     	b.ne	0xfffffff0270b05b4 <__start+0x1022c>
fffffff0270b053c: f90017ff     	str	xzr, [sp, #0x28]
fffffff0270b0540: b90027ff     	str	wzr, [sp, #0x24]
fffffff0270b0544: f85e03a0     	ldur	x0, [x29, #-0x20]
fffffff0270b0548: a9401664     	ldp	x4, x5, [x19]
fffffff0270b054c: b0fffaa1     	adrp	x1, 0xfffffff027005000
fffffff0270b0550: 91278821     	add	x1, x1, #0x9e2
fffffff0270b0554: 9100a3e2     	add	x2, sp, #0x28
fffffff0270b0558: 910093e3     	add	x3, sp, #0x24
fffffff0270b055c: 9400015b     	bl	0xfffffff0270b0ac8 <__start+0x10740>
fffffff0270b0560: 7100041f     	cmp	w0, #0x1
fffffff0270b0564: 540000e1     	b.ne	0xfffffff0270b0580 <__start+0x101f8>
fffffff0270b0568: b94027e8     	ldr	w8, [sp, #0x24]
fffffff0270b056c: 7100111f     	cmp	w8, #0x4
fffffff0270b0570: 540002e1     	b.ne	0xfffffff0270b05cc <__start+0x10244>
fffffff0270b0574: f94017e8     	ldr	x8, [sp, #0x28]
fffffff0270b0578: b9400108     	ldr	w8, [x8]
fffffff0270b057c: 34000068     	cbz	w8, 0xfffffff0270b0588 <__start+0x10200>
fffffff0270b0580: 52800020     	mov	w0, #0x1        ; =1
fffffff0270b0584: 14000002     	b	0xfffffff0270b058c <__start+0x10204>
fffffff0270b0588: 52800000     	mov	w0, #0x0        ; =0
fffffff0270b058c: a9457bfd     	ldp	x29, x30, [sp, #0x50]
fffffff0270b0590: a9444ff4     	ldp	x20, x19, [sp, #0x40]
fffffff0270b0594: 910183ff     	add	sp, sp, #0x60
fffffff0270b0598: d65f0fff     	retab
fffffff0270b059c: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b05a0: 91264d08     	add	x8, x8, #0x993
fffffff0270b05a4: f90003e8     	str	x8, [sp]
fffffff0270b05a8: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b05ac: 9125d800     	add	x0, x0, #0x976
fffffff0270b05b0: 94010bd3     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b05b4: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b05b8: 91264d08     	add	x8, x8, #0x993
fffffff0270b05bc: f90003e8     	str	x8, [sp]
fffffff0270b05c0: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b05c4: 9126b800     	add	x0, x0, #0x9ae
fffffff0270b05c8: 94010bcd     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b05cc: f9000be8     	str	x8, [sp, #0x10]
fffffff0270b05d0: b0fffaa8     	adrp	x8, 0xfffffff027005000
fffffff0270b05d4: 91264d08     	add	x8, x8, #0x993
fffffff0270b05d8: 52800089     	mov	w9, #0x4        ; =4
fffffff0270b05dc: a90027e8     	stp	x8, x9, [sp]
fffffff0270b05e0: b0fffaa0     	adrp	x0, 0xfffffff027005000
fffffff0270b05e4: 9127b000     	add	x0, x0, #0x9ec
fffffff0270b05e8: 94010bc5     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270b05ec: d503237f     	pacibsp
fffffff0270b05f0: a9bc5ff8     	stp	x24, x23, [sp, #-0x40]!
fffffff0270b05f4: a90157f6     	stp	x22, x21, [sp, #0x10]
fffffff0270b05f8: a9024ff4     	stp	x20, x19, [sp, #0x20]
fffffff0270b05fc: a9037bfd     	stp	x29, x30, [sp, #0x30]
fffffff0270b0600: 9100c3fd     	add	x29, sp, #0x30
fffffff0270b0604: f9400036     	ldr	x22, [x1]
fffffff0270b0608: 910022c8     	add	x8, x22, #0x8
fffffff0270b060c: a940240a     	ldp	x10, x9, [x0]
fffffff0270b0610: 8b0a012b     	add	x11, x9, x10
fffffff0270b0614: eb08015f     	cmp	x10, x8
fffffff0270b0618: fa489160     	ccmp	x11, x8, #0x0, ls
fffffff0270b061c: 54000963     	b.lo	0xfffffff0270b0748 <__start+0x103c0>
fffffff0270b0620: b94002cc     	ldr	w12, [x22]
fffffff0270b0624: 3400086c     	cbz	w12, 0xfffffff0270b0730 <__start+0x103a8>
fffffff0270b0628: aa0203f3     	mov	x19, x2
fffffff0270b062c: aa0103f5     	mov	x21, x1
fffffff0270b0630: aa0003f4     	mov	x20, x0
fffffff0270b0634: 5280000d     	mov	w13, #0x0       ; =0
fffffff0270b0638: f9000028     	str	x8, [x1]
fffffff0270b063c: 90fffaee     	adrp	x14, 0xfffffff02700c000
fffffff0270b0640: 9108c1ce     	add	x14, x14, #0x230
fffffff0270b0644: aa0803e0     	mov	x0, x8
fffffff0270b0648: f0fffb0f     	adrp	x15, 0xfffffff027013000
fffffff0270b064c: 912f39ef     	add	x15, x15, #0xbce
fffffff0270b0650: 14000005     	b	0xfffffff0270b0664 <__start+0x102dc>
fffffff0270b0654: 110005ad     	add	w13, w13, #0x1
fffffff0270b0658: aa1103e0     	mov	x0, x17
fffffff0270b065c: 6b0c01bf     	cmp	w13, w12
fffffff0270b0660: 540004a0     	b.eq	0xfffffff0270b06f4 <__start+0x1036c>
fffffff0270b0664: eb00015f     	cmp	x10, x0
fffffff0270b0668: 54000708     	b.hi	0xfffffff0270b0748 <__start+0x103c0>
fffffff0270b066c: eb00017f     	cmp	x11, x0
fffffff0270b0670: 540006c3     	b.lo	0xfffffff0270b0748 <__start+0x103c0>
fffffff0270b0674: b9402010     	ldr	w16, [x0, #0x20]
fffffff0270b0678: 11000e10     	add	w16, w16, #0x3
fffffff0270b067c: 121e7610     	and	w16, w16, #0xfffffffc
fffffff0270b0680: 91009210     	add	x16, x16, #0x24
fffffff0270b0684: 8b100011     	add	x17, x0, x16
fffffff0270b0688: ca110010     	eor	x16, x0, x17
fffffff0270b068c: f24a261f     	tst	x16, #0xffc0000000000000
fffffff0270b0690: 54000040     	b.eq	0xfffffff0270b0698 <__start+0x10310>
fffffff0270b0694: f2f91451     	movk	x17, #0xc8a2, lsl #48
fffffff0270b0698: f90002b1     	str	x17, [x21]
fffffff0270b069c: aa0003f0     	mov	x16, x0
fffffff0270b06a0: aa0e03e1     	mov	x1, x14
fffffff0270b06a4: 38401602     	ldrb	w2, [x16], #0x1
fffffff0270b06a8: 38401423     	ldrb	w3, [x1], #0x1
fffffff0270b06ac: 6b03005f     	cmp	w2, w3
fffffff0270b06b0: 54fffd21     	b.ne	0xfffffff0270b0654 <__start+0x102cc>
fffffff0270b06b4: 35ffff82     	cbnz	w2, 0xfffffff0270b06a4 <__start+0x1031c>
fffffff0270b06b8: 91009010     	add	x16, x0, #0x24
fffffff0270b06bc: aa0f03e0     	mov	x0, x15
fffffff0270b06c0: 38401601     	ldrb	w1, [x16], #0x1
fffffff0270b06c4: 38401402     	ldrb	w2, [x0], #0x1
fffffff0270b06c8: 6b02003f     	cmp	w1, w2
fffffff0270b06cc: 54fffc41     	b.ne	0xfffffff0270b0654 <__start+0x102cc>
fffffff0270b06d0: 35ffff81     	cbnz	w1, 0xfffffff0270b06c0 <__start+0x10338>
fffffff0270b06d4: f9000276     	str	x22, [x19]
fffffff0270b06d8: f940028a     	ldr	x10, [x20]
fffffff0270b06dc: 8b0a0129     	add	x9, x9, x10
fffffff0270b06e0: eb08015f     	cmp	x10, x8
fffffff0270b06e4: fa489120     	ccmp	x9, x8, #0x0, ls
fffffff0270b06e8: 54000303     	b.lo	0xfffffff0270b0748 <__start+0x103c0>
fffffff0270b06ec: 52800020     	mov	w0, #0x1        ; =1
fffffff0270b06f0: 14000011     	b	0xfffffff0270b0734 <__start+0x103ac>
fffffff0270b06f4: b94006c8     	ldr	w8, [x22, #0x4]
fffffff0270b06f8: 340001c8     	cbz	w8, 0xfffffff0270b0730 <__start+0x103a8>
fffffff0270b06fc: 52800017     	mov	w23, #0x0       ; =0
fffffff0270b0700: aa1403e0     	mov	x0, x20
fffffff0270b0704: aa1503e1     	mov	x1, x21
fffffff0270b0708: aa1303e2     	mov	x2, x19
fffffff0270b070c: 97ffffb8     	bl	0xfffffff0270b05ec <__start+0x10264>
fffffff0270b0710: 7100041f     	cmp	w0, #0x1
fffffff0270b0714: 54000100     	b.eq	0xfffffff0270b0734 <__start+0x103ac>
fffffff0270b0718: 110006f7     	add	w23, w23, #0x1
fffffff0270b071c: b94006c8     	ldr	w8, [x22, #0x4]
fffffff0270b0720: 12800000     	mov	w0, #-0x1       ; =-1
fffffff0270b0724: 6b0802ff     	cmp	w23, w8
fffffff0270b0728: 54fffec3     	b.lo	0xfffffff0270b0700 <__start+0x10378>
fffffff0270b072c: 14000002     	b	0xfffffff0270b0734 <__start+0x103ac>
fffffff0270b0730: 12800000     	mov	w0, #-0x1       ; =-1
fffffff0270b0734: a9437bfd     	ldp	x29, x30, [sp, #0x30]
fffffff0270b0738: a9424ff4     	ldp	x20, x19, [sp, #0x20]
fffffff0270b073c: a94157f6     	ldp	x22, x21, [sp, #0x10]
fffffff0270b0740: a8c45ff8     	ldp	x24, x23, [sp], #0x40
fffffff0270b0744: d65f0fff     	retab
fffffff0270b0748: 94010b79     	bl	0xfffffff0270f352c <__start+0x531a4>
fffffff0270b074c: d503237f     	pacibsp
fffffff0270b0750: a9bb67fa     	stp	x26, x25, [sp, #-0x50]!
fffffff0270b0754: a9015ff8     	stp	x24, x23, [sp, #0x10]
fffffff0270b0758: a90257f6     	stp	x22, x21, [sp, #0x20]
fffffff0270b075c: a9034ff4     	stp	x20, x19, [sp, #0x30]
fffffff0270b0760: a9047bfd     	stp	x29, x30, [sp, #0x40]
fffffff0270b0764: 910103fd     	add	x29, sp, #0x40
fffffff0270b0768: f9400038     	ldr	x24, [x1]
fffffff0270b076c: 9100230b     	add	x11, x24, #0x8
fffffff0270b0770: a9402009     	ldp	x9, x8, [x0]
fffffff0270b0774: 8b09010a     	add	x10, x8, x9
fffffff0270b0778: eb0b013f     	cmp	x9, x11
fffffff0270b077c: fa4b9140     	ccmp	x10, x11, #0x0, ls
fffffff0270b0780: 54000963     	b.lo	0xfffffff0270b08ac <__start+0x10524>
fffffff0270b0784: b940030c     	ldr	w12, [x24]
fffffff0270b0788: 3400084c     	cbz	w12, 0xfffffff0270b0890 <__start+0x10508>
fffffff0270b078c: aa0503f3     	mov	x19, x5
fffffff0270b0790: aa0303f4     	mov	x20, x3
fffffff0270b0794: aa0203f6     	mov	x22, x2
fffffff0270b0798: aa0103f7     	mov	x23, x1
fffffff0270b079c: aa0003f5     	mov	x21, x0
fffffff0270b07a0: 5280000d     	mov	w13, #0x0       ; =0
fffffff0270b07a4: f900002b     	str	x11, [x1]
fffffff0270b07a8: d0fffaae     	adrp	x14, 0xfffffff027006000
fffffff0270b07ac: 911565ce     	add	x14, x14, #0x559
fffffff0270b07b0: 14000005     	b	0xfffffff0270b07c4 <__start+0x1043c>
fffffff0270b07b4: 110005ad     	add	w13, w13, #0x1
fffffff0270b07b8: aa0f03eb     	mov	x11, x15
fffffff0270b07bc: 6b0c01bf     	cmp	w13, w12
fffffff0270b07c0: 54000480     	b.eq	0xfffffff0270b0850 <__start+0x104c8>
fffffff0270b07c4: eb0b013f     	cmp	x9, x11
fffffff0270b07c8: 54000728     	b.hi	0xfffffff0270b08ac <__start+0x10524>
fffffff0270b07cc: eb0b015f     	cmp	x10, x11
fffffff0270b07d0: 540006e3     	b.lo	0xfffffff0270b08ac <__start+0x10524>
fffffff0270b07d4: b940216f     	ldr	w15, [x11, #0x20]
fffffff0270b07d8: 11000def     	add	w15, w15, #0x3
fffffff0270b07dc: 121e75ef     	and	w15, w15, #0xfffffffc
fffffff0270b07e0: 910091f0     	add	x16, x15, #0x24
fffffff0270b07e4: 8b10016f     	add	x15, x11, x16
fffffff0270b07e8: ca0f0170     	eor	x16, x11, x15
fffffff0270b07ec: f24a261f     	tst	x16, #0xffc0000000000000
fffffff0270b07f0: 54000040     	b.eq	0xfffffff0270b07f8 <__start+0x10470>
fffffff0270b07f4: f2f9144f     	movk	x15, #0xc8a2, lsl #48
fffffff0270b07f8: f90002ef     	str	x15, [x23]
fffffff0270b07fc: aa0b03f0     	mov	x16, x11
