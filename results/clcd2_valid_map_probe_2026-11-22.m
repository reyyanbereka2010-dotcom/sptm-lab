/*
 * [INPUT]: uses a page-aligned buffer owned by this uid-501 process and the
 *          AppleCLCD2 selector-27 {address,length} request.
 * [OUTPUT]: writes a durable per-request return code, scalar output, and
 *           before/after canary digest to Documents/clcd2-valid-map.log.
 * [POS]: disposable device probe for the caller-task DMA-map branch. It does
 *        not interpret output as a kernel address and does not send a null or
 *        kernel-looking address.
 */

#import <UIKit/UIKit.h>
#import <IOKit/IOKitLib.h>
#import <mach/mach.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static uint32_t gClientType = 0;

typedef struct __IOSurface *IOSurfaceRef;
extern IOSurfaceRef IOSurfaceCreate(CFDictionaryRef properties);
extern kern_return_t IOSurfaceLock(IOSurfaceRef surface, uint32_t options,
                                   uint32_t *seed);
extern kern_return_t IOSurfaceUnlock(IOSurfaceRef surface, uint32_t options,
                                     uint32_t *seed);
extern void *IOSurfaceGetBaseAddress(IOSurfaceRef surface);
extern size_t IOSurfaceGetAllocSize(IOSurfaceRef surface);

static NSString *logPath(void) {
    NSString *documents = NSSearchPathForDirectoriesInDomains(
        NSDocumentDirectory, NSUserDomainMask, YES).firstObject;
    return [documents stringByAppendingPathComponent:@"clcd2-valid-map.log"];
}

static void logLine(NSString *line) {
    puts(line.UTF8String);
    fflush(stdout);
    FILE *f = fopen(logPath().fileSystemRepresentation, "a");
    if (!f) return;
    fprintf(f, "%s\n", line.UTF8String);
    fflush(f);
    fsync(fileno(f));
    fclose(f);
}

static uint64_t digestBytes(const uint8_t *bytes, size_t length) {
    uint64_t h = 1469598103934665603ULL;
    for (size_t i = 0; i < length; i++) {
        h ^= bytes[i];
        h *= 1099511628211ULL;
    }
    return h;
}

typedef struct {
    uint64_t address;
    uint32_t length;
    uint32_t padding;
} CLCDRange;

static void probeRange(io_connect_t conn, vm_address_t region,
                       uint32_t length, uint8_t *bytes) {
    CLCDRange request = {
        .address = (uint64_t)region,
        .length = length,
        .padding = 0,
    };
    uint64_t scalarOut = 0;
    uint32_t scalarOutCount = 1;
    uint64_t before = digestBytes(bytes, length < 256 ? length : 256);
    kern_return_t kr = IOConnectCallMethod(conn, 27, NULL, 0,
                                           &request, sizeof(request),
                                           &scalarOut, &scalarOutCount,
                                           NULL, NULL);
    uint64_t after = digestBytes(bytes, length < 256 ? length : 256);
    logLine([NSString stringWithFormat:
             @"range=0x%x addr=0x%llx kr=0x%08x scalar=0x%llx outCount=%u before=0x%llx after=0x%llx",
             length, (unsigned long long)region, (unsigned)kr,
             (unsigned long long)scalarOut, scalarOutCount,
             (unsigned long long)before, (unsigned long long)after]);
}

