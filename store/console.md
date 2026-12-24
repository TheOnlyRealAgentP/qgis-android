# Google Play Console: what goes where

Both apps get the same answers. Texts come from `listing/`, pictures from `graphics/` and `screens/`.

| Page | Answer |
|---|---|
| App or game, price | App, free |
| Category, tags | Productivity; Maps & navigation, Productivity, Tools |
| Website | The source repository |
| Privacy policy | `qtabgis/privacy.html` on the developer's website |
| App access | All parts work without an account |
| Ads | None |
| Content rating | Contact: the developer's public address. All Other App Types. Online content: **Yes** (QGIS news on the welcome page, plugin catalog), and in it no violence, sexuality, language or drugs. Everything else **No**. Result: all ages |
| Target age | 18 and over. It is a professional tool, not aimed at children |
| News, government, health, finance | None of them |
| Advertising ID | Not used |

## Data safety

Google asks what the app sends off the device to the developer or to others working for the developer: nothing. Map
servers get requests because the user added that layer, which Google counts as the user's own action.

| Question | Answer |
|---|---|
| Does the app collect or share any of the required data types? | No |

## All files access (`MANAGE_EXTERNAL_STORAGE`)

Core purpose: **file management of documents** (project files that refer to other files by path).

The form (App content, "All files access permission") appears once a package is uploaded. Usage: **Core functionality** only.
The video link is optional. Each text may have 500 characters.

**Feature that needs it:**

> Opening and saving GIS projects (document and file management). A project (.qgz) lists, by path, the rasters, GeoPackages,
> shapefiles with .shx, .dbf and .prj parts, styles and pictures it uses, often in several folders or on an SD card. The user
> picks a project, and qTabGIS opens and edits all of these files where they are. The Browser panel shows folders and GIS files
> so the user can find, add and manage data. The permission is optional, and files are never uploaded.

**Technical reason:**

> GDAL, SQLite/SpatiaLite and other native libraries read and write by real file path and need neighboring files beside it:
> .shx, .dbf, .prj, world files, indexes, SQLite journals. The Storage Access Framework gives content links to one picked
> document or folder, which these libraries can't open, and paths saved in a project would stop working. The Media Store
> doesn't cover GIS formats. Copying data into the app isn't practical: rasters are often many GB and shared with other programs.

## Location

Used only in the foreground, while the GPS panel is on, to show the position on the map and record points.
