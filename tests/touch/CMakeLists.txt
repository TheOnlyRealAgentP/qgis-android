# The touch code on its own, with stand-ins for the QGIS map classes, driven by real Qt touch events.
cmake_minimum_required(VERSION 3.22)
project(touchtest LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_AUTOMOC ON)
find_package(Qt6 REQUIRED COMPONENTS Widgets Test)
set(gui ${CMAKE_SOURCE_DIR}/../../qgis-additions/src/gui)
add_executable(touchtest test_touch.cpp ${gui}/qgstouchmode.cpp ${gui}/qgstouchmode.h stubs/qgsmapcanvas.h stubs/qgslayoutview.h
  stubs/qgsmodelgraphicsview.h stubs/qgsplotcanvas.h stubs/qgsoptionsdialogbase.h)
target_include_directories(touchtest PRIVATE stubs ${gui})
target_link_libraries(touchtest PRIVATE Qt6::Widgets Qt6::Test)
enable_testing()
add_test(NAME touch COMMAND touchtest)
set_tests_properties(touch PROPERTIES ENVIRONMENT QT_QPA_PLATFORM=offscreen)
