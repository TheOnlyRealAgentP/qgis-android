# Qt's Android platform plugin on its own, against the prebuilt Qt: -DPLUGIN_SOURCE=.../src/plugins/platforms/android
cmake_minimum_required(VERSION 3.22)
project(qtforandroid LANGUAGES CXX)
find_package(Qt6 REQUIRED COMPONENTS Core Gui CorePrivate GuiPrivate)
file(GLOB sources ${PLUGIN_SOURCE}/*.cpp ${PLUGIN_SOURCE}/*.h)
list(FILTER sources EXCLUDE REGEX "/extract-dummy.cpp$")
add_library(qtforandroid SHARED ${sources})
set_target_properties(qtforandroid PROPERTIES AUTOMOC ON CXX_STANDARD 17 CXX_VISIBILITY_PRESET hidden
  VISIBILITY_INLINES_HIDDEN ON OUTPUT_NAME plugins_platforms_qtforandroid_${ANDROID_ABI})
target_compile_definitions(qtforandroid PRIVATE QT_PLUGIN QT_NO_JAVA_STYLE_ITERATORS VK_USE_PLATFORM_ANDROID_KHR
  $<$<CONFIG:Release>:QT_NO_DEBUG>)
target_include_directories(qtforandroid PRIVATE ${PLUGIN_SOURCE} ${ANDROID_3RDPARTY})
target_link_libraries(qtforandroid PRIVATE Qt6::Core Qt6::Gui Qt6::CorePrivate Qt6::GuiPrivate android jnigraphics log EGL)
install(TARGETS qtforandroid LIBRARY DESTINATION plugins/platforms)
