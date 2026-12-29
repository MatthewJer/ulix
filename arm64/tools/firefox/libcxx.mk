# LLVM's C++ library for Firefox: like ../../libc/libcxx.mk (where the lists and flags are explained), but with threads and as position independent code, because most of
# Firefox is one large shared library. Compiled with the same clang as Firefox. make -f libcxx.mk OUT=directory
HERE  := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
LLVM   = $(HERE)/../../../third_party/llvm-project
CC     = $(HERE)/ulix-clang
CXX    = $(HERE)/ulix-clang++
CXX_SRC = algorithm any atomic barrier bind call_once charconv chrono condition_variable condition_variable_destructor error_category exception expected functional future hash memory \
          memory_resource mutex mutex_destructor new_handler new_helpers optional print random random_shuffle ryu/d2fixed ryu/d2s ryu/f2s shared_mutex stdexcept string system_error thread \
          typeinfo valarray variant vector verbose_abort fstream ios ios.instantiations iostream locale ostream regex strstream \
          filesystem/directory_entry filesystem/directory_iterator filesystem/filesystem_clock filesystem/filesystem_error filesystem/operations filesystem/path
ABI_SRC = abort_message cxa_aux_runtime cxa_default_handlers cxa_demangle cxa_exception cxa_exception_storage cxa_guard cxa_handlers cxa_personality cxa_thread_atexit cxa_vector \
          cxa_virtual fallback_malloc private_typeinfo stdlib_exception stdlib_new_delete stdlib_stdexcept stdlib_typeinfo
FLAGS   = -D_GNU_SOURCE -O2 -fPIC -w -funwind-tables
CXXFLAGS_ = $(FLAGS) -std=c++23 -I$(LLVM)/libcxx/src -I$(LLVM)/libcxxabi/include -I$(LLVM)/libcxxabi/src -I$(LLVM)/libunwind/include -I$(LLVM)/libc \
          -D_LIBCPP_BUILDING_LIBRARY -DLIBCXX_BUILDING_LIBCXXABI -D_LIBCXXABI_BUILDING_LIBRARY -D_LIBCPP_HAS_NO_PRAGMA_SYSTEM_HEADER
UNWIND  = $(FLAGS) -I$(LLVM)/libunwind/include -D_LIBUNWIND_IS_NATIVE_ONLY -D_LIBUNWIND_USE_DLADDR=0 -fno-exceptions

all: $(OUT)/lib/libc++.a $(OUT)/lib/libunwind.a

$(OUT)/include/__config_site: $(HERE)/../../libc/libcxx_config_site.h $(HERE)/libcxx.mk
	mkdir -p $(OUT)/include $(OUT)/lib $(OUT)/obj/ryu $(OUT)/obj/filesystem
	sed -e 's/\(_LIBCPP_HAS_THREADS\) 0/\1 1/' -e 's/\(_LIBCPP_HAS_THREAD_API_PTHREAD\) 0/\1 1/' -e 's/\(_LIBCPP_HAS_RANDOM_DEVICE\) 0/\1 1/' \
	    -e 's/\(_LIBCPP_HAS_FILESYSTEM\) 0.*/\1 1/' $< > $@
	cp $(LLVM)/libcxx/vendor/llvm/default_assertion_handler.in $(OUT)/include/__assertion_handler
$(OUT)/obj/%.o: $(LLVM)/libcxx/src/%.cpp $(OUT)/include/__config_site
	$(CXX) $(CXXFLAGS_) -c -o $@ $<
$(OUT)/obj/abi-%.o: $(LLVM)/libcxxabi/src/%.cpp $(OUT)/include/__config_site
	$(CXX) $(CXXFLAGS_) -c -o $@ $<
$(OUT)/obj/unw-%.o: $(LLVM)/libunwind/src/%.c $(OUT)/include/__config_site
	$(CC) $(UNWIND) -c -o $@ $<
$(OUT)/obj/unw-%.o: $(LLVM)/libunwind/src/%.cpp $(OUT)/include/__config_site
	$(CXX) $(UNWIND) -std=c++17 -fno-rtti -c -o $@ $<
$(OUT)/obj/unw-%.o: $(LLVM)/libunwind/src/%.S $(OUT)/include/__config_site
	$(CC) $(UNWIND) -c -o $@ $<
$(OUT)/lib/libc++.a: $(CXX_SRC:%=$(OUT)/obj/%.o) $(ABI_SRC:%=$(OUT)/obj/abi-%.o)
	rm -f $@
	aarch64-elf-ar rcs $@ $^
$(OUT)/lib/libunwind.a: $(patsubst %,$(OUT)/obj/unw-%.o,UnwindLevel1 UnwindLevel1-gcc-ext libunwind UnwindRegistersRestore UnwindRegistersSave)
	rm -f $@
	aarch64-elf-ar rcs $@ $^
