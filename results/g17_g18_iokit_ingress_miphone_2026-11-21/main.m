/**
 * [INPUT]: uses public IOKit service lookup, user-client open, CF property,
 * notification-port, add-client, and get-service entry points.
 * [OUTPUT]: writes a complete per-service/type return-code transcript and a
 * build/device identity marker to Documents/g17-g18.log.
 * [POS]: disposable one-shot device harness for the G17 property path and G18
 * MIG io_connect ingress. It does not retain connections after each case.
 */

#import <UIKit/UIKit.h>
#import <Foundation/Foundation.h>
#import <IOKit/IOKitLib.h>
#include <mach/mach.h>
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <dlfcn.h>

static FILE *gLog;

typedef kern_return_t (*SetPropertiesFn)(io_connect_t, CFTypeRef);
typedef kern_return_t (*SetNotificationPortFn)(io_connect_t, uint32_t, mach_port_t, uintptr_t);
typedef kern_return_t (*AddClientFn)(io_connect_t, io_connect_t);
typedef kern_return_t (*GetServiceFn)(io_connect_t, io_service_t *);
static SetPropertiesFn pSetProperties;
static SetNotificationPortFn pSetNotificationPort;
static AddClientFn pAddClient;
static GetServiceFn pGetService;
static void recordLine(NSString *fmt, ...);

static void loadIngressSymbols(void) {
    void *kit = dlopen("/System/Library/Frameworks/IOKit.framework/IOKit", RTLD_LAZY);
    pSetProperties = (SetPropertiesFn)dlsym(kit, "IOConnectSetCFProperties");
    pSetNotificationPort = (SetNotificationPortFn)dlsym(kit, "IOConnectSetNotificationPort");
    pAddClient = (AddClientFn)dlsym(kit, "IOConnectAddClient");
    pGetService = (GetServiceFn)dlsym(kit, "IOConnectGetService");
    recordLine(@"SYMBOLS set_properties=%d notification=%d add_client=%d get_service=%d",
               pSetProperties != NULL, pSetNotificationPort != NULL,
               pAddClient != NULL, pGetService != NULL);
}

static const char *krName(kern_return_t kr) {
    switch ((uint32_t)kr) {
        case 0x00000000: return "success";
        case 0xe00002c1: return "not-privileged";
        case 0xe00002c2: return "bad-argument";
        case 0xe00002c7: return "unsupported";
        case 0xe00002c9: return "internal";
        case 0xe00002cc: return "not-open";
        case 0xe00002d8: return "not-attached";
        case 0xe00002e2: return "not-permitted";
        default: return "other";
    }
}

static void recordLine(NSString *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    NSString *s = [[NSString alloc] initWithFormat:fmt arguments:ap];
    va_end(ap);
    fprintf(stdout, "%s\n", s.UTF8String);
    fflush(stdout);
    if (gLog) {
        fprintf(gLog, "%s\n", s.UTF8String);
        fflush(gLog);
        fsync(fileno(gLog));
    }
}

static CFDataRef patternedData(size_t n, uint8_t seed) {
    uint8_t *buf = malloc(n ? n : 1);
    if (!buf) return NULL;
    for (size_t i = 0; i < n; i++) buf[i] = (uint8_t)(seed + (i * 17u));
    CFDataRef d = CFDataCreate(kCFAllocatorDefault, buf, (CFIndex)n);
    free(buf);
    return d;
}

