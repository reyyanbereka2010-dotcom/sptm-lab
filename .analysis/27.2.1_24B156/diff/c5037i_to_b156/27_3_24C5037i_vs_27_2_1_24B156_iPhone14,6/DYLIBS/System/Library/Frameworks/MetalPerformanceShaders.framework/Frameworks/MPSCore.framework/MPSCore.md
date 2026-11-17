## MPSCore

> `/System/Library/Frameworks/MetalPerformanceShaders.framework/Frameworks/MPSCore.framework/MPSCore`

### Sections with Same Size but Changed Content

- `__TEXT.__cstring`

```diff

-130.2.2.0.0
-  __TEXT.__text: 0x94f30
+130.1.4.0.0
+  __TEXT.__text: 0x94eac
   __TEXT.__objc_methlist: 0x27fc
   __TEXT.__const: 0x2974
   __TEXT.__cstring: 0xa85d

   __DATA_CONST.__objc_classlist: 0x198
   __DATA_CONST.__objc_protolist: 0x78
   __DATA_CONST.__objc_imageinfo: 0x8
-  __DATA_CONST.__objc_selrefs: 0x1418
+  __DATA_CONST.__objc_selrefs: 0x1410
   __DATA_CONST.__objc_protorefs: 0x18
   __DATA_CONST.__objc_superrefs: 0x188
   __DATA_CONST.__got: 0x208

   __AUTH_CONST.__cfstring: 0x3900
   __AUTH_CONST.__objc_const: 0x52c8
   __AUTH_CONST.__weak_auth_got: 0x18
-  __AUTH_CONST.__auth_got: 0x4d0
+  __AUTH_CONST.__auth_got: 0x4d8
   __AUTH_CONST.__auth_ptr: 0x0
   __DATA.__objc_ivar: 0x32c
   __DATA.__data: 0x400

   - /usr/lib/libc++.1.dylib
   - /usr/lib/libobjc.A.dylib
   Functions: 1732
-  Symbols:   799
+  Symbols:   800
   CStrings:  901
 
Symbols:
+ __ZN10MPSLibrary13MPSKey_CreateEPK17PrivateKernelInfoRK23MPSFunctionConstantListb30MPSThreadGroupSizeMultipleType24MPSDriverCompilerOptions23MPSForwardProgressUsagePFvPS0_EP8NSStringmy
+ __ZN10MPSLibrary19CreateUberShaderKeyEP8NSStringRK23MPSFunctionConstantListyPFPU22objcproto11MTLFunction11objc_objectPU21objcproto10MTLLibrary11objc_objectPK13MPSKernelInfoS4_RK33MPSFunctionConstructorExtraParamsPP7NSErrorEy30MPSThreadGroupSizeMultipleType24MPSDriverCompilerOptions23MPSForwardProgressUsageP18MPSKernelDAGObjectS1_mP20MPSKernelUserDAGInfoP7NSArrayIS6_EPSR_ISO_E
+ _objc_retain_x28
- __ZN10MPSLibrary13MPSKey_CreateEPK17PrivateKernelInfoRK23MPSFunctionConstantListb30MPSThreadGroupSizeMultipleType24MPSDriverCompilerOptions23MPSForwardProgressUsagePFvPS0_EP8NSStringmym
- __ZN10MPSLibrary19CreateUberShaderKeyEP8NSStringRK23MPSFunctionConstantListyPFPU22objcproto11MTLFunction11objc_objectPU21objcproto10MTLLibrary11objc_objectPK13MPSKernelInfoS4_RK33MPSFunctionConstructorExtraParamsPP7NSErrorEy30MPSThreadGroupSizeMultipleType24MPSDriverCompilerOptions23MPSForwardProgressUsageP18MPSKernelDAGObjectS1_mP20MPSKernelUserDAGInfoP7NSArrayIS6_EPSR_ISO_Em
Functions:
~ sub_252212848 -> sub_24e3ec848 : 2964 -> 2960
~ sub_2522133dc -> sub_24e3ed3d8 : 3440 -> 3436
~ sub_25221421c -> sub_24e3ee214 : 4320 -> 4316
~ sub_252215388 -> sub_24e3ef37c : 4100 -> 4096
~ sub_25221638c -> sub_24e3f037c : 3900 -> 3892
~ sub_252220140 -> sub_24e3fa128 : 3144 -> 3140
~ sub_252233010 -> sub_24e40cff4 : 1500 -> 1496
~ sub_252234a40 -> sub_24e40ea20 : 492 -> 488
~ sub_252235d74 -> sub_24e40fd50 : 956 -> 952
~ __ZN10MPSLibrary13MPSKey_CreateEPK17PrivateKernelInfoRK23MPSFunctionConstantListb30MPSThreadGroupSizeMultipleType24MPSDriverCompilerOptions23MPSForwardProgressUsagePFvPS0_EP8NSStringmym -> __ZN10MPSLibrary13MPSKey_CreateEPK17PrivateKernelInfoRK23MPSFunctionConstantListb30MPSThreadGroupSizeMultipleType24MPSDriverCompilerOptions23MPSForwardProgressUsagePFvPS0_EP8NSStringmy : 364 -> 348
~ __ZN10MPSLibrary14MPSKey_CompileEP11MPSKey_data : 3936 -> 3920
~ __ZN10MPSLibrary19CreateUberShaderKeyEP8NSStringRK23MPSFunctionConstantListyPFPU22objcproto11MTLFunction11objc_objectPU21objcproto10MTLLibrary11objc_objectPK13MPSKernelInfoS4_RK33MPSFunctionConstructorExtraParamsPP7NSErrorEy30MPSThreadGroupSizeMultipleType24MPSDriverCompilerOptions23MPSForwardProgressUsageP18MPSKernelDAGObjectS1_mP20MPSKernelUserDAGInfoP7NSArrayIS6_EPSR_ISO_Em -> __ZN10MPSLibrary19CreateUberShaderKeyEP8NSStringRK23MPSFunctionConstantListyPFPU22objcproto11MTLFunction11objc_objectPU21objcproto10MTLLibrary11objc_objectPK13MPSKernelInfoS4_RK33MPSFunctionConstructorExtraParamsPP7NSErrorEy30MPSThreadGroupSizeMultipleType24MPSDriverCompilerOptions23MPSForwardProgressUsageP18MPSKernelDAGObjectS1_mP20MPSKernelUserDAGInfoP7NSArrayIS6_EPSR_ISO_E : 2476 -> 2416
CStrings:
+ "130.1.4"
- "130.2.2"
```
