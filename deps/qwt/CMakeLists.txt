# Builds the Qwt that QGIS 4 carries in external/ as a shared library, for the LTS, which expects one installed.
cmake_minimum_required(VERSION 3.22)
project(qwt CXX)
find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets Concurrent Svg OpenGL OpenGLWidgets PrintSupport)
set(CMAKE_AUTOMOC ON)
file(GLOB sources ${QWT_SOURCE}/*.cpp ${QWT_SOURCE}/*.h)
list(FILTER sources EXCLUDE REGEX "qwt_plot_glcanvas")   # needs Qt 5; QGIS leaves it out too
file(GLOB headers ${QWT_SOURCE}/*.h)
add_library(qwt SHARED ${sources})
set_target_properties(qwt PROPERTIES OUTPUT_NAME qwt SUFFIX .so)
target_include_directories(qwt PUBLIC ${QWT_SOURCE})
target_link_libraries(qwt PUBLIC Qt6::Core Qt6::Gui Qt6::Widgets Qt6::Concurrent Qt6::Svg Qt6::OpenGL Qt6::OpenGLWidgets Qt6::PrintSupport)
install(TARGETS qwt DESTINATION lib)
install(FILES ${headers} DESTINATION include/qwt)