static CFTypeRef propertyVariant(int variant) {
    if (variant == 0) {
        return CFDictionaryCreate(kCFAllocatorDefault, NULL, NULL, 0,
                                  &kCFTypeDictionaryKeyCallBacks,
                                  &kCFTypeDictionaryValueCallBacks);
    }
    if (variant == 1) {
        int64_t number = 0x1122334455667788ll;
        CFNumberRef n = CFNumberCreate(kCFAllocatorDefault, kCFNumberSInt64Type, &number);
        CFDataRef d = patternedData(32, 0x41);
        const void *keys[] = { CFSTR("g17-number"), CFSTR("g17-data"),
                               CFSTR("g17-bool"), CFSTR("g17-string") };
        const void *vals[] = { n, d, kCFBooleanTrue, CFSTR("g17") };
        CFDictionaryRef out = CFDictionaryCreate(kCFAllocatorDefault, keys, vals, 4,
                                                   &kCFTypeDictionaryKeyCallBacks,
                                                   &kCFTypeDictionaryValueCallBacks);
        CFRelease(n); CFRelease(d);
        return out;
    }
    if (variant == 2) {
        CFDataRef d0 = patternedData(64, 0x52);
        CFDataRef d1 = patternedData(256, 0x63);
        const void *arrayVals[] = { d0, d1, kCFBooleanFalse, CFSTR("nested") };
        CFArrayRef array = CFArrayCreate(kCFAllocatorDefault, arrayVals, 4,
                                         &kCFTypeArrayCallBacks);
        const void *keys[] = { CFSTR("g17-nested-array"), CFSTR("g17-nested-dict") };
        const void *vals[] = { array, @{ @"depth": @3, @"flag": @YES } };
        CFDictionaryRef out = CFDictionaryCreate(kCFAllocatorDefault, keys, vals, 2,
                                                   &kCFTypeDictionaryKeyCallBacks,
                                                   &kCFTypeDictionaryValueCallBacks);
        CFRelease(d0); CFRelease(d1); CFRelease(array);
        return out;
    }
    if (variant == 3) return patternedData(4096, 0x74);
    if (variant == 4) return patternedData(0x400000, 0x85);
    return patternedData(0x400001, 0x96);
}

static io_service_t findService(const char *name) {
    CFMutableDictionaryRef matching = IOServiceMatching(name);
    if (!matching) return IO_OBJECT_NULL;
    return IOServiceGetMatchingService(kIOMainPortDefault, matching);
}

static void runProperties(io_connect_t conn, const char *name, uint32_t type) {
    for (int v = 0; v < 6; v++) {
        CFTypeRef props = propertyVariant(v);
        if (!props) {
            recordLine(@"G17 service=%s type=%u variant=%d alloc=failed", name, type, v);
            continue;
        }
        if (!pSetProperties) {
            recordLine(@"G17 service=%s type=%u variant=%d result=symbol-missing", name, type, v);
        } else {
            kern_return_t kr = pSetProperties(conn, props);
            recordLine(@"G17 service=%s type=%u variant=%d kr=0x%08x name=%s",
                       name, type, v, (uint32_t)kr, krName(kr));
        }
        CFRelease(props);
    }
}

static void runMIG(io_connect_t conn, const char *name, uint32_t type) {
    mach_port_t port = MACH_PORT_NULL;
    kern_return_t alloc = mach_port_allocate(mach_task_self(), MACH_PORT_RIGHT_RECEIVE, &port);
    if (alloc != KERN_SUCCESS) {
        recordLine(@"G18 service=%s type=%u port-alloc kr=0x%08x name=%s",
                   name, type, (uint32_t)alloc, krName(alloc));
        return;
    }
    uint32_t portTypes[] = { 0, 1, 2, 3, UINT32_MAX };
    if (!pSetNotificationPort) {
        recordLine(@"G18 service=%s type=%u notification=result-symbol-missing", name, type);
    } else {
        for (size_t i = 0; i < sizeof(portTypes) / sizeof(portTypes[0]); i++) {
            kern_return_t kr = pSetNotificationPort(conn, portTypes[i], port,
                                                     (uintptr_t)0x1122334455667788ull);
            recordLine(@"G18 service=%s type=%u notify_type=%u kr=0x%08x name=%s",
                       name, type, portTypes[i], (uint32_t)kr, krName(kr));
        }
        kern_return_t nullPort = pSetNotificationPort(conn, 0, MACH_PORT_NULL, 0);
        recordLine(@"G18 service=%s type=%u notify_null kr=0x%08x name=%s",
                   name, type, (uint32_t)nullPort, krName(nullPort));
    }

    if (!pAddClient) {
        recordLine(@"G18 service=%s type=%u add_client=result-symbol-missing", name, type);
    } else {
        kern_return_t addSelf = pAddClient(conn, conn);
        recordLine(@"G18 service=%s type=%u add_self kr=0x%08x name=%s",
                   name, type, (uint32_t)addSelf, krName(addSelf));
    }

    if (!pGetService) {
        recordLine(@"G18 service=%s type=%u get_service=result-symbol-missing", name, type);
    } else {
        io_service_t returned = IO_OBJECT_NULL;
        kern_return_t getService = pGetService(conn, &returned);
        recordLine(@"G18 service=%s type=%u get_service kr=0x%08x name=%s out=%u",
                   name, type, (uint32_t)getService, krName(getService), returned != IO_OBJECT_NULL);
        if (returned != IO_OBJECT_NULL) IOObjectRelease(returned);
    }
    mach_port_mod_refs(mach_task_self(), port, MACH_PORT_RIGHT_RECEIVE, -1);
}