static void bringUpDisplay(io_connect_t conn) {
    uint64_t token = 0;
    uint32_t scalarCount = 1;
    kern_return_t kr = IOConnectCallMethod(conn, 4, NULL, 0, NULL, 0,
                                           &token, &scalarCount, NULL, NULL);
    logLine([NSString stringWithFormat:@"bringup sel=4 kr=0x%08x token=0x%llx",
             (unsigned)kr, (unsigned long long)token]);

    uint64_t ignored = 0;
    scalarCount = 1;
    kr = IOConnectCallMethod(conn, 7, NULL, 0, NULL, 0,
                             &ignored, &scalarCount, NULL, NULL);
    logLine([NSString stringWithFormat:@"bringup sel=7 kr=0x%08x",
             (unsigned)kr]);

    uint64_t dims[2] = {0, 0};
    scalarCount = 2;
    kr = IOConnectCallMethod(conn, 8, NULL, 0, NULL, 0,
                             dims, &scalarCount, NULL, NULL);
    logLine([NSString stringWithFormat:
             @"bringup sel=8 kr=0x%08x dims=0x%llx,0x%llx",
             (unsigned)kr, (unsigned long long)dims[0],
             (unsigned long long)dims[1]]);

    uint8_t setup[0x6e0] = {0};
    memcpy(setup, &token, sizeof(token));
    uint32_t width = (uint32_t)dims[0];
    uint32_t height = (uint32_t)dims[1];
    memcpy(setup + 8, &width, sizeof(width));
    memcpy(setup + 12, &height, sizeof(height));
    uint32_t token32 = (uint32_t)token;
    memcpy(setup + 0x98, &token32, sizeof(token32));
    kr = IOConnectCallMethod(conn, 5, NULL, 0, setup, sizeof(setup),
                             NULL, NULL, NULL, NULL);
    logLine([NSString stringWithFormat:@"bringup sel=5 kr=0x%08x",
             (unsigned)kr]);

    for (uint32_t selector = 18; selector <= 25; selector += 7) {
        scalarCount = 1;
        kr = IOConnectCallMethod(conn, selector, NULL, 0, NULL, 0,
                                 &ignored, &scalarCount, NULL, NULL);
        logLine([NSString stringWithFormat:
                 @"bringup sel=%u kr=0x%08x scalar=0x%llx",
                 selector, (unsigned)kr, (unsigned long long)ignored]);
    }

    uint64_t one = 1;
    scalarCount = 0;
    kr = IOConnectCallMethod(conn, 16, &one, 1, NULL, 0,
                             NULL, &scalarCount, NULL, NULL);
    logLine([NSString stringWithFormat:@"bringup sel=16 kr=0x%08x",
             (unsigned)kr]);

    scalarCount = 0;
    kr = IOConnectCallMethod(conn, 19, &one, 1, NULL, 0,
                             NULL, &scalarCount, NULL, NULL);
    logLine([NSString stringWithFormat:@"bringup sel=19 kr=0x%08x",
             (unsigned)kr]);

    uint8_t smallOut[0x10] = {0};
    size_t smallOutSize = sizeof(smallOut);
    kr = IOConnectCallMethod(conn, 24, NULL, 0, NULL, 0,
                             NULL, NULL, smallOut, &smallOutSize);
    logLine([NSString stringWithFormat:
             @"bringup sel=24 kr=0x%08x outSize=0x%zx",
             (unsigned)kr, smallOutSize]);

    uint8_t largeOut[0xc0c] = {0};
    size_t largeOutSize = sizeof(largeOut);
    kr = IOConnectCallMethod(conn, 27, NULL, 0, NULL, 0,
                             NULL, NULL, largeOut, &largeOutSize);
    logLine([NSString stringWithFormat:
             @"bringup sel=27-out kr=0x%08x outSize=0x%zx",
             (unsigned)kr, largeOutSize]);

    kr = IOConnectCallMethod(conn, 17, NULL, 0, largeOut, largeOutSize,
                             NULL, NULL, NULL, NULL);
    logLine([NSString stringWithFormat:@"bringup sel=17 kr=0x%08x",
             (unsigned)kr]);
}

static void probeIOSurfaceRange(io_connect_t conn) {
    NSDictionary *properties = @{
        @"IOSurfaceWidth": @1024,
        @"IOSurfaceHeight": @1,
        @"IOSurfaceBytesPerElement": @1,
        @"IOSurfaceBytesPerRow": @1024,
        @"IOSurfaceAllocSize": @0x4000,
    };
    IOSurfaceRef surface = IOSurfaceCreate((__bridge CFDictionaryRef)properties);
    if (!surface) {
        logLine(@"iosurface create=failed");
        return;
    }
    IOSurfaceLock(surface, 0, NULL);
    uint8_t *bytes = (uint8_t *)IOSurfaceGetBaseAddress(surface);
    size_t length = IOSurfaceGetAllocSize(surface);
    if (!bytes || length < 0x1000) {
        logLine([NSString stringWithFormat:@"iosurface base/size invalid base=%p size=0x%zx",
                 bytes, length]);
        IOSurfaceUnlock(surface, 0, NULL);
        CFRelease(surface);
        return;
    }
    memset(bytes, 0x5A, length);
    logLine([NSString stringWithFormat:@"iosurface ready base=%p size=0x%zx",
             bytes, length]);
    probeRange(conn, (vm_address_t)(uintptr_t)bytes, 0x1000, bytes);
    IOSurfaceUnlock(surface, 0, NULL);
    CFRelease(surface);
}

