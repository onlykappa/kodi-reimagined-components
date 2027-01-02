// A tiny app around KodiGlassBar, for pictures in Apple's simulator (look.py). Not part of Kodi and never shipped.
// It loads the bar as Kodi does (dlopen, dlsym). Words behind its name: -tabs a,b,c -select 2 -light 1 -fill 8E44E0 -word FFFFFF -search 1
#import <UIKit/UIKit.h>
#import <dlfcn.h>

@interface Page : UIView
@property (nonatomic) BOOL light;
@end

@implementation Page
// Coloured cards, so that the glass has something behind it.
- (void)drawRect:(CGRect)rect {
    [(self.light ? UIColor.whiteColor : UIColor.blackColor) setFill];
    UIRectFill(self.bounds);
    CGFloat wide = (self.bounds.size.width - 56) / 3, high = wide * 1.5;
    for (int n = 0; 70 + (n / 3) * (high + 14) < self.bounds.size.height; n++) {
        [[UIColor colorWithHue:fmod(n * 0.13, 1) saturation:0.65 brightness:0.8 alpha:1] setFill];
        [[UIBezierPath bezierPathWithRoundedRect:CGRectMake(14 + (n % 3) * (wide + 14), 70 + (n / 3) * (high + 14), wide, high) cornerRadius:12] fill];
    }
}
@end

@interface Upright : UIViewController
@end
@implementation Upright
- (UIInterfaceOrientationMask)supportedInterfaceOrientations { return UIInterfaceOrientationMaskPortrait; }
- (BOOL)prefersStatusBarHidden { return YES; }
@end

@interface Host : UIResponder <UIApplicationDelegate>
@property (nonatomic, strong) UIWindow *window;
@end

@implementation Host
- (BOOL)application:(UIApplication *)app didFinishLaunchingWithOptions:(NSDictionary *)options {
    NSUserDefaults *asked = NSUserDefaults.standardUserDefaults;
    BOOL light = [asked boolForKey:@"light"];
    Page *page = [Page new];
    page.light = light;
    page.contentMode = UIViewContentModeRedraw;
    Upright *root = [Upright new];
    root.view = page;
    self.window = [[UIWindow alloc] initWithFrame:UIScreen.mainScreen.bounds];
    self.window.rootViewController = root;
    [self.window makeKeyAndVisible];

    NSString *path = [NSBundle.mainBundle.privateFrameworksPath stringByAppendingPathComponent:@"KodiGlassBar.framework/KodiGlassBar"];
    void *lib = dlopen(path.UTF8String, RTLD_NOW);
    if (!lib) { printf("NO BAR: %s\n", dlerror()); fflush(stdout); return YES; }
    int (*setTabs)(const char *) = dlsym(lib, "kodi_glassbar_set_tabs");
    int (*knows)(const char *) = dlsym(lib, "kodi_glassbar_knows");
    int (*owner)(void) = dlsym(lib, "kodi_glassbar_native_owner");
    int (*systemLook)(void) = dlsym(lib, "kodi_look_system");
    void (*claim)(int) = dlsym(lib, "kodi_glassbar_set_native_owner");
    void (*setLook)(int, const char *, const char *) = dlsym(lib, "kodi_glassbar_set_look");
    void (*choose)(int) = dlsym(lib, "kodi_glassbar_select");
    void (*show)(int) = dlsym(lib, "kodi_glassbar_show");
    void (*search)(int) = dlsym(lib, "kodi_search_show");
    void (*type)(int) = dlsym(lib, "kodi_search_focus");
    if (!setTabs || !knows || !owner || !systemLook || !claim || !setLook || !choose || !show || !search || !type) { printf("NO BAR: a call is missing\n"); fflush(stdout); return YES; }
    claim(2);
    int tabs = setTabs(([asked stringForKey:@"tabs"] ?: @"").UTF8String);
    // Without a colour or light nothing is told: the bar as an app of today has it.
    if (light || [asked stringForKey:@"fill"])
        setLook(light, ([asked stringForKey:@"fill"] ?: @"").UTF8String, ([asked stringForKey:@"word"] ?: @"").UTF8String);
    choose((int)[asked integerForKey:@"select"]);
    show(1);
    if ([asked boolForKey:@"search"]) { search(1); type(1); }
    printf("iOS %s glass %d owner %d anime %d tabs %d\n", UIDevice.currentDevice.systemVersion.UTF8String, NSClassFromString(@"UIGlassEffect") != nil, owner(), knows("anime"), tabs);
    fflush(stdout);
    [NSTimer scheduledTimerWithTimeInterval:1 repeats:YES block:^(NSTimer *timer) {
        printf("system %d window %ld\n", systemLook(), (long)self.window.traitCollection.userInterfaceStyle);
        fflush(stdout);
    }];
    return YES;
}
@end

int main(int argc, char **argv) {
    @autoreleasepool { return UIApplicationMain(argc, argv, nil, NSStringFromClass(Host.class)); }
}