static void runOne(const char *name, const uint32_t *types, size_t typeCount) {
    io_service_t service = findService(name);
    if (service == IO_OBJECT_NULL) {
        recordLine(@"OPEN service=%s result=not-found", name);
        return;
    }
    recordLine(@"SERVICE service=%s", name);
    for (size_t i = 0; i < typeCount; i++) {
        io_connect_t conn = IO_OBJECT_NULL;
        kern_return_t kr = IOServiceOpen(service, mach_task_self(), types[i], &conn);
        recordLine(@"OPEN service=%s type=%u kr=0x%08x name=%s conn=%u",
                   name, types[i], (uint32_t)kr, krName(kr), conn);
        if (kr != KERN_SUCCESS || conn == IO_OBJECT_NULL) continue;
        runProperties(conn, name, types[i]);
        runMIG(conn, name, types[i]);
        IOServiceClose(conn);
    }
    IOObjectRelease(service);
}

static void runCampaign(void) {
    const uint32_t t0[] = { 0 };
    const uint32_t t1[] = { 1 };
    const uint32_t t2[] = { 2 };
    const uint32_t t8[] = { 0, 1, 2, 3, 4, 5, 6, 7 };
    runOne("AGXAcceleratorG14P", t1, 1);
    runOne("AHSTemperatureReporter", t2, 1);
    runOne("AppleARMPMUPowerSensor", t2, 1);
    runOne("AppleARMPMUTempSensor", t2, 1);
    runOne("AppleCLCD2", t8, 8);
    runOne("AppleEmbeddedNVMeTemperatureSensor", t2, 1);
    runOne("AppleICA60", t2, 1);
    runOne("AppleJPEGDriver", t8, 8);
    runOne("AppleKeyStore", t8, 8);
    runOne("AppleM2ScalerCSCDriver", t8, 8);
    runOne("AppleM68Buttons", t2, 1);
    runOne("AppleMesaShim", t2, 1);
    runOne("AppleProxHIDEventDriver", t2, 1);
    runOne("AppleSPUButtonDriver", t2, 1);
    runOne("AppleSPUCT709", t2, 1);
    runOne("AppleSPUHIDDriver", t2, 1);
    runOne("AppleSPUMesaDriver", t2, 1);
    runOne("H1xANELoadBalancer", (uint32_t[]){ 1, 4 }, 2);
    runOne("IOHIDEventDriver", t2, 1);
    runOne("IOSurfaceRoot", t0, 1);
}

@interface SceneDelegate : UIResponder <UIWindowSceneDelegate>
@property (nonatomic, strong) UIWindow *window;
@end

@implementation SceneDelegate
- (void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session
      options:(UISceneConnectionOptions *)connectionOptions {
    (void)session; (void)connectionOptions;
    if (![scene isKindOfClass:[UIWindowScene class]]) return;
    self.window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
    self.window.rootViewController = [UIViewController new];
    [self.window makeKeyAndVisible];
}
@end

@interface AppDelegate : UIResponder <UIApplicationDelegate>
@end

@implementation AppDelegate
- (BOOL)application:(UIApplication *)application
    didFinishLaunchingWithOptions:(NSDictionary *)options {
    (void)application; (void)options;
    NSString *path = [NSHomeDirectory() stringByAppendingPathComponent:@"Documents/g17-g18.log"];
    gLog = fopen(path.UTF8String, "w");
    recordLine(@"BUILD id=g17-g18-iokit-ingress-20261121-v2");
    recordLine(@"DEVICE expected=iPhone14,6 build=24A446 uid=501");
    loadIngressSymbols();
    runCampaign();
    recordLine(@"DONE campaign=G17+G18");
    if (gLog) { fclose(gLog); gLog = NULL; }
    dispatch_async(dispatch_get_main_queue(), ^{ exit(0); });
    return YES;
}
@end

int main(int argc, char *argv[]) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass([AppDelegate class]));
    }
}
