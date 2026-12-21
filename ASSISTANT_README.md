# World Cup Chronicles — manual upload studio
Only for World Cup Chronicles. No YouTube uploader, no YouTube secrets, no schedule, no automatic publication.

1. Open Actions → **World Cup Chronicles - Prepare Video** → **Run workflow**.
2. Select **short** (30 seconds, vertical 1080×1920) or **episode** (240 seconds, horizontal 1920×1080).
3. Leave **topic** as **auto** and **test_only** unchecked. Use main branch.
4. After the green check, download **World-Cup-Ready-for-Manual-Upload-RUN_ID**.
5. Extract the ZIP, preview the MP4, copy TITLE.txt/DESCRIPTION.txt, use thumbnail.jpg and upload yourself. Credits and a quality report are included.

The next episode is Mexico 1970, based on a prepared factual brief. Future editions use the existing GROQ_API_KEY plus researched references, with a fact/editorial review required before upload. The short queue contains independent sourced story angles; no AI title variations of previous 2026 shorts. It stops rather than reusing a topic if the queue runs out. Add a new FIFA-sourced brief to editorial_catalog.json to extend the queue.

Each scene has two distinct footage roles. The assistant uses licensed contextual moving footage, not photos or simulated archival clips; contextual footage is labeled. Technical gates check duration, resolution, movement, unique assets and independent speech transcription. A human must still review relevance, historical accuracy, licenses and publication status. If matching footage is unavailable the job stops with diagnostics rather than inserting unrelated pictures. Older manually uploaded clips may be missing from the asset history.

Legacy scripts are retained in Git history/source, but the prior workflows (including the old upload action) are retired. Push runs only an offline test, never a real production.
