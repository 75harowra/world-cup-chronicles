# World Cup Chronicles

Independent English-language World Cup history documentaries, starting with an introduction, then in chronological order (1930–2026). Every episode is 240 seconds, 1920 × 1080 at 30 fps. This repository is separate from TrendPulse Global and uses no credentials from it automatically.

## Start with the first preview

1. Open **Actions → World Cup Chronicles - Documentary Production → Run workflow** on `main`.
2. Choose `preview`, `episode=intro` (or `auto`) and leave `preview_run_id` empty.
3. Download `world-cup-preview` from the completed workflow. It includes the MP4, thumbnail, script and factual sources, photo-license credits, description and technical quality report. Review the historical claims, image relevance, licensing and audio before publishing. The visuals are licensed historical photographs, animated editorial framing and optional licensed contextual footage, not broadcast match footage.
4. The introduction (EP01) and Uruguay 1930 (EP02) have original prepared English scripts; the first preview needs no Groq, Pixabay or YouTube credentials. Edge TTS and Wikimedia may rate-limit or change availability; the job fails rather than substituting unrelated stock images. The preview system is not a promise of cinematic broadcast-match footage.

## Later episodes

Create a repository Actions secret named `GROQ_API_KEY` for AI-assisted scripts based on the edition reference. Review AI-generated facts against the linked historical sources. The catalog contains 23 tournament editions plus introduction; `auto` selects the earliest edition not recorded as uploaded. No schedule is enabled. Creating another preview does not advance the sequence.

## YouTube (after approving a preview)

Create **World Cup Chronicles** as a separate YouTube channel. Use credentials authorized for that channel with access to read uploads and upload videos. Add these secrets only to this repository: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`. Add repository variable `YOUTUBE_CHANNEL_ID` (exact UC... channel ID). Never copy the TrendPulse refresh token. Run `check_connection` to verify channel identity, then run `publish` with the successful preview's numeric run ID. It uploads the actual reviewed file, refuses another channel or duplicate episode, and records the result. Upload is public only when explicitly requested; YouTube may restrict unverified API projects to private uploads. If that happens, use Studio to check; do not generate a duplicate. GitHub token must have permission to write repository history. If an upload succeeds but push fails, review YouTube Studio and reconcile the history before any retry.

## Sources and visuals

FIFA tournament archive and tournament reference pages provide the edition data. The initial script cites additional FIFA articles. Later AI-assisted scripts use a supplementary historical reference and require review. The editor uses the Commons API to check license metadata, requires unique historical photos, records author, license, source page and any technical resize, and rejects unavailable or unsupported licenses. Version 4 uses large archival photographs, a natural English narrator (Guy Neural), readable subtitles and a distinct closing viewer question for every episode. Questions must be spoken, displayed, and included in the description. Each episode uses a quiet licensed soundtrack if downloadable, otherwise a voice-only preview; review music availability in quality.json. Sources are checked at runtime; unavailable assets are not replaced with unrelated footage. For the introduction only, if no licensed photo of Zidane or of the tournament's expansion is obtainable, an original factual title sequence or tournament timeline takes its place. The preview still requires at least eleven distinct licensed photographs covering at least nine scenes; visual_coverage.json records these alternatives. V4 previews must be reviewed before publishing; older previews are blocked. V4 plans roughly five-second cuts, enlarges subtitles from 44 to 55 pixels, and attempts short licensed contextual video excerpts for selected introduction scenes (stadiums and supporters only). If relevant footage is unavailable the preview uses archival photos or original factual graphics; the report lists motion scenes and actual shot duration range. No copyrighted broadcast clips are downloaded. The description includes photo attribution and source links; manually check any additional attribution requirements. This project is not affiliated with FIFA.

## Local smoke test (no network)

Install FFmpeg, DejaVu fonts and Python dependencies. `python production.py --episode intro --smoke` tests a short graphic render, not live archive / voice generation. A complete preview is verified by ffprobe for final resolution, duration and audio stream. Actual visual and narration quality still require human review.


## V5 introduction editorial pass
Subtitles are 72 px (up from 55 px, about 31%). Opening candidates are named stadium photographs, not arbitrary redirected files. Portugal national-team candidates replace the Ronaldo club image. Canonical title checks and perceptual hashes reject substitutions and near duplicates. Each introduction photo appears in at most one cut; original factual graphics fill uncovered cuts. Optional contextual footage still requires a supported reusable license. `shot_plan.json` records actual edits, `credits.json` records license/source details and `quality.json` reports rendered unique photos. Preview remains manual; publication requires a reviewed V5 artifact.

## Episode 02 — Uruguay 1930 editorial pass
Use **preview**, enter **1930** explicitly, and leave the run ID blank. This is important if EP01 was uploaded manually: the repository's upload history may not yet record it. The 1930 edit uses unique curated archive images, longer 5–10 second cuts, original factual score progression and tournament graphics, 72px English captions, and a distinct closing question. Canonical filename, file digest, perceptual similarity, and license metadata are checked before accepting assets; the rendered shot plan must contain at least 12 unique archive images. Credits include available original-source and rights metadata. Historical image and music availability, actual narration, and the final visual edit still require a successful complete preview and human review. No automatic publishing or schedule is added. Do not select publish until the manually uploaded introductory episode has been reconciled with upload_history.json.
