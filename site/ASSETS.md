# Assets Needed

This file tracks visual assets needed for the website. Until real assets are created,
the site uses CSS-only effects and placeholder text.

## Priority: High

### Screenshots (`img/screenshot-*.webp`, from a demo profile with invented caches; the cache detail shows GC9QYQZ with its final on purpose, as an easter egg)
- [x] Cache list, list with map, map with a drawn area, cache detail, event calendar, bulk logging
- [x] Filter dialog, route and itinerary (demo profile)
- [x] Dashboard, statistics, D/T tables, maps of finds, Adventure Labs, trackables (real data; locations rounded, home tags renamed, tracking codes and other cachers' names removed)
- [ ] Import/progress — background task progress UI

**Guidelines:**
- Resolution: at least 1200px wide
- Format: PNG or WebP
- Show realistic data (no personally identifiable info)
- Dark theme screenshots preferred (matches site theme)

### Logo
- [x] Primary logo (`logo-light.svg`, `logo-dark.svg`)
- [x] Icon only (`logo.svg`)
- [x] Illustrations: `fox-in-box-dark.svg` (hero), `fox-headfirst-dark.svg` (404)

Colours: fox `#E9752B`, cream `#FFF5E8`, ink `#1E2430`, box green `#2F7556`, sand `#F6DDB6`.
Sources: `artwork/gc-fox-logo/`.

## Priority: Medium

### Hero Illustration
- [ ] Cave-to-landscape illustration for hero section
- [ ] Alternative: animated SVG of the cave portal concept

### Social Preview / OG Image
- [ ] Open Graph image (1200x630px) for social media sharing
- [ ] Should include logo, tagline, and key visual

### Feature Icons
- [ ] Replace emoji placeholders with custom SVG icons
- [ ] Style: outlined, monochrome green or white
- [ ] Set of 6 icons matching feature cards

## Priority: Low

### Decorative Elements
- [ ] Topographic line SVG pattern (currently CSS-generated)
- [ ] Cave rock texture for dark sections
- [ ] Subtle background patterns

### Documentation
- [ ] Diagram: GSAK → gc-fox data migration flow
- [ ] Diagram: Architecture overview
- [ ] Screenshots for doc pages

## File Naming Convention

```
img/
  logo/
    logo-full-dark.svg
    logo-full-light.svg
    logo-icon.svg
    favicon.ico
  screenshots/
    cache-list.png
    map-view.png
    cache-detail.png
    import-progress.png
  hero/
    cave-hero.svg
    cave-hero.png
  social/
    og-image.png
  icons/
    feature-import.svg
    feature-tags.svg
    feature-map.svg
    feature-filter.svg
    feature-migrate.svg
    feature-plugins.svg
```

## Design Notes

- All icons should work at 24px, 48px, and 96px sizes
- Screenshots should be cropped to 16:10 aspect ratio
- Use consistent drop shadows on screenshots
- Maintain the "cave to landscape" theme — dark frames, green accents
