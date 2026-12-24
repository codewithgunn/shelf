# shelf

A public home for things worth keeping, published with GitHub Pages.

    shelf add page.html --title "My page"

This commits the file and pushes it. GitHub Actions then runs the tests, builds the
site and puts it online. Adding the same title again replaces the page.

- Takes single files: HTML, Markdown (shown as plain text), text, PDF and images.
- `shelf list` shows what is published. `shelf build` makes a local copy in `_site/`.
- Tests: `python3 -m unittest discover tests`
