// SPDX-License-Identifier: GPL-2.0-or-later
// Sets an environment variable for the program itself. Os.setenv() in Java does the same, except on Intel devices
// (Chromebooks, emulators): there the ARM program runs translated, with a C library and an environment of its own.
#include <jni.h>
#include <stdlib.h>

JNIEXPORT void JNICALL Java_io_github_theonlyrealagentp_qtabgis_DesktopActivity_setNative(JNIEnv *env, jclass c, jstring name, jstring value)
{
  const char *n = (*env)->GetStringUTFChars(env, name, 0), *v = (*env)->GetStringUTFChars(env, value, 0);
  if (n && v)
    setenv(n, v, 1);
  if (v)
    (*env)->ReleaseStringUTFChars(env, value, v);
  if (n)
    (*env)->ReleaseStringUTFChars(env, name, n);
}
