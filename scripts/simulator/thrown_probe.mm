// Proves thrown.mm in the simulator before the app is started with it: three exceptions as Kodi can throw them, each caught the way Kodi's main loop does (a class and a method of the same name).
#import <Foundation/Foundation.h>
#include <stdexcept>
#include <string>

@interface IOSEAGLView : NSObject
- (void)runAnimation:(id)which;
@end

@implementation IOSEAGLView
- (void)runAnimation:(id)which {
  try {
    switch ([which intValue]) {
      case 0: throw std::runtime_error("probe: thrown here");
      case 1: printf("%d", std::stoi("probe"));      // thrown inside Apple's library
      case 2: [NSException raise:@"Probe" format:@"probe: Apple's kind"];
    }
  } catch (...) {
  }
}
@end

int main() {
  for (int i = 0; i < 3; i++) [[IOSEAGLView new] runAnimation:@(i)];
  return 0;
}
