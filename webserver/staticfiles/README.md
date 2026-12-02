# Managing Lasair assets with Gulp

This page explains how to build the Lasair website's CSS, JavaScript, and images. It is for developers who change the front end.

## TL;DR

Install Node and npm. You do not need a global `gulp-cli`. Then run the build script from any directory:

```bash
webserver/build_static.sh
```

The script does three things:

1. `npm ci` installs the packages pinned in `webserver/staticfiles/package-lock.json`.
2. `npx --no-install gulp build` writes the built assets to `webserver/staticfiles/build/`.
3. `manage.py collectstatic --noinput --settings lasair.settings` copies them into `webserver/static/`.

To use a different Python, set `PYTHON`:

```bash
PYTHON=/path/to/python webserver/build_static.sh
```

The script never runs Git commands. It does not use `collectstatic --clear`, because `webserver/static/` holds symlinks into `/mnt/cephfs/lasair` and `--clear` would delete that data.

## Where assets live

* Put every new image, font, script, or style in `webserver/staticfiles/src/`. Put third-party files that are not npm packages in `webserver/staticfiles/vendor/`.
* `webserver/staticfiles/build/` is the output of `gulp build`. It is gitignored.
* `webserver/static/` is the output of `collectstatic` (it is `STATIC_ROOT`). It is generated and gitignored. Never commit it, and never edit files in it, because the next build overwrites them.

## Install Node and npm

On Ubuntu:

```bash
sudo apt install nodejs npm
```

On a Mac:

```bash
brew install node
```

## What Gulp does

Gulp compiles SCSS to CSS, and combines and minifies CSS and JS. Vendor JavaScript and CSS usually come from npm packages. The `package-lock.json` file pins their versions, so `npm ci` gives the same result on every machine.

To build only the Gulp half, run this in `webserver/staticfiles/`:

```bash
npm ci
npx gulp build
```

Django `collectstatic` then picks up `staticfiles/build/`. Use `webserver/build_static.sh` for the full build.

## Adding Node modules (like pip install for web assets)

If the node module can be found in the node package manager (NPM), and most can, then follow this checklist. We will use `plotly.js` as our example:

* Add the module to `package.json` dependencies and include the minimum version number (look it up on [npm](https://www.npmjs.com/package/plotly.js)).

```bash
"dependencies": {
        ...
        "plotly.js": "^2.14.0",
        ...
},
```

* Now run `npm install` in `webserver/staticfiles/`. This adds the module to `node_modules` and updates `package-lock.json`. Commit both `package.json` and `package-lock.json`, so that `npm ci` keeps working.
* In the `gulpfile.js` `concat:vendor:js` task add the path to the JS file of the package (and CSS to the `concat:vendor:css` task if needed).


```bash
// CONCAT AND MINIFY VENDOR JS - MAKE SURE ORDER IS CORRECT FOR DEPENDENCIES
gulp.task('concat:vendor:js', function() {
    return gulp.src([
            ...
            paths.src.node_modules + '/plotly.js/dist/plotly.min.js',
            ...

});
```

* Run `webserver/build_static.sh`

## Adding other Vendor Web Assets (not available as Node Modules)

To add a minified CSS or JS file that is not installed from npm, download it to the `vendor` folder of `staticfiles`. Then add it to the `concat:vendor:css` and `concat:vendor:js` tasks in `gulpfile.js`. Keep the JS files in dependency order (for example, a jQuery plugin must come after `jquery`).

* Run `webserver/build_static.sh`

## Aladin Lite

Lasair serves its own copy of Aladin Lite. It does not load it from the CDS servers, because a slow CDS response used to block every page. The file lives in a folder named after its version: `staticfiles/vendor/aladin-lite/<VERSION>/`. The `gulp build` task `copy:dist:vendor` copies that folder into `staticfiles/build/`, and `collectstatic` then produces `static/vendor/aladin-lite/<VERSION>/aladin.js`, which production serves. Do not add the file to `static/` by hand.

Aladin Lite is not on any page by default. A template that shows a sky map includes `includes/aladin_loader.html`, then calls `loadAladin(ALADIN_SRC, '#container-id').then(...)` instead of `A.init.then(...)`. `loadAladin` (in `src/js/lasair_aladin.js`) imports the file in the background. If Aladin Lite does not load within 10 seconds, it shows a message in the container that asks the user to reload, and the rest of the page keeps working. Templates that use it today: `index.html`, `includes/widgets/widget_mma_watchmap_header.html` and `includes/widgets/widget_object_aladin_full_cds.script` / `widget_object_aladin_no_cds.script` (object page, chosen by the `ALADIN_NO_CDS` setting).

To upgrade Aladin Lite, take the `dist/aladin.js` file from the npm package. It is an ES module with the WebAssembly code included, so no other file is needed:

```bash
VERSION=3.8.1
curl -sL "https://registry.npmjs.org/aladin-lite/-/aladin-lite-${VERSION}.tgz" | tar -xz
mkdir -p vendor/aladin-lite/${VERSION}
cp package/dist/aladin.js package/LICENSE vendor/aladin-lite/${VERSION}/
rm -rf package
```

Run these commands in `webserver/staticfiles/`. Then change the version in `ALADIN_SRC` in `webserver/lasair/templates/includes/aladin_loader.html`, and run `webserver/build_static.sh`, and check the home page and an MMA watchmap page.
