# Search visibility notes

Maintainer notes for the GitHub settings and the Pages site. Excluded from
the Pages build in `_config.yml`.

## Repository description (About box)

> OpenMediaVault plugin that makes idle hard disks sleep when they ignore their spindown time (WD Red and others). Never wakes a sleeping disk.

Website field: `https://nader-eloshaiker.github.io/openmediavault-spindown/`.

## Topics

`openmediavault`, `omv`, `openmediavault-plugin`, `spindown`,
`hdd-spindown`, `disk-standby`, `power-saving`, `power-management`,
`hard-drive`, `hdd`, `wd-red`, `western-digital`, `smartctl`, `hdparm`,
`nas`, `homelab`, `self-hosted`, `debian`

## Social preview

`docs/images/banner.png` (1600×840): the site's preview image
(jekyll-seo-tag og:image), GitHub's social preview and the Medium story's
header. Upload it under Settings › General › Social preview.

## Search phrases targeted

- OpenMediaVault disks not spinning down / OMV spindown not working
- WD Red not spinning down / WD Red never sleeps Linux
- hdparm spindown not working / hdparm -S ignored
- hard drive standby Linux / HDD sleep NAS
- OMV hard drive sleep / openmediavault hdd standby
- ZFS disks spin down / mergerfs disks sleep

[OMV issue #1892](https://github.com/openmediavault/openmediavault/issues/1892)
and forum threads about WD Reds that never sleep are good places for a
short reply linking the site.

## On-page setup

- Search titles and descriptions for pages whose Markdown has no front
  matter are set under `defaults` in `_config.yml`, so the files read
  cleanly on GitHub.
- Every page shares `images/banner.png` as its link preview image.
- The home page adds SoftwareApplication structured data
  (`_includes/software-jsonld.html`): free, GPL-3.0, OpenMediaVault 8.
- No visitor counter. Search Console shows search clicks and impressions.
- Icons: `favicon.svg` is the source. `favicon.ico` (16, 32, 48 px),
  `favicon-32.png` and `apple-touch-icon.png` (180 px) are rendered from it.
- `sitemap.xml` comes from jekyll-sitemap. Crawlers only read `robots.txt`
  at the domain root, which this project site doesn't have, so they don't
  find the sitemap line in the `robots.txt` that jekyll-sitemap makes. Submit
  `sitemap.xml` in Search Console instead.
- The two plugin sites link to each other where it helps a reader.
