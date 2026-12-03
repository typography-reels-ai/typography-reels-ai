# Aurelle Style Pinterest Automation

A separate Pinterest workflow for Aurelle Style. It does not modify the existing video workflows.

## What it does
1. Reads product rows from `products.csv`.
2. Downloads each supplied product image and creates a branded 1000x1500 Pinterest pin graphic.
3. Builds an SEO-oriented title and description, including an affiliate disclosure.
4. In dry-run mode, saves PNGs and a report without publishing.
5. When explicitly enabled, publishes Pins through the official Pinterest API v5.

## Required GitHub Actions secrets
- `PINTEREST_ACCESS_TOKEN`: OAuth access token for the Pinterest Developer App with `pins:write` permission.
- `PINTEREST_BOARD_ID`: default target board ID (optional if every CSV row supplies `board_id`).

Never paste tokens into source files or chat. Add them under Repository → Settings → Secrets and variables → Actions → New repository secret.

## Optional GitHub Actions variable
- `AURELLE_AUTO_PUBLISH` = `true` enables the scheduled daily run to publish. If missing/false, scheduled runs are skipped safely.

## Add products
Edit `aurelle-pinterest/products.csv`. Each row needs:
- `product_name`
- `brand`
- `benefit`
- `image_url` (direct HTTPS image URL you have permission to use)
- `affiliate_url` (your verified Amazon Associates or other affiliate link)
- `board_id` (optional if the repository secret is set)
- `keywords` (optional, semicolon-separated)

Use images and product claims you are authorized to use. Verify affiliate URLs and product availability yourself; this tool does not scrape Amazon or infer sales rankings.

## Run
GitHub → Actions → Aurelle Style Pinterest → Run workflow. Keep **Publish pins** unchecked for a dry run. Inspect the generated artifact before enabling publishing.

For automatic daily publishing, add both required secrets and set repository variable `AURELLE_AUTO_PUBLISH=true`. The schedule is gated by that variable.

## Pinterest API
Publishing uses Pinterest API v5 `POST /pins` with an image payload. Your app must have the required access and scopes. Trial/sandbox apps may not make Pins public to everyone. Check your app's access level before enabling automation.
