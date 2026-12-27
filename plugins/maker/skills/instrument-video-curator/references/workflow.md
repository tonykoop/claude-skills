# Source and packet contract

Use UTF-8 JSON. A single-project catalog might be `[{"slug":"conga","name":"Conga"}]`. The technique file would be `{"conga":"conga drum stave shaping and glue up"}`. Use several passes for different operations. The script prepares queries for live agent search, with no API credentials. Search result pages can change. Follow original links and verify matches manually. A direct Instagram link may require a signed-in viewer.

The queue is an array. This example is a held format illustration.

```json
[{"slug":"conga","step":"Shell","title":"Inspect the dry fit","creator":"Example maker","url":"https://www.youtube.com/watch?v=abcdefghijk","question":"Which reference face stays fixed?","checked":"2026-12-27","status":"candidate"}]
```

For watched items add a range such as "02:10–03:12" or "whole clip" in **segment** and record applicability and caveats in **notes**. An optional ISO date --as-of YYYY-MM-DD makes the freshness check repeatable. Listings and watched items older than 180 days are withheld by default. Use --days to change the refresh interval. Keep original review dates until rechecked. One clip can apply to several instruments with distinct notes. Repeated video IDs within an instrument are rejected, including alternate watch and Shorts URLs. Never convert a watch URL to Shorts without verifying the actual format.

## Shop use

The HTML reads optional local assets/gallery images from the catalog. Serve those files beside the page with their existing credits. Use only cleared catalog illustrations, separate from the video itself. A catalog without images needs no additional assets.

Build into a staging folder. Existing output files of the same name are refreshed. Start with an empty folder for full rebuilds so removed instruments cannot linger. Copy only current reviewed pages. The generated packets/slug.md works beside a build guide. packets/slug.json is the normalized input for a print generator. For the optional PDF supplement install ReportLab and run

```sh
python scripts/packet.py out/packets/conga.json conga-videos.pdf
```

Keep printed links short and readable. Check the PDF links and scan the QR codes. A listing is for discovery even in print. Use a project-relative link to the guide in the build manual. Keep general techniques independent of CAD release status and never cite a video as test evidence.

When a new design appears, add its slug and technique, run the queries and rebuild. For a refresh, re-open original URLs, verify the byline and availability, check whether a better source exists and mark retired entries hold. Preserve author edits in source data, separate from generated output.
