# Google Play Console: what goes where

Both apps get the same answers. Texts come from `listing/`, pictures from `graphics/` and `screens/`.

| Page | Answer |
|---|---|
| App or game, price | App, free |
| Category, tags | Productivity; maps, tools |
| Website | The source repository |
| Privacy policy | `qtabgis/privacy.html` on the developer's website |
| App access | All parts work without an account |
| Ads | None |
| Content rating | Reference, news or educational app. No violence, sexuality, language, drugs or gambling. No contact between users. No sharing of location with others. No purchases |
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

> qTabGIS is the QGIS desktop application. A QGIS project (.qgz) stores the paths of the data it uses: rasters, GeoPackages,
> shapefiles with their .shx, .dbf and .prj parts, styles and pictures, often in several folders and on an SD card. Opening
> one project means opening all those files directly by path, and libraries such as GDAL and SQLite need real file paths with
> neighboring files beside them (journals, indexes, world files). The Storage Access Framework gives access to one picked
> document or folder at a time through content links, which these libraries can't open, and MediaStore doesn't cover GIS
> formats. The permission is optional: people who say no can still work in the app's own folder. Files are never uploaded.

## Location

Used only in the foreground, while the GPS panel is on, to show the position on the map and record points.
