# 🛣 Improvements — CAPTURE.midiCSVwriter (from the 2026-10-30 architecture audit)

What this repo should change to meet the standard, most valuable first. Source: [🔍Audits/ARCHITECTURE-AUDIT.md](../%F0%9F%94%8DAudits/ARCHITECTURE-AUDIT.md).
← [Roadmap](INDEX.md)

All audit items delivered — see [🌍Publishing/DELIVERY.md](../%F0%9F%8C%8DPublishing/DELIVERY.md).

## Open (2026-11-04)

Open work lives in the APK.audio root's `Documentation/🛣Roadmap/roadmap.htm`, the single list, not here:

- **ROAD-3513**: owner ruling on whether the transport bar's presses are a "write to hardware" (blocked on the owner).
- **ROAD-3514**: the page, the transport and the name badge address `Device0` only.

Known limit, not a defect: the transport sends Mackie notes 91–95 and 86, and a DAW in true-HUI mode (zone/port CC 0x0F/0x2F) is not served. See PRINCIPLES.
