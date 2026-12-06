# monopaints.com

Website for Altanzul “Mono” Munkhjargal, oil painter. Plain HTML and CSS, served by GitHub Pages. The main pages are written by hand; the shop pages are generated from a data file (see Shop below).

## Pages

| Page | File |
|---|---|
| Home | `index.html` |
| Portfolio | `portfolio/index.html` |
| Statement | `statement/index.html` |
| About (bio and résumé) | `about/index.html` |
| Contact | `contact/index.html` |
| Shop and one page per painting | `shop/` (generated, do not edit by hand) |

Styles are in `assets/site.css`; the portfolio viewer, the shop's sort menu and the copy-email button are in `assets/site.js`.

### Layout

Every page except the home page has the same frame: the sage header (the script wordmark with her full name beside it), then a short sage "title wall" (`<div class="title-wall">`) with the page's name (`wall-title`, or `series-title` on a series page) and, beside it, a few words (`wall-lede`) and a short line of facts (`wall-facts`). The content follows in `<div class="page">` on the plaster background, so the paintings start in the first screen, then the footer, which stays at the bottom of the window on short pages. The type grows a little on large screens.

The colors are cool, with one warm note: ochre (`--ochre` in `site.css`, the yellow of the tree in *Autumn*) marks what can be bought. It is the buy button, and the small dot before an available painting's price in the shop and before "Available" on the series pages.

## Preview locally

```bash
python3 -m http.server 8765
```

Then open http://localhost:8765.

## Add or replace a painting

1. Put the photo in `import/` and add its path to `WORKS` in `tools/build_images.py` (needs Pillow: `pip install pillow`). `import/` is ignored by git, so the original photo and its camera data are never published.
2. Run `python3 tools/build_images.py`, or `python3 tools/build_images.py <slug>` to make only that painting's copies. It writes 800px and 1600px copies to `assets/works/` and strips camera metadata such as GPS location. After that the photo can be removed from `import/`; later runs keep the copies already made.
3. In the painting's series page (`portfolio/faded-memory/index.html`, `portfolio/small-moments/index.html` or `portfolio/cityscapes/index.html`), copy an existing `<li>` block and change the file names, `width`/`height`, alt text and caption. Then update the painting count for that series in `portfolio/index.html`.

## Portfolio pages

`portfolio/index.html` lists the series: one painting, a short description and a link for each. Each series has its own page at `portfolio/<series>/index.html` with all of its paintings. A series page opens on the title wall (the series title, its description, and a line such as "5 oil paintings, 2025–2026" to update when paintings are added), then the paintings, then a link to the next series.

- **Faded Memory** hangs one large painting per row, centered. Each `<li>` has `style="--ratio: …"`, the photo's width divided by its height, so the painting can be sized by height. Two upright paintings in a row get `class="upright"` and hang side by side as a pair; their `--height` is the canvas height in inches, so they show at their real relative size.
- **Small Moments** hangs the 6 × 6 in paintings small, three to a row.
- **Cityscapes** holds paintings that are not part of another series, three to a row. An upright painting gets `class="upright"` on its `<li>`, which shows it narrower so all the canvases are at the same scale; the list is ordered so the upright ones fall in the middle column.

Under each painting's caption on a series page is a link to its page in the shop: "Available", "Available soon" or "Sold". A painting with a `story` in `data/shop.json` (the one-sentence lines Mono wrote for the Small Moments paintings) also gets that sentence under its title. `tools/build_shop.py` writes both from `data/shop.json`, so do not edit them by hand; after adding a painting to a series page, run the build to add them.

To add a series, copy one of the series folders, change the title, description and paintings, add an `<li>` for it in `portfolio/index.html`, and update the "Next series" link at the bottom of the series pages (its title and painting) so they still lead from one to the next.

## Shop

