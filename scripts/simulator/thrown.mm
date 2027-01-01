// Put into the simulator's copy of the app (DYLD_INSERT_LIBRARIES, scripts/ios_first_start.py), never into a package: writes every C++ and Objective-C exception to stderr where it is thrown,
// with its type, its words and the call stack, and says which one ended Kodi's main loop. Kodi itself only says "Exception caught on main loop. Exiting" (IOSEAGLView.mm), and by then the stack is gone.
// Addresses in the app's own program stay numbers ("app 0x..."): looking up a name among 500,000 takes too long here, atos does it afterwards.
#import <Foundation/Foundation.h>
#import <objc/objc-exception.h>
#import <objc/runtime.h>
#include <cxxabi.h>
#include <dlfcn.h>
#include <exception>
#include <execinfo.h>
#include <mach-o/dyld.h>
#include <mach-o/getsect.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <typeinfo>
#include <unistd.h>

extern "C" void real_throw(void *, std::type_info *, void (*)(void *)) __asm("___cxa_throw") __attribute__((noreturn));
extern "C" void *real_begin(void *) __asm("___cxa_begin_catch");

static uintptr_t app_from, app_to, loop_from;
static objc_exception_preprocessor before;
static thread_local char last[6000];

// What kind of record a type has. Apple's own exceptions have none (their table says 0 there), and asking typeid about them would end the app.
static const std::type_info *kind(const std::type_info *type) { return (*reinterpret_cast<const std::type_info *const *const *>(type))[-1]; }

// The words of an exception that descends from std::exception in a straight line. The compiler's own record of a class with one parent: its vtable, its name, its parent.
struct One { const void *table; const char *name; const std::type_info *parent; };
static const char *words(void *object, const std::type_info *type) {
  for (int depth = 0; object && type && depth < 12; depth++) {
    const std::type_info *record = kind(type);
    if (!record) break;
    if (!strcmp(type->name(), "St9exception")) return static_cast<std::exception *>(object)->what();
    if (strcmp(record->name(), "N10__cxxabiv120__si_class_type_infoE")) break;
    type = reinterpret_cast<const One *>(type)->parent;
  }
  return "(no words)";
}

static void plain(char *to, size_t room, const std::type_info *type) {
  int state = 1;
  char *nice = type ? abi::__cxa_demangle(type->name(), nullptr, nullptr, &state) : nullptr;
  snprintf(to, room, "%s", nice && !state ? nice : type ? type->name() : "(not C++)");
  free(nice);
}

__attribute__((noinline)) static void tell(const char *type, const char *said) {
  uint64_t thread = 0;
  pthread_threadid_np(nullptr, &thread);
  size_t at = snprintf(last, sizeof last, "[THROWN] T:%llu %s | %.600s | app at 0x%lx\n", thread, type, said ? said : "", app_from);
  for (char *c = last; c < last + at - 1; c++) if (*c == '\n' || *c == '\r') *c = ' ';
  void *frames[40];
  int count = backtrace(frames, 40);
  for (int i = 2; i < count && at < sizeof last - 400; i++) {
    uintptr_t place = reinterpret_cast<uintptr_t>(frames[i]);
    if (place >= app_from && place < app_to) at += snprintf(last + at, sizeof last - at, "[THROWN]   app 0x%lx\n", place);
    else {
      Dl_info info;
      const char *file = dladdr(frames[i], &info) && info.dli_fname ? strrchr(info.dli_fname, '/') : nullptr;
      at += snprintf(last + at, sizeof last - at, "[THROWN]   %.60s %.240s\n", file ? file + 1 : "?", file && info.dli_sname ? info.dli_sname : "?");
    }
  }
  write(2, last, at);
}

static void on_throw(void *object, std::type_info *type, void (*end)(void *)) __attribute__((noreturn));
static void on_throw(void *object, std::type_info *type, void (*end)(void *)) {
  if (kind(type)) {      // Apple's kind was told by on_objc
    char name[400];
    plain(name, sizeof name, type);
    tell(name, words(object, type));
  }
  real_throw(object, type, end);
}

static id on_objc(id thrown) {
  NSString *said = [thrown description];
  if ([thrown isKindOfClass:[NSException class]]) {
    NSException *one = thrown;
    said = [NSString stringWithFormat:@"%@: %@", one.name, one.reason];
  }
  tell(object_getClassName(thrown), said.UTF8String);
  return before ? before(thrown) : thrown;
}

static void *on_begin(void *header) {
  uintptr_t from = reinterpret_cast<uintptr_t>(__builtin_return_address(0));
  void *object = real_begin(header);
  if (loop_from && from >= loop_from && from < loop_from + 0x4000) {
    char name[400], line[1200];
    const std::type_info *type = abi::__cxa_current_exception_type();
    plain(name, sizeof name, type);
    int size = snprintf(line, sizeof line, "[ENDED IT] %s | %.600s\n[ENDED IT] the last one thrown on this thread:\n", name, type ? words(object, type) : "");
    write(2, line, size < (int)sizeof line ? size : sizeof line - 1);
    write(2, last, strlen(last));
    write(2, "[ENDED IT] over\n", 16);
  }
  return object;
}

__attribute__((used, section("__DATA,__interpose"))) static const struct { const void *ours, *theirs; } swaps[] = {
  {reinterpret_cast<const void *>(&on_throw), reinterpret_cast<const void *>(&real_throw)},
  {reinterpret_cast<const void *>(&on_begin), reinterpret_cast<const void *>(&real_begin)},
};

__attribute__((constructor)) static void ready() {
  for (uint32_t i = 0; i < _dyld_image_count(); i++) {
    auto *head = reinterpret_cast<const mach_header_64 *>(_dyld_get_image_header(i));
    unsigned long size = 0;
    if (head && head->filetype == MH_EXECUTE) {
      app_from = reinterpret_cast<uintptr_t>(getsegmentdata(head, "__TEXT", &size));
      app_to = app_from + size;
    }
  }
  Method loop = class_getInstanceMethod(objc_getClass("IOSEAGLView"), sel_registerName("runAnimation:"));
  if (loop) loop_from = reinterpret_cast<uintptr_t>(method_getImplementation(loop));
  before = objc_setExceptionPreprocessor(on_objc);
  dprintf(2, "[THROWN] watching, the main loop is %s\n", loop ? "known" : "NOT known");
}