static void runProbe(void) {
    io_service_t service = IOServiceGetMatchingService(
        kIOMainPortDefault, IOServiceMatching("AppleCLCD2"));
    if (!service) {
        logLine(@"service=missing");
        return;
    }

    io_connect_t conn = IO_OBJECT_NULL;
    kern_return_t kr = IOServiceOpen(service, mach_task_self(), gClientType, &conn);
    IOObjectRelease(service);
    if (kr != KERN_SUCCESS) {
        logLine([NSString stringWithFormat:@"open=0x%08x", (unsigned)kr]);
        return;
    }

    bringUpDisplay(conn);

    uint8_t warmInput[16] = {0};
    uint64_t warmScalar = 0;
    uint32_t warmScalarCount = 1;
    for (uint32_t selector = 0; selector < 27; selector++) {
        (void)IOConnectCallMethod(conn, selector, NULL, 0,
                                  warmInput, sizeof(warmInput),
                                  &warmScalar, &warmScalarCount, NULL, NULL);
    }
    logLine(@"warmup selectors=0..26 complete");

    const vm_size_t allocationSize = 0x40000;
    vm_address_t region = 0;
    kr = vm_allocate(mach_task_self(), &region, allocationSize,
                     VM_FLAGS_ANYWHERE);
    if (kr != KERN_SUCCESS) {
        logLine([NSString stringWithFormat:@"vm_allocate=0x%08x", (unsigned)kr]);
        IOServiceClose(conn);
        return;
    }

    uint8_t *bytes = (uint8_t *)(uintptr_t)region;
    memset(bytes, 0xA5, (size_t)allocationSize);
    logLine([NSString stringWithFormat:
             @"ready uid=%d clientType=%u region=0x%llx size=0x%llx",
             getuid(), gClientType, (unsigned long long)region,
             (unsigned long long)allocationSize]);

    probeRange(conn, region, 0x1000, bytes);
    probeRange(conn, region + 0x4000, 0x4000, bytes + 0x4000);
    probeRange(conn, region + 0x10000, 0x10000, bytes + 0x10000);
    probeIOSurfaceRange(conn);

    kr = vm_deallocate(mach_task_self(), region, allocationSize);
    logLine([NSString stringWithFormat:@"deallocate=0x%08x", (unsigned)kr]);
    IOServiceClose(conn);
}

@interface SceneDelegate : UIResponder <UIWindowSceneDelegate>
@property(nonatomic, strong) UIWindow *window;
@end

@implementation SceneDelegate
- (void)scene:(UIScene *)scene
    willConnectToSession:(UISceneSession *)session
                 options:(UISceneConnectionOptions *)connectionOptions {
    (void)session;
    (void)connectionOptions;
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
    (void)application;
    (void)options;
    logLine(@"launched clcd2 valid caller-range probe");
    runProbe();
    dispatch_async(dispatch_get_main_queue(), ^{ exit(0); });
    return YES;
}
@end

int main(int argc, char *argv[]) {
    @autoreleasepool {
        for (int i = 1; i + 1 < argc; i++) {
            if (strcmp(argv[i], "--type") == 0) {
                unsigned long parsed = strtoul(argv[i + 1], NULL, 10);
                if (parsed <= 3) gClientType = (uint32_t)parsed;
            }
        }
        return UIApplicationMain(argc, argv, nil,
                                 NSStringFromClass([AppDelegate class]));
    }
}
