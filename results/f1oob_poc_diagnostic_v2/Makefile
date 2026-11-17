THEOS ?= /opt/theos
LDID ?= /usr/local/bin/ldid
TARGET := iphone:clang:latest:14.0
ARCHS := arm64

include $(THEOS)/makefiles/common.mk

APPLICATION_NAME := F1OOBDiagnostic
F1OOBDiagnostic_FILES := main.m
F1OOBDiagnostic_RESOURCE_FILES := Info.plist
F1OOBDiagnostic_FRAMEWORKS := UIKit Foundation IOKit IOSurface
F1OOBDiagnostic_CFLAGS := -fobjc-arc -O2 -Wall -Wno-unused-variable -Wno-unused-function
F1OOBDiagnostic_LDFLAGS := -fuse-ld=/usr/bin/ld64.lld -Wl,-platform_version,ios,14.0,14.0
F1OOBDiagnostic_CODESIGN_FLAGS := -Sentitlements.plist

include $(THEOS)/makefiles/application.mk

.PHONY: ipa
ipa: all
	mkdir -p .theos/ipa/Payload
	rm -rf .theos/ipa/Payload/F1OOBDiagnostic.app
	cp -a .theos/obj/debug/F1OOBDiagnostic.app .theos/ipa/Payload/
	$(LDID) -Sentitlements.plist .theos/ipa/Payload/F1OOBDiagnostic.app/F1OOBDiagnostic
	cd .theos/ipa && rm -f ../../F1OOB-PoC-diagnostic.ipa && zip -qry ../../F1OOB-PoC-diagnostic.ipa Payload
