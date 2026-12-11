# My Brutalist Map

This is the GitHub-ready version of **My Brutalist Map**. The design, map logic
and building catalogue are separated so that the project can grow without
turning `index.html` into an unmanageable file.

## The important idea

The Excel workbook is the **master source**. You edit the buildings there and
run one updater; the updater validates every row and rebuilds the public data
file used by the map.

You do **not** add buildings by editing `index.html`.

| Part | Purpose | Edited by hand? |
|---|---|---:|
| `index.html` | Structure of the home page | Only for a design change |
| `assets/css/styles.css` | Visual appearance | Only for a design change |
| `assets/js/app.js` | Map, filters and search behaviour | Only for a functional change |
| `assets/data/buildings-data.js` | Public list of buildings | No; generated from Excel |
| `private/Control_def.xlsx` | Private master catalogue | Yes |
| `buildings/…/index.html` | Detailed pages for selected buildings | Yes, when a page is prepared |

This is what “having the buildings in a separate file” means: the home page
loads a catalogue generated from Excel instead of containing hundreds of
building records inside its own code.

## Updating the map after adding buildings

### Windows — easiest method

1. Edit the Excel workbook normally.
2. Save it as `private/Control_def.xlsx`, replacing the previous version.
3. Double-click `actualizar_web.bat`.
4. Wait for the message `Website updated successfully`.
5. Double-click `previsualizar_web.bat` to inspect the site at
   <http://localhost:8000>.

The updater reads every non-empty row whose **Name** is present in column K.
There is no fixed maximum number of buildings.

The first run may install the small Python library needed to read Excel. If
Windows does not recognise Python, install Python 3 from
<https://www.python.org/downloads/> and enable **Add Python to PATH** during
installation.

### macOS or Linux

Run:

```bash
./actualizar_web.sh
./previsualizar_web.sh
```

If needed, first make both files executable:

```bash
chmod +x actualizar_web.sh previsualizar_web.sh
```

## What the updater checks

Before publishing data, it checks:

- required fields such as name, year, country, city, type and condition;
- coordinates and their valid ranges;
- the `YYYY-CCC-NNNN` code format;
- duplicate final codes;
- duplicate coordinates;
- references to detailed pages that have not yet been added.

If a serious error is found, the old public data file is left untouched and
the row number is shown in the terminal.

### Current warning in the supplied workbook

Rows 104–113 contain Lithuanian buildings. Their country code in column H is
correct (`LTU`), but column C still contains `LVA`. The exporter safely
normalises their public codes to `LTU`, so the website is correct and unique.
For a completely clean master workbook, change `LVA` to `LTU` in cells
`C104:C113` when you next edit the Excel file.

## Detailed building pages

The catalogue and a building page are different things:

- Every Excel row can appear as a pin and in the search results.
- Only buildings marked `Vinculado` in column T receive an **Explore this
  building** link.
- That link points to `buildings/CODE/index.html`.

For example, the page for code `1968-USA-0001` is:

```text
buildings/
└── 1968-USA-0001/
    ├── index.html
    └── images/
        ├── exterior-01.jpg
        └── detail-01.jpg
```

This keeps each photographic essay independent. The starter project includes
simple working pages for the four records already marked `Vinculado`; replace
those pages with the full versions when available.

## Publishing with GitHub Pages

The safest first publication route is a public GitHub repository with GitHub
Pages. GitHub hosts this kind of static website free of charge.

### Option A — GitHub Desktop (recommended for a visual workflow)

1. Create a GitHub account and install
   [GitHub Desktop](https://desktop.github.com/).
2. In GitHub Desktop choose **File → Add local repository** and select this
   folder. If asked, create a repository here.
3. Publish it as a new repository called, for example,
   `my-brutalist-map`.
4. On GitHub open the repository and go to **Settings → Pages**.
5. Under **Build and deployment**, choose **Deploy from a branch**.
6. Select branch `main`, folder `/ (root)`, and save.

After a few minutes the site will normally be available at:

```text
https://YOUR-USERNAME.github.io/my-brutalist-map/
```

### Option B — command line

Create an empty repository on GitHub, then run these commands inside this
folder, replacing the example URL with your own:

```bash
git init
git add .
git commit -m "Publish My Brutalist Map"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/my-brutalist-map.git
git push -u origin main
```

Then activate GitHub Pages using steps 4–6 above.

### Important privacy check

The `private` Excel folder is protected by `.gitignore`, so Git does not upload
the workbook. Before the first push, check that `private/Control_def.xlsx` is
not listed among the files to be committed. The generated
`assets/data/buildings-data.js` is intended to be public.

## Publishing later updates

After editing Excel and running the updater, publish the change with GitHub
Desktop, or run:

```bash
git add assets/data/buildings-data.js
git commit -m "Update building catalogue"
git push
```

If the update also includes a new detailed page, add its folder too:

```bash
git add assets/data/buildings-data.js buildings/
git commit -m "Add new building pages"
git push
```

GitHub Pages republishes the site automatically after each push.

## Project structure

```text
my-brutalist-map-github/
├── index.html
├── about.html
├── exhibitions.html
├── shop.html
├── 404.html
├── assets/
│   ├── css/styles.css
│   ├── data/buildings-data.js
│   └── js/app.js
├── buildings/
├── my-brutalist-quiz/
├── private/Control_def.xlsx
├── tools/export_buildings.py
├── actualizar_web.bat
└── previsualizar_web.bat
```

## Notes

- The site is static: no database or paid server is required at this stage.
- `index.html` also works when opened directly, but the included local preview
  gives a more reliable test and closely matches GitHub Pages.
- The base map is supplied by OpenStreetMap and therefore needs an internet
  connection.
- Replace the starter `about.html`, `exhibitions.html`, `shop.html` and quiz
  page with the existing full project pages when they are ready.
My Brutalist Map website.
