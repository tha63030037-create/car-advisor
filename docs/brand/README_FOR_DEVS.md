# KUI CAR — Brand Asset Handoff
Version: 2.0 (working brand system)

## Brand
- Brand: KUI CAR (คุยคาร์)
- Product: AI Car Advisor
- Tagline: Your Vibe. Your Ride.
- Key message: We don't just know cars. We understand you.
- Mascot: VROOMI (ROOM), male fox in the purple bear hoodie.

## Package contents
1. `01_Brand_Guidelines/` — PDF brand guidelines.
2. `02_Logo_Package/SVG/` — editable vector logo assets.
3. `02_Logo_Package/PNG/` — raster exports for quick use.
4. `03_Brand_Assets/` — mascot reference, turnaround sheet, color palette.
5. `04_Developer_Handoff/` — CSS variables, JSON tokens, integration notes.
6. `05_Reference_Boards/` — generated concept boards for visual reference only.

## Recommended logo use
- Primary horizontal logo: website header, documents, partner presentations.
- Stacked logo: square-ish placements, splash screens, social layouts.
- Symbol: favicon, avatar, small UI areas.
- App icon: mobile app icon and app store preview.
- Monochrome versions: one-color printing and constrained backgrounds.

## Color tokens
- Royal Purple: #5A00D6
- Electric Violet: #8B3DFF
- Cyan: #00E5FF
- Midnight Navy: #0B1B3B
- White: #FFFFFF
- Soft Gray: #E9ECF2

## Typography
- English: Inter (recommended).
- Thai: Kanit (recommended); Noto Sans Thai as a practical fallback.
- If brand fonts are not bundled in the web app, use the CSS fallbacks in the token file.

## Mascot source of truth
Use `mascot_master.webp` as the primary appearance reference and `mascot_turnaround.png` as a 2D angle/reference sheet. The turnaround is not a rotatable 3D model or GLB file.

## Developer notes
- Keep the logo as SVG where possible.
- Use only the v2 SVG masters. The K symbol and wordmarks were vector-traced from the approved raster board; do not use the superseded v1 logo.
- Do not stretch, skew, recolor, or add effects to the logo.
- Use the supplied app icon artwork for app/icon previews.
- Optimize PNG/WebP assets for production and lazy-load large mascot imagery.
- Keep VROOMI secondary to the KUI CAR logo in corporate and product UI.

## Status / limitations
This is a corrected brand handoff package based on the approved creative direction in the conversation. It is not a trademark clearance, final legal brand registration, or a production 3D character deliverable. The generated brand boards are concept references; the clean SVG logo files in this package are the editable logo masters for implementation.
