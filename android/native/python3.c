/* python3 for the app: Android only starts programs that came inside the APK, so a script can't start itself.
 *
 *   python3 ...                    the normal Python command line, for plugins that start one (sys.executable)
 *   gdal_merge / gdal_merge.py ... GDAL's Python tools. Install.java links these names to this program; the name
 *                                  it was started with says which module of osgeo_utils to run.
 */
#include <libgen.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int Py_BytesMain(int argc, char **argv);   /* from libpython; the app has set PYTHONHOME and LD_LIBRARY_PATH */

int main(int argc, char **argv)
{
  char *name = basename(argv[0]);
  if (strncmp(name, "python", 6) == 0)
    return Py_BytesMain(argc, argv);

  char module[128];
  snprintf(module, sizeof module, "osgeo_utils.%s", name);
  char *ending = strrchr(module, '.');
  if (strcmp(ending, ".py") == 0)
    *ending = 0;

  /* NAME args... -> NAME -P -m osgeo_utils.NAME args...     (-P: don't pick up modules from the current folder) */
  char **args = calloc(argc + 4, sizeof *args);
  if (!args)
    return 1;
  args[0] = argv[0];
  args[1] = "-P";
  args[2] = "-m";
  args[3] = module;
  memcpy(args + 4, argv + 1, (argc - 1) * sizeof *args);
  return Py_BytesMain(argc + 3, args);
}
