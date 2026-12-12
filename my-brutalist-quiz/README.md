# My Brutalist Quiz — Full Package (Option A + 30s Timer)

This package contains the folder structure, an `index.html` wired to **12 levels**, random **20-question** runs, **5 points per correct answer**, end-of-level **rank**, and a **30-second timer per question**. If time runs out, it counts as wrong and the correct answer is highlighted.

## Structure
```
my-brutalist-quiz-full/
├─ index.html
└─ assets/
   ├─ level1/   ← put your level 1 images here (e.g., 001.jpg, 002.jpg, ...)
   ├─ level2/
   ├─ ...
   └─ level12/
```
> The `.keep` files are placeholders so empty folders are preserved in the zip; you may delete them after adding images.

## How to use
1. Drop your images into the corresponding `assets/levelX/` folder.
2. Open `index.html` and add your questions inside the `QUESTION_BANK` for each level. Example:
```js
{ img: 'assets/level1/001.jpg',
  text: 'What building is this?',
  answers: ['Torres Blancas','Barbican','Genex Tower','Trellick Tower'],
  correctIndex: 0
}
```
3. Open `index.html` in your browser.

## Notes
- The timer is set to **30 seconds** for every question. When it reaches zero, the question is marked as **wrong** and the correct option is highlighted. The **Next** button becomes available.
- Score formula: **+5 points** for each correct answer (max 100 per level).
- Ranks shown on the results screen:
  - 0–49: *Brutalism Novice*
  - 50–59: *Brutalism Aficionado*
  - 60–79: *Brutalism Master*
  - 80–89: *Brutalism Expert*
  - 90–100: *Brutalism Super‑Expert*
