cmake_minimum_required(VERSION 3.10)
project(iris_stonefish VERSION 0.2.0)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

find_package(ament_cmake REQUIRED)
find_package(Stonefish REQUIRED 1.6.1)

# Prints mass, CG, CB, inertia and per-part placement of every robot link in a scenario.
# Usage: ros2 run iris_stonefish iris_mass_properties <data dir>/ <scenario.scn> [max parts]
add_executable(iris_mass_properties tools/iris_mass_properties.cpp)
target_compile_features(iris_mass_properties PUBLIC cxx_std_17)
target_link_libraries(iris_mass_properties Stonefish::Stonefish)
install(TARGETS iris_mass_properties DESTINATION lib/${PROJECT_NAME})

# Install launch and scenario files
install(DIRECTORY
  launch
  scenarios
  urdf
  DESTINATION share/${PROJECT_NAME}
)

install(
  DIRECTORY data/
  DESTINATION share/${PROJECT_NAME}/data
)

# Terrain generator and its hillshade preview. Not run at build time: the heightmap it
# produces (data/terrain_100m.png) is version controlled, because regenerating it is a
# deliberate act that changes the scene. Run it by hand after editing the generator:
#   ros2 run iris_stonefish make_wreck_terrain.py
install(PROGRAMS
  tools/make_wreck_terrain.py
  tools/preview_terrain.py
  DESTINATION lib/${PROJECT_NAME}
)

ament_package()
