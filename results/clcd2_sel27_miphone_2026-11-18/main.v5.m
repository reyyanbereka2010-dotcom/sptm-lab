// One-shot replay of the confirmed AppleCLCD2 selector-27 panic on MiPhone.
#import <UIKit/UIKit.h>
#import <IOKit/IOKitLib.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void mark(const char *message) {
    puts(message);
    fflush(stdout);
    NSString *documents = NSSearchPathForDirectoriesInDomains(NSDocumentDirectory, NSUserDomainMask, YES).firstObject;
    NSString *path = [documents stringByAppendingPathComponent:@"clcd2-trigger.log"];
    FILE *f = fopen(path.fileSystemRepresentation, "a");
    if (!f) return;
    fprintf(f, "%s\n", message);
    fflush(f);
    fsync(fileno(f));
    fclose(f);
}

static void triggerOnce(void) {
    mark("stage=service_lookup");
    io_service_t service = IOServiceGetMatchingService(kIOMainPortDefault,
                                                        IOServiceMatching("AppleCLCD2"));
    if (!service) {
        mark("abort: AppleCLCD2 service unavailable");
        return;
    }

    io_connect_t conn = IO_OBJECT_NULL;
    mark("stage=open_type0");
    kern_return_t kr = IOServiceOpen(service, mach_task_self(), 0, &conn);
    IOObjectRelease(service);
    if (kr != KERN_SUCCESS) {
        char msg[96]; snprintf(msg, sizeof(msg), "abort: IOServiceOpen=0x%08x", kr);
        mark(msg);
        return;
    }

    uint8_t warmInput[16] = {0};
    mark("stage=warmup_0_26");
    for (uint32_t sel = 0; sel < 27; sel++) {
        uint64_t warmOutScalar = 0;
        uint32_t warmOutCount = 1;
        (void)IOConnectCallMethod(conn, sel, NULL, 0,
                                  warmInput, sizeof(warmInput),
                                  &warmOutScalar, &warmOutCount, NULL, NULL);
    }

    uint8_t input[16] = {0};
    uint64_t outScalar = 0;
    uint32_t outScalarCount = 1;
    mark("stage=immediately_before_sel27");
    mark("firing selector=27 structInputSize=16 scalarOutputCount=1 input=zero16");
    kr = IOConnectCallMethod(conn, 27, NULL, 0,
                             input, sizeof(input),
                             &outScalar, &outScalarCount, NULL, NULL);

    char msg[128];
    snprintf(msg, sizeof(msg), "returned: selector=27 kr=0x%08x outCount=%u", kr, outScalarCount);
    mark(msg);
    IOServiceClose(conn);
}

@interface SceneDelegate : UIResponder <UIWindowSceneDelegate>
@property (nonatomic, strong) UIWindow *window;
@end

@implementation SceneDelegate
- (void)scene:(UIScene *)scene willConnectToSession:(UISceneSession *)session
      options:(UISceneConnectionOptions *)connectionOptions {
    (void)session;
    (void)connectionOptions;
    if (![scene isKindOfClass:[UIWindowScene class]]) return;
    self.window = [[UIWindow alloc] initWithWindowScene:(UIWindowScene *)scene];
    UIViewController *root = [UIViewController new];
    root.view.backgroundColor = UIColor.blackColor;
    self.window.rootViewController = root;
    [self.window makeKeyAndVisible];
}
@end

@interface AppDelegate : UIResponder <UIApplicationDelegate>
@end

@implementation AppDelegate
- (BOOL)application:(UIApplication *)application didFinishLaunchingWithOptions:(NSDictionary *)options {
    (void)application;
    (void)options;
    mark("launched: clcd2 sel27 one-shot replay v5");
    triggerOnce();
    dispatch_async(dispatch_get_main_queue(), ^{ exit(0); });
    return YES;
}
@end

int main(int argc, char *argv[]) {
    @autoreleasepool {
        return UIApplicationMain(argc, argv, nil, NSStringFromClass([AppDelegate class]));
    }
}
