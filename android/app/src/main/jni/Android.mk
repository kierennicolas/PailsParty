# Pail's Party: the native half of the Android app.
# platform.c stands in for RISC OS and includes the game itself,
# riscos/!PailsParty/c/main, exactly as the Acorn compiles it.
LOCAL_PATH := $(call my-dir)

include $(CLEAR_VARS)
LOCAL_MODULE     := pailsparty
LOCAL_SRC_FILES  := platform.c
LOCAL_C_INCLUDES := $(LOCAL_PATH)
LOCAL_CFLAGS     := -O2 -fwrapv -fno-strict-aliasing \
                    -Wno-pointer-to-int-cast -Wno-int-to-pointer-cast \
                    -Wno-unused-function
LOCAL_LDLIBS     := -llog -ljnigraphics -lm
LOCAL_LDFLAGS    := -Wl,-z,max-page-size=16384
LOCAL_DISABLE_FORMAT_STRING_CHECKS := true
include $(BUILD_SHARED_LIBRARY)