The shop is built from `data/shop.json`. Each painting has a title, size, `series` (the id of one of the series listed at the top of the file, or `null` for a painting that is not in a series), canvas `profile` and `depth_in` (for example `"Gallery"` and `"1 1/2"`), `price_usd`, a `status` (`available`; `soon`, which shows the price with "Available soon" and no buy button; `sold`; or `hidden` to leave it out of the shop) and `checkout` (`true` for a Stripe buy button, `false` for an "Email to buy" button). Two optional lines of text: `story`, a short sentence by Mono shown under the title on the painting's page and its series page, and `note`, a short fact such as an award, shown in green under the painting's facts.

Each painting in the shop hangs on a wall of the same size, sized by its canvas (bigger canvases hang bigger); its own page shows it on a larger wall the same way, with up to three more paintings from its series below. The sizing comes from `wall_style()` in `tools/build_shop.py`.

A painting's page has a second view, "Size": the painting drawn at its real size beside a person 5 ft 6 in tall, hung with its center 57 in above the floor, with its width and height marked. The buttons beside the wall switch between the two views (`assets/site.js`); without JavaScript both show. The drawing is made by `size_drawing()` in `tools/build_shop.py` from the painting's `width_in` and `height_in`, so it needs no extra image.

The shop page lists paintings that can be bought first, then "available soon", then sold. Visitors can re-sort by price or series with the "Sort by" menu (`assets/site.js`).

After any change to the data, rebuild and publish:

```bash
python3 tools/build_shop.py
```

Then commit and push. The build writes `shop/index.html`, `shop/<painting>/index.html`, `shop/thanks/index.html` (where Stripe sends a buyer after paying) and `shop/feed.csv` (a product feed that Meta's Commerce Manager can read, if an Instagram shop is set up later).

Common changes:

- **Change a price:** edit `price_usd`, run `stripe_shop.py setup --live` (below), then rebuild.
- **Mark a painting sold by hand:** set `status` to `sold`, then rebuild.
- **Add a painting:** add its images as described above, add an entry to `works` in `data/shop.json`, run the Stripe setup, then rebuild.

### Stripe

`tools/stripe_shop.py` creates one Stripe product, price and payment link per painting. Each link accepts a single payment, so an original cannot sell twice. It needs the shipping prices in `data/shop.json` (`settings.shipping.rates_usd`, one per canvas size; `0` means free shipping: the checkout still collects the address but adds no shipping charge).

The script reads the Stripe key from the `STRIPE_API_KEY` environment variable or from the macOS Keychain. To store a key in the Keychain (it asks for the key and keeps it out of files and shell history):

```bash
security add-generic-password -s monopaints-stripe-test -a stripe -w
```

Use `monopaints-stripe-live` for the live key. A restricted key is enough: write access to Products, Prices, Shipping rates and Payment Links, and read access to Checkout Sessions.

```bash
python3 tools/stripe_shop.py plan            # what would be created; needs no key
python3 tools/stripe_shop.py setup           # test mode, writes data/stripe-test.json
python3 tools/build_shop.py --test           # preview with test buy buttons; never commit this build
python3 tools/stripe_shop.py setup --live    # the real shop, writes data/stripe-live.json
python3 tools/build_shop.py                  # buy buttons now use the live links
python3 tools/stripe_shop.py sync --live     # after a sale: marks the painting sold in data/shop.json
```

After a sale the Stripe link turns itself off. Run `sync --live`, rebuild, commit and push so the page shows "Sold".

## Domain setup (Squarespace DNS)

GitHub: repository **Settings → Pages**, deploy from the `main` branch, root folder. The `CNAME` file already sets the custom domain to `monopaints.com`. Turn on **Enforce HTTPS** once GitHub has issued the certificate.

Squarespace: **Domains → monopaints.com → DNS settings**.

- Remove the Squarespace default records for `@` and `www`. Keep any MX and TXT records, since they handle email for mono@monopaints.com.
- Add four `A` records for host `@`: `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`.
- Add a `CNAME` record for host `www` pointing to `vermi.github.io`.

DNS changes can take up to a day to spread.
