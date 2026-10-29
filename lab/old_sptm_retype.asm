
sptm-27.0.1/24A446__iPhone14,6/Firmware/sptm.t8110.release:	file format mach-o arm64

Disassembly of section __TEXT_EXEC,__text:

fffffff0270a0388 <__start>:
fffffff0270e8d9c: d503237f     	pacibsp
fffffff0270e8da0: d102c3ff     	sub	sp, sp, #0xb0
fffffff0270e8da4: a9056ffc     	stp	x28, x27, [sp, #0x50]
fffffff0270e8da8: a90667fa     	stp	x26, x25, [sp, #0x60]
fffffff0270e8dac: a9075ff8     	stp	x24, x23, [sp, #0x70]
fffffff0270e8db0: a90857f6     	stp	x22, x21, [sp, #0x80]
fffffff0270e8db4: a9094ff4     	stp	x20, x19, [sp, #0x90]
fffffff0270e8db8: a90a7bfd     	stp	x29, x30, [sp, #0xa0]
fffffff0270e8dbc: 910283fd     	add	x29, sp, #0xa0
fffffff0270e8dc0: aa0003f3     	mov	x19, x0
fffffff0270e8dc4: d0fffd58     	adrp	x24, 0xfffffff027092000
fffffff0270e8dc8: f940e709     	ldr	x9, [x24, #0x1c8]
fffffff0270e8dcc: d0fffd48     	adrp	x8, 0xfffffff027092000
fffffff0270e8dd0: f940e90a     	ldr	x10, [x8, #0x1d0]
fffffff0270e8dd4: 9240366b     	and	x11, x19, #0x3fff
fffffff0270e8dd8: f100017f     	cmp	x11, #0x0
fffffff0270e8ddc: fa490260     	ccmp	x19, x9, #0x0, eq
fffffff0270e8de0: fa4a2262     	ccmp	x19, x10, #0x2, hs
fffffff0270e8de4: 54002522     	b.hs	0xfffffff0270e9288 <__start+0x48f00>
fffffff0270e8de8: aa0103f7     	mov	x23, x1
fffffff0270e8dec: 12001ee9     	and	w9, w23, #0xff
fffffff0270e8df0: 7101113f     	cmp	w9, #0x44
fffffff0270e8df4: 54002722     	b.hs	0xfffffff0270e92d8 <__start+0x48f50>
fffffff0270e8df8: aa0203f6     	mov	x22, x2
fffffff0270e8dfc: 12001ec9     	and	w9, w22, #0xff
fffffff0270e8e00: 7101113f     	cmp	w9, #0x44
fffffff0270e8e04: 540026e2     	b.hs	0xfffffff0270e92e0 <__start+0x48f58>
fffffff0270e8e08: aa0303f5     	mov	x21, x3
fffffff0270e8e0c: d53efb29     	mrs	x9, S3_6_C15_C11_1
fffffff0270e8e10: f94b212a     	ldr	x10, [x9, #0x1640]
fffffff0270e8e14: 9100054a     	add	x10, x10, #0x1
fffffff0270e8e18: f90b212a     	str	x10, [x9, #0x1640]
fffffff0270e8e1c: f940e709     	ldr	x9, [x24, #0x1c8]
fffffff0270e8e20: eb090269     	subs	x9, x19, x9
fffffff0270e8e24: 54000123     	b.lo	0xfffffff0270e8e48 <__start+0x48ac0>
fffffff0270e8e28: f940e908     	ldr	x8, [x8, #0x1d0]
fffffff0270e8e2c: eb08027f     	cmp	x19, x8
fffffff0270e8e30: 540000c2     	b.hs	0xfffffff0270e8e48 <__start+0x48ac0>
fffffff0270e8e34: d34efd28     	lsr	x8, x9, #14
fffffff0270e8e38: b0fffd49     	adrp	x9, 0xfffffff027091000
fffffff0270e8e3c: f9427929     	ldr	x9, [x9, #0x4f0]
fffffff0270e8e40: 8b285134     	add	x20, x9, w8, uxtw #4
fffffff0270e8e44: 14000007     	b	0xfffffff0270e8e60 <__start+0x48ad8>
fffffff0270e8e48: aa1303e0     	mov	x0, x19
fffffff0270e8e4c: 97ffd68e     	bl	0xfffffff0270de884 <__start+0x3e4fc>
fffffff0270e8e50: b00000a8     	adrp	x8, 0xfffffff0270fd000
fffffff0270e8e54: 913b0108     	add	x8, x8, #0xec0
fffffff0270e8e58: f100001f     	cmp	x0, #0x0
fffffff0270e8e5c: 9a800114     	csel	x20, x8, x0, eq
fffffff0270e8e60: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e8e64: 52800029     	mov	w9, #0x1        ; =1
fffffff0270e8e68: 48e87e89     	casah	w8, w9, [x20]
fffffff0270e8e6c: 39400a89     	ldrb	w9, [x20, #0x2]
fffffff0270e8e70: 7100011f     	cmp	w8, #0x0
fffffff0270e8e74: 540025c1     	b.ne	0xfffffff0270e932c <__start+0x48fa4>
fffffff0270e8e78: 8b090d28     	add	x8, x9, x9, lsl #3
fffffff0270e8e7c: d0fffd5b     	adrp	x27, 0xfffffff027092000
fffffff0270e8e80: 9108037b     	add	x27, x27, #0x200
fffffff0270e8e84: 8b08137c     	add	x28, x27, x8, lsl #4
fffffff0270e8e88: 72001eff     	tst	w23, #0xff
fffffff0270e8e8c: 540000e0     	b.eq	0xfffffff0270e8ea8 <__start+0x48b20>
fffffff0270e8e90: d53efb28     	mrs	x8, S3_6_C15_C11_1
fffffff0270e8e94: 396c0108     	ldrb	w8, [x8, #0xb00]
fffffff0270e8e98: 3940038a     	ldrb	w10, [x28]
fffffff0270e8e9c: 39400a89     	ldrb	w9, [x20, #0x2]
fffffff0270e8ea0: 6b0a011f     	cmp	w8, w10
fffffff0270e8ea4: 54002d61     	b.ne	0xfffffff0270e9450 <__start+0x490c8>
fffffff0270e8ea8: aa1603e8     	mov	x8, x22
fffffff0270e8eac: 92401d1a     	and	x26, x8, #0xff
fffffff0270e8eb0: d00000d9     	adrp	x25, 0xfffffff027102000
fffffff0270e8eb4: 91010339     	add	x25, x25, #0x40
fffffff0270e8eb8: 71002d3f     	cmp	w9, #0xb
fffffff0270e8ebc: 54000181     	b.ne	0xfffffff0270e8eec <__start+0x48b64>
fffffff0270e8ec0: f8bfc329     	ldapr	x9, [x25]
fffffff0270e8ec4: d356592a     	ubfx	x10, x9, #22, #1
fffffff0270e8ec8: 39400a88     	ldrb	w8, [x20, #0x2]
fffffff0270e8ecc: 72001eeb     	ands	w11, w23, #0xff
fffffff0270e8ed0: 1a9f054a     	csinc	w10, w10, wzr, eq
fffffff0270e8ed4: 6b0b011f     	cmp	w8, w11
fffffff0270e8ed8: 54000040     	b.eq	0xfffffff0270e8ee0 <__start+0x48b58>
fffffff0270e8edc: 3700314a     	tbnz	w10, #0x0, 0xfffffff0270e9504 <__start+0x4917c>
fffffff0270e8ee0: 36b027a9     	tbz	w9, #0x16, 0xfffffff0270e93d4 <__start+0x4904c>
fffffff0270e8ee4: aa1c03ea     	mov	x10, x28
fffffff0270e8ee8: 14000005     	b	0xfffffff0270e8efc <__start+0x48b74>
fffffff0270e8eec: 6b37013f     	cmp	w9, w23, uxtb
fffffff0270e8ef0: aa1703e8     	mov	x8, x23
fffffff0270e8ef4: aa1c03ea     	mov	x10, x28
fffffff0270e8ef8: 54003081     	b.ne	0xfffffff0270e9508 <__start+0x49180>
fffffff0270e8efc: a944254a     	ldp	x10, x9, [x10, #0x40]
fffffff0270e8f00: 92401ecb     	and	x11, x22, #0xff
fffffff0270e8f04: 9ad6254a     	lsr	x10, x10, x22
fffffff0270e8f08: 2a3603ec     	mvn	w12, w22
fffffff0270e8f0c: d37ff92d     	lsl	x13, x9, #1
fffffff0270e8f10: 9acc21ac     	lsl	x12, x13, x12
fffffff0270e8f14: aa0a018a     	orr	x10, x12, x10
fffffff0270e8f18: 9ad62529     	lsr	x9, x9, x22
fffffff0270e8f1c: f27a017f     	tst	x11, #0x40
fffffff0270e8f20: 9a8a1129     	csel	x9, x9, x10, ne
fffffff0270e8f24: 360022c9     	tbz	w9, #0x0, 0xfffffff0270e937c <__start+0x48ff4>
fffffff0270e8f28: 92401d09     	and	x9, x8, #0xff
fffffff0270e8f2c: 8b280d2a     	add	x10, x9, w8, uxtb #3
fffffff0270e8f30: 8b0a136a     	add	x10, x27, x10, lsl #4
fffffff0270e8f34: 3940054a     	ldrb	w10, [x10, #0x1]
fffffff0270e8f38: 7100195f     	cmp	w10, #0x6
fffffff0270e8f3c: 54000060     	b.eq	0xfffffff0270e8f48 <__start+0x48bc0>
fffffff0270e8f40: 7940028a     	ldrh	w10, [x20]
fffffff0270e8f44: 34002c4a     	cbz	w10, 0xfffffff0270e94cc <__start+0x49144>
fffffff0270e8f48: 8b090d2a     	add	x10, x9, x9, lsl #3
fffffff0270e8f4c: 8b0a136a     	add	x10, x27, x10, lsl #4
fffffff0270e8f50: 3940c54a     	ldrb	w10, [x10, #0x31]
fffffff0270e8f54: 371000ca     	tbnz	w10, #0x2, 0xfffffff0270e8f6c <__start+0x48be4>
fffffff0270e8f58: 39400e8b     	ldrb	w11, [x20, #0x3]
fffffff0270e8f5c: 5301056b     	ubfx	w11, w11, #1, #1
fffffff0270e8f60: 7200055f     	tst	w10, #0x3
fffffff0270e8f64: 540000a1     	b.ne	0xfffffff0270e8f78 <__start+0x48bf0>
fffffff0270e8f68: 14000005     	b	0xfffffff0270e8f7c <__start+0x48bf4>
fffffff0270e8f6c: 5280002b     	mov	w11, #0x1       ; =1
fffffff0270e8f70: 7200055f     	tst	w10, #0x3
fffffff0270e8f74: 54000040     	b.eq	0xfffffff0270e8f7c <__start+0x48bf4>
fffffff0270e8f78: 3500234b     	cbnz	w11, 0xfffffff0270e93e0 <__start+0x49058>
fffffff0270e8f7c: f9403b88     	ldr	x8, [x28, #0x70]
fffffff0270e8f80: 12001ec1     	and	w1, w22, #0xff
fffffff0270e8f84: aa1403e0     	mov	x0, x20
fffffff0270e8f88: d29aa0f1     	mov	x17, #0xd507    ; =54535
fffffff0270e8f8c: d73f0911     	blraa	x8, x17
fffffff0270e8f90: d0fffd48     	adrp	x8, 0xfffffff027092000
fffffff0270e8f94: f940dd09     	ldr	x9, [x8, #0x1b8]
fffffff0270e8f98: b4000289     	cbz	x9, 0xfffffff0270e8fe8 <__start+0x48c60>
fffffff0270e8f9c: 3942012a     	ldrb	w10, [x9, #0x80]
fffffff0270e8fa0: 3600024a     	tbz	w10, #0x0, 0xfffffff0270e8fe8 <__start+0x48c60>
fffffff0270e8fa4: 92401eea     	and	x10, x23, #0xff
fffffff0270e8fa8: 8b370d4a     	add	x10, x10, w23, uxtb #3
fffffff0270e8fac: 8b0a136a     	add	x10, x27, x10, lsl #4
fffffff0270e8fb0: 3940054a     	ldrb	w10, [x10, #0x1]
fffffff0270e8fb4: 71000d5f     	cmp	w10, #0x3
fffffff0270e8fb8: 54000181     	b.ne	0xfffffff0270e8fe8 <__start+0x48c60>
fffffff0270e8fbc: 7940028a     	ldrh	w10, [x20]
fffffff0270e8fc0: 36002d2a     	tbz	w10, #0x0, 0xfffffff0270e9564 <__start+0x491dc>
fffffff0270e8fc4: 39400a8a     	ldrb	w10, [x20, #0x2]
fffffff0270e8fc8: 8b0a0d4a     	add	x10, x10, x10, lsl #3
fffffff0270e8fcc: 8b0a136a     	add	x10, x27, x10, lsl #4
fffffff0270e8fd0: 3940054a     	ldrb	w10, [x10, #0x1]
fffffff0270e8fd4: 71000d5f     	cmp	w10, #0x3
fffffff0270e8fd8: 54002d21     	b.ne	0xfffffff0270e957c <__start+0x491f4>
fffffff0270e8fdc: 79400e8b     	ldrh	w11, [x20, #0x6]
fffffff0270e8fe0: 7212056c     	ands	w12, w11, #0xc000
fffffff0270e8fe4: 54002d81     	b.ne	0xfffffff0270e9594 <__start+0x4920c>
fffffff0270e8fe8: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e8fec: 37200068     	tbnz	w8, #0x4, 0xfffffff0270e8ff8 <__start+0x48c70>
fffffff0270e8ff0: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e8ff4: 14000002     	b	0xfffffff0270e8ffc <__start+0x48c74>
fffffff0270e8ff8: 39401288     	ldrb	w8, [x20, #0x4]
fffffff0270e8ffc: 39001288     	strb	w8, [x20, #0x4]
fffffff0270e9000: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e9004: 37280068     	tbnz	w8, #0x5, 0xfffffff0270e9010 <__start+0x48c88>
fffffff0270e9008: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e900c: 14000002     	b	0xfffffff0270e9014 <__start+0x48c8c>
fffffff0270e9010: 39401688     	ldrb	w8, [x20, #0x5]
fffffff0270e9014: 39001688     	strb	w8, [x20, #0x5]
fffffff0270e9018: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e901c: 37300068     	tbnz	w8, #0x6, 0xfffffff0270e9028 <__start+0x48ca0>
fffffff0270e9020: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e9024: 14000002     	b	0xfffffff0270e902c <__start+0x48ca4>
fffffff0270e9028: 39401a88     	ldrb	w8, [x20, #0x6]
fffffff0270e902c: 39001a88     	strb	w8, [x20, #0x6]
fffffff0270e9030: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e9034: 37380068     	tbnz	w8, #0x7, 0xfffffff0270e9040 <__start+0x48cb8>
fffffff0270e9038: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e903c: 14000002     	b	0xfffffff0270e9044 <__start+0x48cbc>
fffffff0270e9040: 39401e88     	ldrb	w8, [x20, #0x7]
fffffff0270e9044: 39001e88     	strb	w8, [x20, #0x7]
fffffff0270e9048: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e904c: 37400068     	tbnz	w8, #0x8, 0xfffffff0270e9058 <__start+0x48cd0>
fffffff0270e9050: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e9054: 14000002     	b	0xfffffff0270e905c <__start+0x48cd4>
fffffff0270e9058: 39402288     	ldrb	w8, [x20, #0x8]
fffffff0270e905c: 39002288     	strb	w8, [x20, #0x8]
fffffff0270e9060: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e9064: 37480068     	tbnz	w8, #0x9, 0xfffffff0270e9070 <__start+0x48ce8>
fffffff0270e9068: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e906c: 14000002     	b	0xfffffff0270e9074 <__start+0x48cec>
fffffff0270e9070: 39402688     	ldrb	w8, [x20, #0x9]
fffffff0270e9074: 39002688     	strb	w8, [x20, #0x9]
fffffff0270e9078: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e907c: 37500068     	tbnz	w8, #0xa, 0xfffffff0270e9088 <__start+0x48d00>
fffffff0270e9080: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e9084: 14000002     	b	0xfffffff0270e908c <__start+0x48d04>
fffffff0270e9088: 39402a88     	ldrb	w8, [x20, #0xa]
fffffff0270e908c: 39002a88     	strb	w8, [x20, #0xa]
fffffff0270e9090: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e9094: 37580068     	tbnz	w8, #0xb, 0xfffffff0270e90a0 <__start+0x48d18>
fffffff0270e9098: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e909c: 14000002     	b	0xfffffff0270e90a4 <__start+0x48d1c>
fffffff0270e90a0: 39402e88     	ldrb	w8, [x20, #0xb]
fffffff0270e90a4: 39002e88     	strb	w8, [x20, #0xb]
fffffff0270e90a8: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e90ac: 37600068     	tbnz	w8, #0xc, 0xfffffff0270e90b8 <__start+0x48d30>
fffffff0270e90b0: 52800009     	mov	w9, #0x0        ; =0
fffffff0270e90b4: 14000002     	b	0xfffffff0270e90bc <__start+0x48d34>
fffffff0270e90b8: 39403289     	ldrb	w9, [x20, #0xc]
fffffff0270e90bc: 8b360f48     	add	x8, x26, w22, uxtb #3
fffffff0270e90c0: 39003289     	strb	w9, [x20, #0xc]
fffffff0270e90c4: 7940c389     	ldrh	w9, [x28, #0x60]
fffffff0270e90c8: 37680069     	tbnz	w9, #0xd, 0xfffffff0270e90d4 <__start+0x48d4c>
fffffff0270e90cc: 52800009     	mov	w9, #0x0        ; =0
fffffff0270e90d0: 14000002     	b	0xfffffff0270e90d8 <__start+0x48d50>
fffffff0270e90d4: 39403689     	ldrb	w9, [x20, #0xd]
fffffff0270e90d8: 8b081377     	add	x23, x27, x8, lsl #4
fffffff0270e90dc: 39003689     	strb	w9, [x20, #0xd]
fffffff0270e90e0: 7940c388     	ldrh	w8, [x28, #0x60]
fffffff0270e90e4: 37700068     	tbnz	w8, #0xe, 0xfffffff0270e90f0 <__start+0x48d68>
fffffff0270e90e8: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e90ec: 14000002     	b	0xfffffff0270e90f4 <__start+0x48d6c>
fffffff0270e90f0: 39403a88     	ldrb	w8, [x20, #0xe]
fffffff0270e90f4: 39003a88     	strb	w8, [x20, #0xe]
fffffff0270e90f8: 79c0c388     	ldrsh	w8, [x28, #0x60]
fffffff0270e90fc: 37f80068     	tbnz	w8, #0x1f, 0xfffffff0270e9108 <__start+0x48d80>
fffffff0270e9100: 52800008     	mov	w8, #0x0        ; =0
fffffff0270e9104: 14000002     	b	0xfffffff0270e910c <__start+0x48d84>
fffffff0270e9108: 39403e88     	ldrb	w8, [x20, #0xf]
fffffff0270e910c: 39003e88     	strb	w8, [x20, #0xf]
fffffff0270e9110: f94036e8     	ldr	x8, [x23, #0x68]
fffffff0270e9114: 79009fff     	strh	wzr, [sp, #0x4e]
fffffff0270e9118: 12001ec1     	and	w1, w22, #0xff
fffffff0270e911c: 91013be3     	add	x3, sp, #0x4e
fffffff0270e9120: aa1403e0     	mov	x0, x20
fffffff0270e9124: aa1503e2     	mov	x2, x21
fffffff0270e9128: d29d0671     	mov	x17, #0xe833    ; =59443
fffffff0270e912c: d73f0911     	blraa	x8, x17
fffffff0270e9130: 39000a96     	strb	w22, [x20, #0x2]
fffffff0270e9134: 39413fe8     	ldrb	w8, [sp, #0x4f]
fffffff0270e9138: 39401ae1     	ldrb	w1, [x23, #0x6]
fffffff0270e913c: 39413be2     	ldrb	w2, [sp, #0x4e]
fffffff0270e9140: 52800063     	mov	w3, #0x3        ; =3
fffffff0270e9144: 331a0103     	bfi	w3, w8, #6, #1
fffffff0270e9148: aa1303e0     	mov	x0, x19
fffffff0270e914c: 97ffa1f6     	bl	0xfffffff0270d1924 <__start+0x3159c>
fffffff0270e9150: 8b1a0f48     	add	x8, x26, x26, lsl #3
fffffff0270e9154: 8b081368     	add	x8, x27, x8, lsl #4
fffffff0270e9158: 79400908     	ldrh	w8, [x8, #0x4]
fffffff0270e915c: 900000b6     	adrp	x22, 0xfffffff0270fd000
fffffff0270e9160: 900000b5     	adrp	x21, 0xfffffff0270fd000
fffffff0270e9164: 912802b5     	add	x21, x21, #0xa00
fffffff0270e9168: 7203c11f     	tst	w8, #0x20202020
fffffff0270e916c: 540003c0     	b.eq	0xfffffff0270e91e4 <__start+0x48e5c>
fffffff0270e9170: f8bfc328     	ldapr	x8, [x25]
fffffff0270e9174: 36401a08     	tbz	w8, #0x8, 0xfffffff0270e94b4 <__start+0x4912c>
fffffff0270e9178: b949fac8     	ldr	w8, [x22, #0x9f8]
fffffff0270e917c: 340002c8     	cbz	w8, 0xfffffff0270e91d4 <__start+0x48e4c>
fffffff0270e9180: d2800009     	mov	x9, #0x0        ; =0
fffffff0270e9184: 14000004     	b	0xfffffff0270e9194 <__start+0x48e0c>
fffffff0270e9188: 91000529     	add	x9, x9, #0x1
fffffff0270e918c: f1000508     	subs	x8, x8, #0x1
fffffff0270e9190: 54000220     	b.eq	0xfffffff0270e91d4 <__start+0x48e4c>
fffffff0270e9194: 8b09052b     	add	x11, x9, x9, lsl #1
fffffff0270e9198: 8b0b0eaa     	add	x10, x21, x11, lsl #3
fffffff0270e919c: ca0a02b0     	eor	x16, x21, x10
fffffff0270e91a0: f24a261f     	tst	x16, #0xffc0000000000000
fffffff0270e91a4: 54000040     	b.eq	0xfffffff0270e91ac <__start+0x48e24>
fffffff0270e91a8: f2f9144a     	movk	x10, #0xc8a2, lsl #48
fffffff0270e91ac: f940014c     	ldr	x12, [x10]
fffffff0270e91b0: eb0c026b     	subs	x11, x19, x12
fffffff0270e91b4: 54fffea3     	b.lo	0xfffffff0270e9188 <__start+0x48e00>
fffffff0270e91b8: b940114d     	ldr	w13, [x10, #0x10]
fffffff0270e91bc: 8b0d398c     	add	x12, x12, x13, lsl #14
fffffff0270e91c0: eb0c027f     	cmp	x19, x12
fffffff0270e91c4: 54fffe22     	b.hs	0xfffffff0270e9188 <__start+0x48e00>
fffffff0270e91c8: f9400548     	ldr	x8, [x10, #0x8]
fffffff0270e91cc: 8b080160     	add	x0, x11, x8
fffffff0270e91d0: 14000003     	b	0xfffffff0270e91dc <__start+0x48e54>
fffffff0270e91d4: aa1303e0     	mov	x0, x19
fffffff0270e91d8: 97ffd681     	bl	0xfffffff0270debdc <__start+0x3e854>
fffffff0270e91dc: 52880001     	mov	w1, #0x4000     ; =16384
fffffff0270e91e0: 97feebc2     	bl	0xfffffff0270a40e8 <__start+0x3d60>
fffffff0270e91e4: f8bfc328     	ldapr	x8, [x25]
fffffff0270e91e8: 36401288     	tbz	w8, #0x8, 0xfffffff0270e9438 <__start+0x490b0>
fffffff0270e91ec: b949fac8     	ldr	w8, [x22, #0x9f8]
fffffff0270e91f0: 340002c8     	cbz	w8, 0xfffffff0270e9248 <__start+0x48ec0>
fffffff0270e91f4: d2800009     	mov	x9, #0x0        ; =0
fffffff0270e91f8: 14000004     	b	0xfffffff0270e9208 <__start+0x48e80>
fffffff0270e91fc: 91000529     	add	x9, x9, #0x1
fffffff0270e9200: f1000508     	subs	x8, x8, #0x1
fffffff0270e9204: 54000220     	b.eq	0xfffffff0270e9248 <__start+0x48ec0>
fffffff0270e9208: 8b09052b     	add	x11, x9, x9, lsl #1
fffffff0270e920c: 8b0b0eaa     	add	x10, x21, x11, lsl #3
fffffff0270e9210: ca0a02b0     	eor	x16, x21, x10
fffffff0270e9214: f24a261f     	tst	x16, #0xffc0000000000000
fffffff0270e9218: 54000040     	b.eq	0xfffffff0270e9220 <__start+0x48e98>
fffffff0270e921c: f2f9144a     	movk	x10, #0xc8a2, lsl #48
fffffff0270e9220: f940014c     	ldr	x12, [x10]
fffffff0270e9224: eb0c026b     	subs	x11, x19, x12
fffffff0270e9228: 54fffea3     	b.lo	0xfffffff0270e91fc <__start+0x48e74>
fffffff0270e922c: b940114d     	ldr	w13, [x10, #0x10]
fffffff0270e9230: 8b0d398c     	add	x12, x12, x13, lsl #14
fffffff0270e9234: eb0c027f     	cmp	x19, x12
fffffff0270e9238: 54fffe22     	b.hs	0xfffffff0270e91fc <__start+0x48e74>
fffffff0270e923c: f9400548     	ldr	x8, [x10, #0x8]
fffffff0270e9240: 8b080161     	add	x1, x11, x8
fffffff0270e9244: 14000004     	b	0xfffffff0270e9254 <__start+0x48ecc>
fffffff0270e9248: aa1303e0     	mov	x0, x19
fffffff0270e924c: 97ffd664     	bl	0xfffffff0270debdc <__start+0x3e854>
fffffff0270e9250: aa0003e1     	mov	x1, x0
fffffff0270e9254: f9401ee8     	ldr	x8, [x23, #0x38]
fffffff0270e9258: aa1403e0     	mov	x0, x20
fffffff0270e925c: d29aa0f1     	mov	x17, #0xd507    ; =54535
fffffff0270e9260: d73f0911     	blraa	x8, x17
fffffff0270e9264: 489ffe9f     	stlrh	wzr, [x20]
fffffff0270e9268: a94a7bfd     	ldp	x29, x30, [sp, #0xa0]
fffffff0270e926c: a9494ff4     	ldp	x20, x19, [sp, #0x90]
fffffff0270e9270: a94857f6     	ldp	x22, x21, [sp, #0x80]
fffffff0270e9274: a9475ff8     	ldp	x24, x23, [sp, #0x70]
fffffff0270e9278: a94667fa     	ldp	x26, x25, [sp, #0x60]
fffffff0270e927c: a9456ffc     	ldp	x28, x27, [sp, #0x50]
fffffff0270e9280: 9102c3ff     	add	sp, sp, #0xb0
fffffff0270e9284: d65f0fff     	retab
fffffff0270e9288: f90023ea     	str	x10, [sp, #0x40]
fffffff0270e928c: f0fff968     	adrp	x8, 0xfffffff027018000
fffffff0270e9290: 9121b108     	add	x8, x8, #0x86c
fffffff0270e9294: f0fff96a     	adrp	x10, 0xfffffff027018000
fffffff0270e9298: 9121714a     	add	x10, x10, #0x85c
fffffff0270e929c: a90323e9     	stp	x9, x8, [sp, #0x30]
fffffff0270e92a0: a9022bf3     	stp	x19, x10, [sp, #0x20]
fffffff0270e92a4: f0fff968     	adrp	x8, 0xfffffff027018000
fffffff0270e92a8: 91215908     	add	x8, x8, #0x856
fffffff0270e92ac: 52800fe9     	mov	w9, #0x7f       ; =127
fffffff0270e92b0: f0fff96a     	adrp	x10, 0xfffffff027018000
fffffff0270e92b4: 9121114a     	add	x10, x10, #0x844
fffffff0270e92b8: a90123e9     	stp	x9, x8, [sp, #0x10]
fffffff0270e92bc: f0fff968     	adrp	x8, 0xfffffff027018000
fffffff0270e92c0: 9120b908     	add	x8, x8, #0x82e
fffffff0270e92c4: d0fff962     	adrp	x2, 0xfffffff027017000
fffffff0270e92c8: 911a2842     	add	x2, x2, #0x68a
fffffff0270e92cc: a9002be8     	stp	x8, x10, [sp]
fffffff0270e92d0: 528000c0     	mov	w0, #0x6        ; =6
fffffff0270e92d4: 9400289a     	bl	0xfffffff0270f353c <__start+0x531b4>
fffffff0270e92d8: 92401ee8     	and	x8, x23, #0xff
fffffff0270e92dc: 14000002     	b	0xfffffff0270e92e4 <__start+0x48f5c>
fffffff0270e92e0: 92401ec8     	and	x8, x22, #0xff
fffffff0270e92e4: 52800889     	mov	w9, #0x44       ; =68
fffffff0270e92e8: f0fff96a     	adrp	x10, 0xfffffff027018000
fffffff0270e92ec: 9122694a     	add	x10, x10, #0x89a
fffffff0270e92f0: a902a7ea     	stp	x10, x9, [sp, #0x28]
fffffff0270e92f4: f0fff969     	adrp	x9, 0xfffffff027018000
fffffff0270e92f8: 91223d29     	add	x9, x9, #0x88f
fffffff0270e92fc: 5280158b     	mov	w11, #0xac      ; =172
fffffff0270e9300: a90127eb     	stp	x11, x9, [sp, #0x10]
fffffff0270e9304: f0fff969     	adrp	x9, 0xfffffff027018000
fffffff0270e9308: 91211129     	add	x9, x9, #0x844
fffffff0270e930c: f0fff96b     	adrp	x11, 0xfffffff027018000
fffffff0270e9310: 9121ed6b     	add	x11, x11, #0x87b
fffffff0270e9314: a90027eb     	stp	x11, x9, [sp]
fffffff0270e9318: d0fff962     	adrp	x2, 0xfffffff027017000
fffffff0270e931c: 91338842     	add	x2, x2, #0xce2
fffffff0270e9320: f90013e8     	str	x8, [sp, #0x20]
fffffff0270e9324: 52800120     	mov	w0, #0x9        ; =9
fffffff0270e9328: 94002885     	bl	0xfffffff0270f353c <__start+0x531b4>
fffffff0270e932c: b0fff9aa     	adrp	x10, 0xfffffff02701e000
fffffff0270e9330: 911a614a     	add	x10, x10, #0x698
fffffff0270e9334: 71010d3f     	cmp	w9, #0x43
fffffff0270e9338: 54001d28     	b.hi	0xfffffff0270e96dc <__start+0x49354>
fffffff0270e933c: f8697948     	ldr	x8, [x10, x9, lsl #3]
fffffff0270e9340: 92401ec9     	and	x9, x22, #0xff
fffffff0270e9344: f8697949     	ldr	x9, [x10, x9, lsl #3]
fffffff0270e9348: a902d7e9     	stp	x9, x21, [sp, #0x28]
fffffff0270e934c: 52800aaa     	mov	w10, #0x55      ; =85
fffffff0270e9350: a90153ea     	stp	x10, x20, [sp, #0x10]
fffffff0270e9354: d0fff96a     	adrp	x10, 0xfffffff027017000
fffffff0270e9358: 9113454a     	add	x10, x10, #0x4d1
fffffff0270e935c: d0fff96b     	adrp	x11, 0xfffffff027017000
fffffff0270e9360: 9113156b     	add	x11, x11, #0x4c5
fffffff0270e9364: a9002beb     	stp	x11, x10, [sp]
fffffff0270e9368: d0fff962     	adrp	x2, 0xfffffff027017000
fffffff0270e936c: 9111f442     	add	x2, x2, #0x47d
fffffff0270e9370: f90013e8     	str	x8, [sp, #0x20]
fffffff0270e9374: 52800840     	mov	w0, #0x42       ; =66
fffffff0270e9378: 94002871     	bl	0xfffffff0270f353c <__start+0x531b4>
fffffff0270e937c: 12001d09     	and	w9, w8, #0xff
fffffff0270e9380: 71010d3f     	cmp	w9, #0x43
fffffff0270e9384: 54001b28     	b.hi	0xfffffff0270e96e8 <__start+0x49360>
fffffff0270e9388: 92401d08     	and	x8, x8, #0xff
fffffff0270e938c: b0fff9a9     	adrp	x9, 0xfffffff02701e000
fffffff0270e9390: 911a6129     	add	x9, x9, #0x698
fffffff0270e9394: f8687928     	ldr	x8, [x9, x8, lsl #3]
fffffff0270e9398: b0fff9a9     	adrp	x9, 0xfffffff02701e000
fffffff0270e939c: 911a6129     	add	x9, x9, #0x698
fffffff0270e93a0: f87a7929     	ldr	x9, [x9, x26, lsl #3]
fffffff0270e93a4: a90227e8     	stp	x8, x9, [sp, #0x20]
fffffff0270e93a8: 52801188     	mov	w8, #0x8c       ; =140
fffffff0270e93ac: a9014fe8     	stp	x8, x19, [sp, #0x10]
fffffff0270e93b0: d0fff968     	adrp	x8, 0xfffffff027017000
fffffff0270e93b4: 91134508     	add	x8, x8, #0x4d1
fffffff0270e93b8: d0fff969     	adrp	x9, 0xfffffff027017000
fffffff0270e93bc: 91131529     	add	x9, x9, #0x4c5
fffffff0270e93c0: a90023e9     	stp	x9, x8, [sp]
fffffff0270e93c4: d0fff962     	adrp	x2, 0xfffffff027017000
fffffff0270e93c8: 9115f442     	add	x2, x2, #0x57d
fffffff0270e93cc: 52800320     	mov	w0, #0x19       ; =25
fffffff0270e93d0: 9400285b     	bl	0xfffffff0270f353c <__start+0x531b4>
fffffff0270e93d4: b0fffd4a     	adrp	x10, 0xfffffff027092000
fffffff0270e93d8: 9108014a     	add	x10, x10, #0x200
fffffff0270e93dc: 17fffec8     	b	0xfffffff0270e8efc <__start+0x48b74>
fffffff0270e93e0: 12001d08     	and	w8, w8, #0xff
fffffff0270e93e4: 71010d1f     	cmp	w8, #0x43
fffffff0270e93e8: 54001868     	b.hi	0xfffffff0270e96f4 <__start+0x4936c>
fffffff0270e93ec: b0fff9a8     	adrp	x8, 0xfffffff02701e000
fffffff0270e93f0: 911a6108     	add	x8, x8, #0x698
fffffff0270e93f4: f8697908     	ldr	x8, [x8, x9, lsl #3]
fffffff0270e93f8: b0fff9a9     	adrp	x9, 0xfffffff02701e000
fffffff0270e93fc: 911a6129     	add	x9, x9, #0x698
fffffff0270e9400: f87a7929     	ldr	x9, [x9, x26, lsl #3]
fffffff0270e9404: a902a7e8     	stp	x8, x9, [sp, #0x28]
fffffff0270e9408: a901d3f3     	stp	x19, x20, [sp, #0x18]
fffffff0270e940c: 52801268     	mov	w8, #0x93       ; =147
fffffff0270e9410: d0fff969     	adrp	x9, 0xfffffff027017000
fffffff0270e9414: 91134529     	add	x9, x9, #0x4d1
fffffff0270e9418: a900a3e9     	stp	x9, x8, [sp, #0x8]
fffffff0270e941c: d0fff968     	adrp	x8, 0xfffffff027017000
fffffff0270e9420: 91131508     	add	x8, x8, #0x4c5
fffffff0270e9424: d0fff962     	adrp	x2, 0xfffffff027017000
fffffff0270e9428: 9116d042     	add	x2, x2, #0x5b4
fffffff0270e942c: f90003e8     	str	x8, [sp]
fffffff0270e9430: 52800340     	mov	w0, #0x1a       ; =26
fffffff0270e9434: 94002842     	bl	0xfffffff0270f353c <__start+0x531b4>
fffffff0270e9438: f940e708     	ldr	x8, [x24, #0x1c8]
fffffff0270e943c: f0fffd29     	adrp	x9, 0xfffffff027090000
fffffff0270e9440: f947f929     	ldr	x9, [x9, #0xff0]
fffffff0270e9444: cb080268     	sub	x8, x19, x8
fffffff0270e9448: 8b090101     	add	x1, x8, x9
fffffff0270e944c: 17ffff82     	b	0xfffffff0270e9254 <__start+0x48ecc>
fffffff0270e9450: 71010d3f     	cmp	w9, #0x43
fffffff0270e9454: 54001568     	b.hi	0xfffffff0270e9700 <__start+0x49378>
fffffff0270e9458: b0fff9a8     	adrp	x8, 0xfffffff02701e000
fffffff0270e945c: 911a6108     	add	x8, x8, #0x698
fffffff0270e9460: f8697908     	ldr	x8, [x8, x9, lsl #3]
fffffff0270e9464: b0fff9a9     	adrp	x9, 0xfffffff02701e000
fffffff0270e9468: 911a6129     	add	x9, x9, #0x698
fffffff0270e946c: 92401eea     	and	x10, x23, #0xff
fffffff0270e9470: f86a7929     	ldr	x9, [x9, x10, lsl #3]
fffffff0270e9474: d53efb2a     	mrs	x10, S3_6_C15_C11_1
fffffff0270e9478: 396c014a     	ldrb	w10, [x10, #0xb00]
fffffff0270e947c: 3940038b     	ldrb	w11, [x28]
fffffff0270e9480: a9032fea     	stp	x10, x11, [sp, #0x30]
fffffff0270e9484: a90227e8     	stp	x8, x9, [sp, #0x20]
fffffff0270e9488: 52800c68     	mov	w8, #0x63       ; =99
fffffff0270e948c: d0fff969     	adrp	x9, 0xfffffff027017000
fffffff0270e9490: 91134529     	add	x9, x9, #0x4d1
fffffff0270e9494: a90153e8     	stp	x8, x20, [sp, #0x10]
fffffff0270e9498: d0fff968     	adrp	x8, 0xfffffff027017000
fffffff0270e949c: 91131508     	add	x8, x8, #0x4c5
fffffff0270e94a0: d0fff962     	adrp	x2, 0xfffffff027017000
fffffff0270e94a4: 91136042     	add	x2, x2, #0x4d8
fffffff0270e94a8: a90027e8     	stp	x8, x9, [sp]
fffffff0270e94ac: 52800880     	mov	w0, #0x44       ; =68
fffffff0270e94b0: 94002823     	bl	0xfffffff0270f353c <__start+0x531b4>
fffffff0270e94b4: f940e708     	ldr	x8, [x24, #0x1c8]
fffffff0270e94b8: f0fffd29     	adrp	x9, 0xfffffff027090000
fffffff0270e94bc: f947f929     	ldr	x9, [x9, #0xff0]
fffffff0270e94c0: cb080268     	sub	x8, x19, x8
fffffff0270e94c4: 8b090100     	add	x0, x8, x9
fffffff0270e94c8: 17ffff45     	b	0xfffffff0270e91dc <__start+0x48e54>
fffffff0270e94cc: 12001d08     	and	w8, w8, #0xff
fffffff0270e94d0: 71010d1f     	cmp	w8, #0x43
fffffff0270e94d4: 54001228     	b.hi	0xfffffff0270e9718 <__start+0x49390>
fffffff0270e94d8: b0fff9a8     	adrp	x8, 0xfffffff02701e000
fffffff0270e94dc: 911a6108     	add	x8, x8, #0x698
fffffff0270e94e0: f8697908     	ldr	x8, [x8, x9, lsl #3]
fffffff0270e94e4: 48dffe89     	ldarh	w9, [x20]
fffffff0270e94e8: b0fff94a     	adrp	x10, 0xfffffff027012000
fffffff0270e94ec: 912f694a     	add	x10, x10, #0xbda
fffffff0270e94f0: a90127e8     	stp	x8, x9, [sp, #0x10]
fffffff0270e94f4: a90053ea     	stp	x10, x20, [sp]
fffffff0270e94f8: b0fff940     	adrp	x0, 0xfffffff027012000
fffffff0270e94fc: 912e4800     	add	x0, x0, #0xb92
fffffff0270e9500: 940027ff     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270e9504: aa0803e9     	mov	x9, x8
fffffff0270e9508: 71010d3f     	cmp	w9, #0x43
fffffff0270e950c: 54001008     	b.hi	0xfffffff0270e970c <__start+0x49384>
fffffff0270e9510: b0fff9a8     	adrp	x8, 0xfffffff02701e000
fffffff0270e9514: 911a6108     	add	x8, x8, #0x698
fffffff0270e9518: f8695908     	ldr	x8, [x8, w9, uxtw #3]
fffffff0270e951c: 92401ee9     	and	x9, x23, #0xff
fffffff0270e9520: b0fff9aa     	adrp	x10, 0xfffffff02701e000
fffffff0270e9524: 911a614a     	add	x10, x10, #0x698
fffffff0270e9528: f8697949     	ldr	x9, [x10, x9, lsl #3]
fffffff0270e952c: f87a794a     	ldr	x10, [x10, x26, lsl #3]
fffffff0270e9530: a902abe9     	stp	x9, x10, [sp, #0x28]
fffffff0270e9534: 52800f2a     	mov	w10, #0x79      ; =121
fffffff0270e9538: a9014fea     	stp	x10, x19, [sp, #0x10]
fffffff0270e953c: d0fff96a     	adrp	x10, 0xfffffff027017000
fffffff0270e9540: 9113454a     	add	x10, x10, #0x4d1
fffffff0270e9544: d0fff96b     	adrp	x11, 0xfffffff027017000
fffffff0270e9548: 9113156b     	add	x11, x11, #0x4c5
fffffff0270e954c: a9002beb     	stp	x11, x10, [sp]
fffffff0270e9550: d0fff962     	adrp	x2, 0xfffffff027017000
fffffff0270e9554: 9114d042     	add	x2, x2, #0x534
fffffff0270e9558: f90013e8     	str	x8, [sp, #0x20]
fffffff0270e955c: 528008c0     	mov	w0, #0x46       ; =70
fffffff0270e9560: 940027f7     	bl	0xfffffff0270f353c <__start+0x531b4>
fffffff0270e9564: 90fff8e8     	adrp	x8, 0xfffffff027005000
fffffff0270e9568: 910ffd08     	add	x8, x8, #0x3ff
fffffff0270e956c: a90053e8     	stp	x8, x20, [sp]
fffffff0270e9570: 90fff8e0     	adrp	x0, 0xfffffff027005000
fffffff0270e9574: 910f2800     	add	x0, x0, #0x3ca
fffffff0270e9578: 940027e1     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270e957c: 90fff8e8     	adrp	x8, 0xfffffff027005000
fffffff0270e9580: 910ffd08     	add	x8, x8, #0x3ff
fffffff0270e9584: f90003e8     	str	x8, [sp]
fffffff0270e9588: 90fff8e0     	adrp	x0, 0xfffffff027005000
fffffff0270e958c: 91106c00     	add	x0, x0, #0x41b
fffffff0270e9590: 940027db     	bl	0xfffffff0270f34fc <__start+0x53174>
fffffff0270e9594: 7140317f     	cmp	w11, #0xc, lsl #12 ; =0xc000
fffffff0270e9598: 54000583     	b.lo	0xfffffff0270e9648 <__start+0x492c0>
fffffff0270e959c: 7218157f     	tst	w11, #0x3f00
fffffff0270e95a0: 54000081     	b.ne	0xfffffff0270e95b0 <__start+0x49228>
fffffff0270e95a4: 39440d29     	ldrb	w9, [x9, #0x103]
fffffff0270e95a8: 6b2b013f     	cmp	w9, w11, uxtb
fffffff0270e95ac: 540008e1     	b.ne	0xfffffff0270e96c8 <__start+0x49340>
fffffff0270e95b0: d2800009     	mov	x9, #0x0        ; =0
fffffff0270e95b4: 5280104a     	mov	w10, #0x82      ; =130
fffffff0270e95b8: 5280002b     	mov	w11, #0x1       ; =1
fffffff0270e95bc: f940dd0c     	ldr	x12, [x8, #0x1b8]
fffffff0270e95c0: 9102098c     	add	x12, x12, #0x82
fffffff0270e95c4: 8b09058c     	add	x12, x12, x9, lsl #1
fffffff0270e95c8: 382b018c     	ldaddb	w11, w12, [x12]
fffffff0270e95cc: 91000529     	add	x9, x9, #0x1
fffffff0270e95d0: 9100094a     	add	x10, x10, #0x2
fffffff0270e95d4: f104095f     	cmp	x10, #0x102
fffffff0270e95d8: 54ffff21     	b.ne	0xfffffff0270e95bc <__start+0x49234>
fffffff0270e95dc: f940dd09     	ldr	x9, [x8, #0x1b8]
fffffff0270e95e0: 9104092a     	add	x10, x9, #0x102
fffffff0270e95e4: 52800029     	mov	w9, #0x1        ; =1
fffffff0270e95e8: 3829014a     	ldaddb	w9, w10, [x10]
fffffff0270e95ec: d503329f     	dsb	oshst
fffffff0270e95f0: d50c819f     	tlbi	alle1os
fffffff0270e95f4: d503339f     	dsb	osh
fffffff0270e95f8: d280000a     	mov	x10, #0x0       ; =0
fffffff0270e95fc: 5280106b     	mov	w11, #0x83      ; =131
fffffff0270e9600: f940dd0c     	ldr	x12, [x8, #0x1b8]
fffffff0270e9604: 9102098c     	add	x12, x12, #0x82
fffffff0270e9608: 8b0a058c     	add	x12, x12, x10, lsl #1
fffffff0270e960c: 9100058c     	add	x12, x12, #0x1
fffffff0270e9610: 3829018c     	ldaddb	w9, w12, [x12]
fffffff0270e9614: 9100054a     	add	x10, x10, #0x1
fffffff0270e9618: 9100096b     	add	x11, x11, #0x2
fffffff0270e961c: f1040d7f     	cmp	x11, #0x103
fffffff0270e9620: 54ffff01     	b.ne	0xfffffff0270e9600 <__start+0x49278>
fffffff0270e9624: f940dd08     	ldr	x8, [x8, #0x1b8]
fffffff0270e9628: 91040d08     	add	x8, x8, #0x103
fffffff0270e962c: 52800029     	mov	w9, #0x1        ; =1
fffffff0270e9630: 38290108     	ldaddb	w9, w8, [x8]
fffffff0270e9634: d53efb28     	mrs	x8, S3_6_C15_C11_1
fffffff0270e9638: f94b2909     	ldr	x9, [x8, #0x1650]
fffffff0270e963c: 91000529     	add	x9, x9, #0x1
fffffff0270e9640: f90b2909     	str	x9, [x8, #0x1650]
fffffff0270e9644: 17fffe69     	b	0xfffffff0270e8fe8 <__start+0x48c60>
fffffff0270e9648: d348356a     	ubfx	x10, x11, #8, #6
fffffff0270e964c: 7140119f     	cmp	w12, #0x4, lsl #12 ; =0x4000
fffffff0270e9650: 540000e1     	b.ne	0xfffffff0270e966c <__start+0x492e4>
fffffff0270e9654: 9102092c     	add	x12, x9, #0x82
fffffff0270e9658: 8b2a458c     	add	x12, x12, w10, uxtw #1
fffffff0270e965c: 3940058c     	ldrb	w12, [x12, #0x1]
fffffff0270e9660: 6b2b019f     	cmp	w12, w11, uxtb
fffffff0270e9664: 54000281     	b.ne	0xfffffff0270e96b4 <__start+0x4932c>
fffffff0270e9668: 2a0a03ea     	mov	w10, w10
fffffff0270e966c: 91020929     	add	x9, x9, #0x82
fffffff0270e9670: 8b0a0529     	add	x9, x9, x10, lsl #1
fffffff0270e9674: 5280002b     	mov	w11, #0x1       ; =1
fffffff0270e9678: 382b0129     	ldaddb	w11, w9, [x9]
fffffff0270e967c: d503329f     	dsb	oshst
fffffff0270e9680: d3503d49     	lsl	x9, x10, #48
fffffff0270e9684: d5088149     	tlbi	aside1os, x9
fffffff0270e9688: d503339f     	dsb	osh
fffffff0270e968c: f940dd08     	ldr	x8, [x8, #0x1b8]
fffffff0270e9690: 91020908     	add	x8, x8, #0x82
fffffff0270e9694: 8b0a0509     	add	x9, x8, x10, lsl #1
fffffff0270e9698: 91000528     	add	x8, x9, #0x1
fffffff0270e969c: 382b0108     	ldaddb	w11, w8, [x8]
fffffff0270e96a0: d53efb28     	mrs	x8, S3_6_C15_C11_1
fffffff0270e96a4: f94b2509     	ldr	x9, [x8, #0x1648]
fffffff0270e96a8: 91000529     	add	x9, x9, #0x1
fffffff0270e96ac: f90b2509     	str	x9, [x8, #0x1648]
fffffff0270e96b0: 17fffe4e     	b	0xfffffff0270e8fe8 <__start+0x48c60>
fffffff0270e96b4: d53efb28     	mrs	x8, S3_6_C15_C11_1
fffffff0270e96b8: f94b3909     	ldr	x9, [x8, #0x1670]
fffffff0270e96bc: 91000529     	add	x9, x9, #0x1
fffffff0270e96c0: f90b3909     	str	x9, [x8, #0x1670]
fffffff0270e96c4: 17fffe49     	b	0xfffffff0270e8fe8 <__start+0x48c60>
fffffff0270e96c8: d53efb28     	mrs	x8, S3_6_C15_C11_1
fffffff0270e96cc: f94b3d09     	ldr	x9, [x8, #0x1678]
fffffff0270e96d0: 91000529     	add	x9, x9, #0x1
fffffff0270e96d4: f90b3d09     	str	x9, [x8, #0x1678]
fffffff0270e96d8: 17fffe44     	b	0xfffffff0270e8fe8 <__start+0x48c60>
fffffff0270e96dc: d0fff928     	adrp	x8, 0xfffffff02700f000
fffffff0270e96e0: 911fe508     	add	x8, x8, #0x7f9
fffffff0270e96e4: 17ffff17     	b	0xfffffff0270e9340 <__start+0x48fb8>
fffffff0270e96e8: d0fff928     	adrp	x8, 0xfffffff02700f000
fffffff0270e96ec: 911fe508     	add	x8, x8, #0x7f9
fffffff0270e96f0: 17ffff2a     	b	0xfffffff0270e9398 <__start+0x49010>
fffffff0270e96f4: d0fff928     	adrp	x8, 0xfffffff02700f000
fffffff0270e96f8: 911fe508     	add	x8, x8, #0x7f9
fffffff0270e96fc: 17ffff3f     	b	0xfffffff0270e93f8 <__start+0x49070>
